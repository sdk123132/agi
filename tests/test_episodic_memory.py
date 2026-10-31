from dataclasses import replace

import pytest

from episodic_fixtures import body, config, observation, source
from viability_agi.environment import Action, ObservedEntity
from viability_agi.episodic_journal import EpisodicJournal, SourceResolver
from viability_agi.episodic_memory import EpisodicMemory
from viability_agi.episodic_projector import project_transition
from viability_agi.episodic_types import LifecycleState, Scope
from viability_agi.event_log import JsonlEventLog


@pytest.fixture
def memory_parts(tmp_path):
    episode_path = tmp_path / "episode.jsonl"
    log = JsonlEventLog(episode_path)
    log.append("reset", 0, {"world_seed": 7})
    record = log.append("step", 1, {"observation": {"energy": 95.0}})
    ref = replace(source(), source_record_hash=record.record_hash)
    before = observation(resources=(ObservedEntity("food", "resource", 2.0, 2.0, 25.0),))
    after = observation(step=1, energy=95.0)
    atom = project_transition(
        before,
        Action.forage(),
        after,
        {"consumed_resource_id": "food", "energy_gained": 25.0},
        ref,
        Scope.WORLD,
        body(),
        config(),
    )
    journal = EpisodicJournal(tmp_path / "memory.jsonl", arm_id="a", life_id="life-1", projector_version="p1")
    resolver = SourceResolver({ref.source_log_id: episode_path})
    memory = EpisodicMemory(arm_id="a", life_id="life-1", config=config(), resolver=resolver, journal=journal)
    return memory, atom


def test_future_atom_is_rejected(memory_parts):
    memory, atom = memory_parts
    with pytest.raises(ValueError, match="future"):
        memory.ingest(atom, current_step_in_life=atom.source.step_in_life - 1)
    assert memory.episodic_revision == 0


def test_world_scope_is_filtered_before_recall(memory_parts):
    memory, atom = memory_parts
    memory.ingest(atom, current_step_in_life=atom.source.step_in_life)
    assert memory.recall(atom.key, world_seed=atom.source.world_seed, scope=Scope.WORLD, current_step_in_life=1)
    assert not memory.recall(atom.key, world_seed=atom.source.world_seed + 1, scope=Scope.WORLD, current_step_in_life=1)


def test_non_matching_episode_key_is_not_recalled(memory_parts):
    memory, atom = memory_parts
    memory.ingest(atom, current_step_in_life=1)
    different = replace(atom.key, sector_delta=3)
    assert not memory.recall(different, world_seed=7, scope=Scope.WORLD, current_step_in_life=1)


def test_access_cannot_extend_ttl_or_revive_forgotten(memory_parts):
    memory, atom = memory_parts
    memory.ingest(atom, current_step_in_life=atom.source.step_in_life)
    for _ in range(20):
        memory.recall(atom.key, world_seed=atom.source.world_seed, scope=atom.scope, current_step_in_life=1)
    assert memory.access_credit(atom.atom_id) <= config().access_credit_cap
    memory.transition(atom.atom_id, LifecycleState.FORGOTTEN, atom.source.step_in_life)
    assert not memory.recall(atom.key, world_seed=atom.source.world_seed, scope=atom.scope, current_step_in_life=1)


def test_access_never_extends_the_registered_validity(memory_parts):
    memory, atom = memory_parts
    memory.ingest(atom, current_step_in_life=atom.valid_from)
    memory.recall(atom.key, world_seed=atom.source.world_seed, scope=atom.scope, current_step_in_life=atom.valid_from)
    assert not memory.recall(
        atom.key,
        world_seed=atom.source.world_seed,
        scope=atom.scope,
        current_step_in_life=atom.valid_to + 1,
    )


def test_one_recall_reinforces_all_returned_atoms_in_one_revision(memory_parts):
    memory, atom = memory_parts
    memory.ingest(atom, current_step_in_life=1)
    before = memory.episodic_revision
    recalled = memory.recall(atom.key, world_seed=7, scope=Scope.WORLD, current_step_in_life=1)
    assert recalled == [replace(atom, memory_revision=before)]
    assert memory.episodic_revision == before + 1
    assert memory.access_credit(atom.atom_id) == 1.0


