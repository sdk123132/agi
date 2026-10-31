from dataclasses import replace

import pytest

from episodic_fixtures import body, config, observation, source
from viability_agi.environment import Action, ObservedEntity
from viability_agi.episodic_journal import EpisodicJournal, SourceResolver
from viability_agi.episodic_memory import EpisodicMemory
from viability_agi.episodic_projector import project_transition
from viability_agi.episodic_types import LifecycleState, OutcomeType, Scope
from viability_agi.event_log import JsonlEventLog


@pytest.fixture
def damage_memory(tmp_path):
    episode_path = tmp_path / "episode.jsonl"
    log = JsonlEventLog(episode_path)
    log.append("reset", 0, {"world_seed": 7})
    record = log.append("step", 1, {"observation": {"integrity": 80.0}})
    ref = replace(source(), source_record_hash=record.record_hash)
    hazard = ObservedEntity("danger", "hazard", 3.0, 2.0, 10.0)
    before = observation(position=(2.0, 2.0), hazards=(hazard,))
    after = observation(position=(3.0, 2.0), step=1, integrity=80.0)
    atom = project_transition(
        before,
        Action.move(1.0, 0.0),
        after,
        {},
        ref,
        Scope.WORLD,
        body(),
        config(),
    )
    journal = EpisodicJournal(tmp_path / "memory.jsonl", arm_id="a", life_id="life-1", projector_version="p1")
    resolver = SourceResolver({ref.source_log_id: episode_path})
    memory = EpisodicMemory(arm_id="a", life_id="life-1", config=config(), resolver=resolver, journal=journal)
    memory.ingest(atom, current_step_in_life=1)
    return memory, atom, before


def test_damage_query_uses_the_actions_landing_distance_not_only_its_direction():
    from viability_agi.episodic_action import damage_query

    hazard = ObservedEntity("danger", "hazard", 1.5, 0.0, 10.0)
    before = observation(position=(0.0, 0.0), hazards=(hazard,))
    toward = damage_query(before, Action.move(0.5, 0.0), hazard, body(), config())
    away = damage_query(before, Action.move(-0.5, 0.0), hazard, body(), config())
    assert toward.distance_band == 0
    assert away.distance_band == 1
    assert toward.distance_band != away.distance_band


def test_prior_damage_vetoes_only_the_repeated_action(damage_memory):
    from viability_agi.episodic_action import EpisodicActionMemory

    memory, _atom, before = damage_memory
    adapter = EpisodicActionMemory(memory, world_seed=7, body_key=body())
    actions = (Action.move(1.0, 0.0), Action.move(0.0, 1.0))

    assert adapter.filter_actions(before, actions, [0, 1], current_step_in_life=1) == [1]


def test_action_veto_has_unique_source_and_does_not_replace_the_policy(damage_memory):
    from viability_agi.episodic_action import EpisodicActionMemory

    memory, atom, before = damage_memory
    adapter = EpisodicActionMemory(memory, world_seed=7, body_key=body())
    actions = (Action.move(1.0, 0.0), Action.move(0.0, 1.0))

    assert adapter.filter_actions(before, actions, [0, 1], current_step_in_life=1) == [1]
    veto = next(event for event in adapter.decision_events if event.vetoed)
    assert veto.action_index == 0
    assert veto.memory_read_references == (atom.atom_id,)
    assert memory.resolver.resolve(atom.source)["record_hash"] == atom.source.source_record_hash
    assert not hasattr(adapter, "act")
    action_events = [event for event in memory.journal.read() if event["event_type"] == "action_recalled"]
    assert any(event["payload"]["memory_read_references"] == [atom.atom_id] for event in action_events)


def test_life_scope_recalls_the_same_relative_geometry_in_a_new_world(damage_memory):
    from viability_agi.episodic_action import EpisodicActionMemory

    memory, atom, before = damage_memory
    memory._atoms.clear()
    memory._lookup.clear()
    memory._access.clear()
    memory.ingest(replace(atom, scope=Scope.LIFE), current_step_in_life=1)
    adapter = EpisodicActionMemory(memory, world_seed=8, body_key=body(), scope=Scope.LIFE)
    actions = (Action.move(1.0, 0.0), Action.move(0.0, 1.0))

    assert adapter.filter_actions(before, actions, [0, 1], current_step_in_life=2) == [1]
    veto = next(event for event in adapter.decision_events if event.vetoed)
    assert veto.memory_read_references == (atom.atom_id,)


