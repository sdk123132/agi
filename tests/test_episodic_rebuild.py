from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import shutil
from types import SimpleNamespace

import pytest

from episodic_fixtures import body, config, observation, source
from viability_agi.environment import Action, ObservedEntity
from viability_agi.episodic_journal import EpisodicJournal, SourceResolver
from viability_agi.episodic_memory import EpisodicMemory
from viability_agi.episodic_projector import PROJECTOR_VERSION, project_transition
from viability_agi.episodic_rebuild import rebuild_from_events
from viability_agi.episodic_types import Scope, config_to_dict
from viability_agi.event_log import JsonlEventLog


@pytest.fixture
def built_shadow(tmp_path):
    episode_path = tmp_path / "episode.jsonl"
    memory_path = tmp_path / "memory.jsonl"
    before = observation(resources=(ObservedEntity("food", "resource", 2.0, 2.0, 25.0),))
    after = observation(step=1, energy=95.0)
    info = {"consumed_resource_id": "food", "energy_gained": 25.0}
    log = JsonlEventLog(episode_path)
    log.append("reset", 0, {"world_seed": 7, "observation": asdict(before)})
    record = log.append(
        "step",
        1,
        {"action": Action.forage().to_dict(), "observation": asdict(after), "info": info},
    )
    ref = replace(source(), source_record_hash=record.record_hash)
    journal = EpisodicJournal(
        memory_path,
        arm_id=ref.arm_id,
        life_id=ref.life_id,
        projector_version=PROJECTOR_VERSION,
    )
    journal.append(
        "memory_started",
        0,
        {
            "arm_id": ref.arm_id,
            "life_id": ref.life_id,
            "projector_version": PROJECTOR_VERSION,
            "config": config_to_dict(config()),
        },
        0,
        0,
    )
    resolver = SourceResolver({ref.source_log_id: episode_path})
    memory = EpisodicMemory(
        arm_id=ref.arm_id,
        life_id=ref.life_id,
        config=config(),
        resolver=resolver,
        journal=journal,
    )
    atom = project_transition(before, Action.forage(), after, info, ref, Scope.WORLD, body(), config())
    memory.ingest(atom, current_step_in_life=1)
    memory.recall(atom.key, world_seed=7, scope=Scope.WORLD, current_step_in_life=1)
    journal.append("world_started", 2, {"world_seed": 8}, memory.episodic_revision, memory.episodic_revision)
    derived = tmp_path / "derived"
    memory.save_checkpoint(derived)
    (derived / "index.json").write_text(json.dumps(memory.canonical_index()), encoding="utf-8")
    paths = {"memory": memory_path, ref.source_log_id: episode_path}
    return SimpleNamespace(
        memory=memory,
        journal=journal,
        log_paths=paths,
        derived_directory=derived,
        journal_heads={
            key: hashlib.sha256(path.read_bytes()).hexdigest()
            for key, path in paths.items()
        },
    )


def test_rebuild_after_deleting_every_derived_artifact_is_field_identical(built_shadow):
    before_state = built_shadow.memory.canonical_state()
    before_index = built_shadow.memory.canonical_index()
    before_heads = dict(built_shadow.journal_heads)
    shutil.rmtree(built_shadow.derived_directory)
    result = rebuild_from_events(built_shadow.log_paths)
    assert result.canonical_state == before_state
    assert result.canonical_index == before_index
    assert result.source_coverage == 1.0
    assert result.journal_heads == before_heads


def test_action_recall_is_rebuilt_field_identically(built_shadow):
    atom = next(iter(built_shadow.memory._atoms.values()))
    recalled = built_shadow.memory.recall(
        atom.key,
        world_seed=7,
        scope=Scope.WORLD,
        current_step_in_life=1,
        used_for_action=True,
    )
    assert recalled
    before_state = built_shadow.memory.canonical_state()
    before_index = built_shadow.memory.canonical_index()
    shutil.rmtree(built_shadow.derived_directory)

    result = rebuild_from_events(built_shadow.log_paths)

    assert result.canonical_state == before_state
    assert result.canonical_index == before_index


def test_rebuild_does_not_depend_on_mapping_order(built_shadow):
    first = rebuild_from_events(built_shadow.log_paths)
    second = rebuild_from_events(dict(reversed(tuple(built_shadow.log_paths.items()))))
    assert first == second


def test_rebuild_rejects_a_rehashed_but_unmatched_source(built_shadow):
    source_id = next(key for key in built_shadow.log_paths if key != "memory")
    target = built_shadow.log_paths[source_id]
    records = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]
    records[-1]["payload"]["info"]["energy_gained"] += 1.0
    previous_hash = "0" * 64
    for event_id, record in enumerate(records, start=1):
        record["event_id"] = event_id
        record["previous_hash"] = previous_hash
        record.pop("record_hash", None)
        record["record_hash"] = JsonlEventLog._hash(record)
        previous_hash = record["record_hash"]
    target.write_text(
        "".join(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n" for record in records),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="source_record_hash"):
        rebuild_from_events(built_shadow.log_paths)


def test_rebuild_leaves_authoritative_logs_byte_identical(built_shadow):
    before = {key: path.read_bytes() for key, path in built_shadow.log_paths.items()}
    rebuild_from_events(dict(reversed(tuple(built_shadow.log_paths.items()))))
    assert {key: path.read_bytes() for key, path in built_shadow.log_paths.items()} == before