def test_canonical_state_and_index_are_stable_and_fully_sourced(memory_parts):
    memory, atom = memory_parts
    memory.ingest(atom, current_step_in_life=1)
    memory.recall(atom.key, world_seed=7, scope=Scope.WORLD, current_step_in_life=1)
    state = memory.canonical_state()
    index = memory.canonical_index()
    assert state == memory.canonical_state()
    assert index == memory.canonical_index()
    assert state["atoms"][0]["source"]["source_record_hash"] == atom.source.source_record_hash
    assert state["episodic_revision"] == memory.episodic_revision


def test_checkpoint_round_trip_is_field_identical(memory_parts, tmp_path):
    memory, atom = memory_parts
    memory.ingest(atom, current_step_in_life=1)
    memory.recall(atom.key, world_seed=7, scope=Scope.WORLD, current_step_in_life=1)
    directory = tmp_path / "checkpoint"
    memory.save_checkpoint(directory, parent_checkpoint_sha256="b" * 64)
    restored = memory.load_checkpoint(directory, resolver=memory.resolver, journal=memory.journal, config=memory.config)
    assert restored.canonical_state() == memory.canonical_state()
    assert restored.canonical_index() == memory.canonical_index()


@pytest.mark.parametrize("field", ["life_id", "arm_id", "parent_checkpoint_sha256"])
def test_recomputed_embedded_digest_still_fails_manifest(memory_parts, tmp_path, field):
    import json
    from viability_agi.episodic_types import canonical_digest

    memory, atom = memory_parts
    memory.ingest(atom, current_step_in_life=1)
    directory = tmp_path / "checkpoint"
    target = memory.save_checkpoint(directory)
    original_manifest = target.with_name(target.name + ".manifest.json").read_bytes()
    payload = json.loads(target.read_text(encoding="utf-8"))
    payload["lineage"][field] = "tampered"
    protected = {key: value for key, value in payload.items() if key != "integrity"}
    payload["integrity"]["protected_digest"] = canonical_digest(protected)
    target.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    with pytest.raises(ValueError, match="manifest"):
        memory.load_checkpoint(directory, resolver=memory.resolver, journal=memory.journal, config=memory.config)
    assert target.with_name(target.name + ".manifest.json").read_bytes() == original_manifest


def test_checkpoint_requires_manifest_and_matching_journal_head(memory_parts, tmp_path):
    memory, atom = memory_parts
    memory.ingest(atom, current_step_in_life=1)
    directory = tmp_path / "checkpoint"
    target = memory.save_checkpoint(directory)
    memory.journal.append("world_started", 2, {"world_seed": 7}, memory.episodic_revision, memory.episodic_revision)
    with pytest.raises(ValueError, match="journal head"):
        memory.load_checkpoint(directory, resolver=memory.resolver, journal=memory.journal, config=memory.config)


def test_action_recall_is_audited_as_an_action_input(memory_parts):
    memory, atom = memory_parts
    memory.ingest(atom, current_step_in_life=1)
    recalled = memory.recall(
        atom.key,
        world_seed=7,
        scope=Scope.WORLD,
        current_step_in_life=1,
        used_for_action=True,
    )
    event = memory.journal.read()[-1]
    assert [item.atom_id for item in recalled] == [atom.atom_id]
    assert event["event_type"] == "action_recalled"
    assert event["payload"]["used_for_action"] is True
    assert event["payload"]["memory_read_references"] == [atom.atom_id]


def test_life_scope_crosses_worlds_but_not_life_identity(memory_parts):
    memory, atom = memory_parts
    life_atom = replace(atom, scope=Scope.LIFE)
    memory.ingest(life_atom, current_step_in_life=1)
    assert memory.recall(life_atom.key, world_seed=999, scope=Scope.LIFE, current_step_in_life=1)
    foreign = replace(life_atom, source=replace(life_atom.source, arm_id="b", life_id="life-2"))
    with pytest.raises(ValueError, match="identity"):
        memory.ingest(foreign, current_step_in_life=1)