def test_counterevidence_requires_confident_net_damage_support(damage_memory):
    from viability_agi.episodic_action import EpisodicActionMemory

    memory, atom, before = damage_memory
    adapter = EpisodicActionMemory(
        memory,
        world_seed=8,
        body_key=body(),
        scope=Scope.LIFE,
        counterevidence=True,
        min_damage_support=2,
    )
    memory._atoms.clear()
    memory._lookup.clear()
    memory._access.clear()
    atom = replace(atom, scope=Scope.LIFE)
    memory.ingest(atom, current_step_in_life=1)
    actions = (Action.move(1.0, 0.0), Action.move(0.0, 1.0))
    assert adapter.filter_actions(before, actions, [0, 1], current_step_in_life=2) == [0, 1]

    second = replace(atom, atom_id=atom.atom_id + "-second")
    memory.ingest(second, current_step_in_life=3)
    assert adapter.filter_actions(before, actions, [0, 1], current_step_in_life=4) == [1]

    safe = replace(atom, atom_id=atom.atom_id + "-safe", key=replace(atom.key, outcome=OutcomeType.NO_EFFECT))
    second_safe = replace(safe, atom_id=safe.atom_id + "-second")
    memory.ingest(safe, current_step_in_life=5)
    memory.ingest(second_safe, current_step_in_life=6)
    assert adapter.filter_actions(before, actions, [0, 1], current_step_in_life=7) == [0, 1]

    third = replace(atom, atom_id=atom.atom_id + "-third")
    memory.ingest(third, current_step_in_life=8)
    assert adapter.filter_actions(before, actions, [0, 1], current_step_in_life=9) == [1]
    decision = adapter.decision_events[-2]
    assert decision.damage_support == 3
    assert decision.safe_support == 2
    assert decision.safe_memory_read_references == (safe.atom_id, second_safe.atom_id)


def test_no_prior_damage_keeps_the_allowed_set(damage_memory):
    from viability_agi.episodic_action import EpisodicActionMemory

    memory, _atom, before = damage_memory
    adapter = EpisodicActionMemory(memory, world_seed=8, body_key=body())
    actions = (Action.move(1.0, 0.0), Action.move(0.0, 1.0))

    assert adapter.filter_actions(before, actions, [0, 1], current_step_in_life=1) == [0, 1]


def test_all_repeatedly_dangerous_actions_fall_back_to_the_original_set(damage_memory):
    from viability_agi.episodic_action import EpisodicActionMemory

    memory, _atom, before = damage_memory
    adapter = EpisodicActionMemory(memory, world_seed=7, body_key=body())
    actions = (Action.move(1.0, 0.0),)

    assert adapter.filter_actions(before, actions, [0], current_step_in_life=1) == [0]


@pytest.mark.parametrize("modification", ["future", "expired", "forgotten", "body", "geometry"])
def test_non_matching_or_invalid_history_does_not_veto(damage_memory, modification):
    from viability_agi.episodic_action import EpisodicActionMemory

    memory, atom, before = damage_memory
    current_step = 1
    if modification == "future":
        current_step = 0
    elif modification == "expired":
        current_step = atom.valid_to + 1
    elif modification == "forgotten":
        memory.transition(atom.atom_id, LifecycleState.FORGOTTEN, 1)
    elif modification == "body":
        changed = replace(atom, key=replace(atom.key, body=replace(body(), stride_class=99)))
        memory._atoms[atom.atom_id] = changed
    elif modification == "geometry":
        changed = replace(atom, key=replace(atom.key, sector_delta=3))
        memory._atoms[atom.atom_id] = changed
    adapter = EpisodicActionMemory(memory, world_seed=7, body_key=body())
    actions = (Action.move(1.0, 0.0), Action.move(0.0, 1.0))

    assert adapter.filter_actions(before, actions, [0, 1], current_step_in_life=current_step) == [0, 1]


