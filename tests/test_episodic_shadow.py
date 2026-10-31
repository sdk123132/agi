import pytest

from episodic_fixtures import body, config
from viability_agi.candidate import build_candidate
from viability_agi.environment import ViabilityEnv
from viability_agi.episodic_journal import EpisodicJournal, SourceResolver
from viability_agi.episodic_memory import EpisodicMemory
from viability_agi.episodic_projector import PROJECTOR_VERSION
from viability_agi.episodic_shadow import EpisodicShadowObserver
from viability_agi.episode import make_world, run_episode
from viability_agi.event_log import JsonlEventLog


def normalized_records(log):
    return [
        {key: value for key, value in record.items() if key not in {"created_utc", "previous_hash", "record_hash"}}
        for record in log.read()
    ]


def make_shadow_observer(tmp_path, source_log, source_log_id="shadow"):
    journal = EpisodicJournal(
        tmp_path / "shadow-memory.jsonl",
        arm_id="a",
        life_id="life-1",
        projector_version=PROJECTOR_VERSION,
    )
    resolver = SourceResolver({source_log_id: source_log.path})
    memory = EpisodicMemory(
        arm_id="a",
        life_id="life-1",
        config=config(),
        resolver=resolver,
        journal=journal,
    )
    return EpisodicShadowObserver(
        memory=memory,
        journal=journal,
        source_log_id=source_log_id,
        body_key_for=lambda controller: body(),
    )


def test_shadow_observer_does_not_change_candidate_behavior(tmp_path):
    world = make_world(41)
    baseline = build_candidate(world, seed=9, use_online_update=True)
    shadowed = build_candidate(world, seed=9, use_online_update=True)
    baseline_log = JsonlEventLog(tmp_path / "baseline.jsonl")
    shadow_log = JsonlEventLog(tmp_path / "shadow.jsonl")
    observer = make_shadow_observer(tmp_path, shadow_log)
    run_episode(ViabilityEnv(world), baseline, 24, log=baseline_log)
    run_episode(ViabilityEnv(world), shadowed, 24, log=shadow_log, transition_observer=observer)
    assert normalized_records(shadow_log) == normalized_records(baseline_log)
    assert shadowed._rng.getstate() == baseline._rng.getstate()
    assert shadowed.model.version == baseline.model.version
    assert shadowed.model.accepted == baseline.model.accepted
    assert shadowed.model.rolled_back == baseline.model.rolled_back
    assert observer.journal.verify()
    assert all(
        record["payload"].get("used_for_action", False) is False
        for record in observer.journal.read()
        if record["event_type"] == "shadow_recalled"
    )


def test_shadow_observation_requires_an_episode_source_log(tmp_path):
    world = make_world(41)
    agent = build_candidate(world, seed=9, use_online_update=True)
    shadow_log = JsonlEventLog(tmp_path / "shadow.jsonl")
    observer = make_shadow_observer(tmp_path, shadow_log)
    with pytest.raises(ValueError, match="requires an episode source log"):
        run_episode(ViabilityEnv(world), agent, 1, transition_observer=observer)


def test_shadow_failures_are_not_swallowed(tmp_path):
    world = make_world(41)
    agent = build_candidate(world, seed=9, use_online_update=True)
    shadow_log = JsonlEventLog(tmp_path / "shadow.jsonl")
    observer = make_shadow_observer(tmp_path, shadow_log)

    def fail(**kwargs):
        raise RuntimeError("shadow write failed")

    observer.on_reset = fail
    with pytest.raises(RuntimeError, match="shadow write failed"):
        run_episode(ViabilityEnv(world), agent, 1, log=shadow_log, transition_observer=observer)


def test_observer_can_store_life_scoped_atoms_for_cross_world_recall(tmp_path):
    from viability_agi.episodic_types import Scope

    world = make_world(41)
    agent = build_candidate(world, seed=9, use_online_update=False)
    shadow_log = JsonlEventLog(tmp_path / "life-shadow.jsonl")
    observer = make_shadow_observer(tmp_path, shadow_log)
    observer.scope = Scope.LIFE
    run_episode(ViabilityEnv(world), agent, 8, log=shadow_log, transition_observer=observer)
    atoms = observer.memory.canonical_state()["atoms"]
    assert atoms
    assert {atom["scope"] for atom in atoms} == {"life"}


def test_life_time_and_segment_index_remain_monotonic_across_episodes(tmp_path):
    first_world = make_world(41)
    second_world = make_world(42)
    agent = build_candidate(first_world, seed=9, use_online_update=True)
    shadow_log = JsonlEventLog(tmp_path / "shadow.jsonl")
    observer = make_shadow_observer(tmp_path, shadow_log)
    run_episode(ViabilityEnv(first_world), agent, 8, log=shadow_log, transition_observer=observer)
    run_episode(ViabilityEnv(second_world), agent, 8, log=shadow_log, transition_observer=observer)
    transitions = [record for record in observer.journal.read() if record["event_type"] == "transition_observed"]
    assert transitions
    first = [record for record in transitions if record["payload"]["source"]["segment_index"] == 0]
    second = [record for record in transitions if record["payload"]["source"]["segment_index"] == 1]
    assert first and second
    assert max(record["step"] for record in first) < min(record["step"] for record in second)


def test_observer_accepts_a_versioned_transition_projector(tmp_path):
    from viability_agi.episodic_action_v4 import PROJECTOR_VERSION_V4, project_transition_v4

    world = make_world(41)
    agent = build_candidate(world, seed=9, use_online_update=False)
    episode_log = JsonlEventLog(tmp_path / "v4-episode.jsonl")
    journal = EpisodicJournal(
        tmp_path / "v4-memory.jsonl",
        arm_id="a",
        life_id="life-v4",
        projector_version=PROJECTOR_VERSION_V4,
    )
    memory = EpisodicMemory(
        arm_id="a",
        life_id="life-v4",
        config=config(),
        resolver=SourceResolver({"shadow": episode_log.path}),
        journal=journal,
    )
    observer = EpisodicShadowObserver(
        memory=memory,
        journal=journal,
        source_log_id="shadow",
        body_key_for=lambda controller: body(),
        transition_projector=project_transition_v4,
        projector_version=PROJECTOR_VERSION_V4,
    )
    run_episode(ViabilityEnv(world), agent, 8, log=episode_log, transition_observer=observer)

    started = journal.read()[0]
    atoms = memory.canonical_state()["atoms"]
    assert started["payload"]["projector_version"] == PROJECTOR_VERSION_V4
    assert atoms
    assert {atom["projector_version"] for atom in atoms} == {PROJECTOR_VERSION_V4}