def test_candidate_uses_the_adapter_inside_action_filtering(damage_memory, monkeypatch):
    from viability_agi.candidate import build_candidate
    from viability_agi.episodic_action import EpisodicActionMemory
    from viability_agi.episode import make_world

    memory, atom, _before = damage_memory
    hazard = ObservedEntity("danger", "hazard", 3.0, 2.0, 10.0)
    current = observation(position=(2.0, 2.0), hazards=(hazard,), step=1)
    baseline = build_candidate(make_world(41), seed=9, use_online_update=False)
    adapted = build_candidate(
        make_world(41),
        seed=9,
        use_online_update=False,
        episodic_action_memory=EpisodicActionMemory(memory, world_seed=7, body_key=body()),
    )
    monkeypatch.setattr(baseline, "_lands_in_danger", lambda *_args: False)
    monkeypatch.setattr(adapted, "_lands_in_danger", lambda *_args: False)
    key = baseline._encode(current)
    baseline_allowed = baseline._allowed_actions(current, key)
    adapted_allowed = adapted._allowed_actions(current, key)
    east = next(index for index, action in enumerate(baseline._actions) if action.dx > 0 and action.dy == 0)

    assert east in baseline_allowed
    from viability_agi.episodic_action import damage_query
    assert memory._atoms[atom.atom_id].key == damage_query(current, baseline._actions[east], hazard, body(), config())
    assert east not in adapted.episodic_action_memory.filter_actions(current, baseline._actions, baseline_allowed, 1)
    assert east not in adapted_allowed
    assert adapted_allowed
    selected = adapted.act(current)
    assert adapted._pending is not None
    assert adapted._actions[adapted._pending[1]] == selected


def test_cross_world_recall_uses_the_continuous_life_clock(damage_memory):
    from viability_agi.episodic_action import EpisodicActionMemory

    memory, atom, before = damage_memory
    adapter = EpisodicActionMemory(
        memory,
        world_seed=7,
        body_key=body(),
        life_step_offset=atom.valid_from,
    )
    actions = (Action.move(1.0, 0.0), Action.move(0.0, 1.0))

    assert adapter.filter_actions(before, actions, [0, 1], current_step_in_life=0) == [1]
    recall = memory.journal.read()[-1]
    assert recall["step"] == atom.valid_from


def test_v4_separates_stationary_actions_from_moves_in_sector_zero():
    from viability_agi.episodic_action_v4 import damage_query_v4

    hazard = ObservedEntity("danger", "hazard", 1.0, 0.0, 10.0)
    before = observation(position=(0.0, 0.0), hazards=(hazard,))
    stationary = damage_query_v4(before, Action.rest(), hazard, body(), config())
    toward = damage_query_v4(before, Action.move(1.0, 0.0), hazard, body(), config())

    assert stationary.sector_delta is None
    assert toward.sector_delta == 0
    assert stationary != toward


def test_v4_uses_the_body_contact_boundary_including_exact_contact():
    from viability_agi.episodic_action_v4 import damage_query_v4

    contact_body = replace(body(), interaction_radius_band=100)
    before_contact = observation(
        position=(0.0, 0.0),
        hazards=(ObservedEntity("danger", "hazard", 1.0, 0.0, 10.0),),
    )
    before_clear = observation(
        position=(0.0, 0.0),
        hazards=(ObservedEntity("danger", "hazard", 1.01, 0.0, 10.0),),
    )

    contact = damage_query_v4(before_contact, Action.rest(), before_contact.visible_hazards[0], contact_body, config())
    clear = damage_query_v4(before_clear, Action.rest(), before_clear.visible_hazards[0], contact_body, config())
    assert contact.distance_band == 0
    assert clear.distance_band == 1


def test_v4_projection_and_query_share_the_same_action_aware_key():
    from viability_agi.episodic_action_v4 import damage_query_v4, project_transition_v4

    contact_body = replace(body(), interaction_radius_band=100)
    hazard = ObservedEntity("danger", "hazard", 1.0, 0.0, 10.0)
    before = observation(position=(0.0, 0.0), hazards=(hazard,), integrity=100.0)
    after = observation(position=(0.0, 0.0), hazards=(hazard,), step=1, integrity=80.0)
    atom = project_transition_v4(before, Action.rest(), after, {}, source(), Scope.LIFE, contact_body, config())
    query = damage_query_v4(before, Action.rest(), hazard, contact_body, config())

    assert atom.key == query
    assert atom.projector_version == "episodic-projector-v4"


def test_adapter_can_use_the_v4_query_without_changing_v3_defaults(damage_memory):
    from viability_agi.episodic_action import EpisodicActionMemory
    from viability_agi.episodic_action_v4 import damage_query_v4

    memory, _atom, before = damage_memory
    adapter = EpisodicActionMemory(
        memory,
        world_seed=7,
        body_key=body(),
        query_factory=damage_query_v4,
    )
    actions = (Action.move(1.0, 0.0), Action.move(0.0, 1.0))

    assert adapter.filter_actions(before, actions, [0, 1], current_step_in_life=1) == [1]
