"""FEMA nearest-neighbour baseline: vote determinism, category filter, abstain-on-empty, majority veto."""

from __future__ import annotations

from dataclasses import replace as dataclass_replace

import pytest

from episodic_fixtures import body, config, observation, source

from viability_agi.environment import Action, ObservedEntity
from viability_agi.episodic_action_v4 import project_transition_v4
from viability_agi.episodic_fema import (
    FemaActionAdapter,
    FemaRecord,
    FemaVeto,
    fema_records_from_memory,
)
from viability_agi.episodic_journal import EpisodicJournal, SourceResolver
from viability_agi.episodic_memory import EpisodicMemory
from viability_agi.episodic_types import OutcomeType, Scope
from viability_agi.event_log import JsonlEventLog


def record(atom_id, position, *, sector_delta=0, distance_band=0, outcome=OutcomeType.DAMAGED):
    return FemaRecord(
        atom_id=atom_id,
        world_seed=7,
        segment_index=0,
        position=position,
        sector_delta=sector_delta,
        distance_band=distance_band,
        outcome=outcome,
    )


def test_empty_memory_never_vetoes():
    vetoer = FemaVeto([])
    assert vetoer.veto(0, (1.0, 1.0), 0) is False
    assert vetoer.veto(None, (0.0, 0.0), 3) is False
    # A non-empty memory with no same-category record also abstains.
    populated = FemaVeto([record("a", (1.0, 0.0), sector_delta=1, distance_band=2)])
    assert populated.veto(0, (1.0, 0.0), 2) is False


def test_damage_majority_vetoes_and_safe_majority_passes():
    damage_majority = FemaVeto([
        record("d1", (0.5, 0.0)),
        record("d2", (1.0, 0.0)),
        record("s1", (1.5, 0.0), outcome=OutcomeType.NO_EFFECT),
    ])
    assert damage_majority.veto(0, (0.0, 0.0), 0) is True
    safe_majority = FemaVeto([
        record("d1", (0.5, 0.0)),
        record("s1", (1.0, 0.0), outcome=OutcomeType.NO_EFFECT),
        record("s2", (1.5, 0.0), outcome=OutcomeType.NO_EFFECT),
    ])
    assert safe_majority.veto(0, (0.0, 0.0), 0) is False


def test_knn_takes_only_the_k_nearest_records():
    # Insertion order deliberately disagrees with distance order.
    records = [
        record("far-damage", (2.0, 0.0)),
        record("near-damage", (1.0, 0.0)),
        record("nearest-safe", (0.5, 0.0), outcome=OutcomeType.NO_EFFECT),
    ]
    assert FemaVeto(records, k=1).veto(0, (0.0, 0.0), 0) is False
    assert FemaVeto(records, k=2).veto(0, (0.0, 0.0), 0) is True  # 1 damage vs 1 safe, ge rule
    assert FemaVeto(records, k=3).veto(0, (0.0, 0.0), 0) is True
    damage_votes, safe_votes, neighbours = FemaVeto(records, k=3).vote(0, (0.0, 0.0), 0)
    assert [item.atom_id for item in neighbours] == ["nearest-safe", "near-damage", "far-damage"]
    assert (damage_votes, safe_votes) == (2, 1)


def test_same_band_and_same_sector_filter():
    # Both damage records sit at the exact query position but in the wrong
    # category, so only the distant safe record is eligible: no veto.
    wrong_band = record("wrong-band", (0.0, 0.0), distance_band=1)
    wrong_sector = record("wrong-sector", (0.0, 0.0), sector_delta=1)
    distant_safe = record("distant-safe", (3.0, 0.0), outcome=OutcomeType.NO_EFFECT)
    vetoer = FemaVeto([wrong_band, wrong_sector, distant_safe], k=3)
    assert vetoer.veto(0, (0.0, 0.0), 0) is False
    damage_votes, safe_votes, neighbours = vetoer.vote(0, (0.0, 0.0), 0)
    assert [item.atom_id for item in neighbours] == ["distant-safe"]
    assert (damage_votes, safe_votes) == (0, 1)
    # One matching damage record flips the vote to a tie, which the default
    # rule (damage >= safe) treats as a veto.
    vetoer = FemaVeto([wrong_band, wrong_sector, distant_safe, record("match", (0.2, 0.0))], k=3)
    assert vetoer.veto(0, (0.0, 0.0), 0) is True


def test_vote_is_deterministic_with_reproducible_tie_breaking():
    left = record("a-safe", (0.5, 0.0), outcome=OutcomeType.NO_EFFECT)
    right = record("b-damage", (0.5, 0.0))
    assert FemaVeto([right, left], k=1).veto(0, (0.0, 0.0), 0) is False
    assert FemaVeto([left, right], k=1).veto(0, (0.0, 0.0), 0) is False
    swapped = [dataclass_replace(right, atom_id="a-damage"), dataclass_replace(left, atom_id="b-safe")]
    assert FemaVeto(swapped, k=1).veto(0, (0.0, 0.0), 0) is True
    # Repeated identical queries return identical votes and neighbour sets.
    vetoer = FemaVeto([left, right], k=2)
    assert vetoer.vote(0, (0.0, 0.0), 0) == vetoer.vote(0, (0.0, 0.0), 0)


def test_veto_rule_is_a_constructor_parameter():
    tie = FemaVeto([
        record("d", (0.5, 0.0)),
        record("s", (1.0, 0.0), outcome=OutcomeType.NO_EFFECT),
    ])
    assert tie.veto(0, (0.0, 0.0), 0) is True  # damage_ge_safe default
    strict = FemaVeto([
        record("d", (0.5, 0.0)),
        record("s", (1.0, 0.0), outcome=OutcomeType.NO_EFFECT),
    ], veto_rule="damage_gt_safe")
    assert strict.veto(0, (0.0, 0.0), 0) is False
    with pytest.raises(ValueError):
        FemaVeto([], veto_rule="majority")
    with pytest.raises(ValueError):
        FemaVeto([], k=0)


@pytest.fixture
def v4_damage_memory(tmp_path):
    """One v4-projected DAMAGED atom whose source log carries the landing position."""
    episode_path = tmp_path / "episode.jsonl"
    log = JsonlEventLog(episode_path)
    log.append("reset", 0, {"world_seed": 7})
    step_record = log.append("step", 1, {"observation": {"position": [3.0, 2.0], "integrity": 80.0}})
    ref = dataclass_replace(source(), source_record_hash=step_record.record_hash)
    hazard = ObservedEntity("danger", "hazard", 3.0, 2.0, 10.0)
    before = observation(position=(2.0, 2.0), hazards=(hazard,))
    after = observation(position=(3.0, 2.0), step=1, integrity=80.0)
    atom = project_transition_v4(
        before,
        Action.move(1.0, 0.0),
        after,
        {},
        ref,
        Scope.LIFE,
        body(),
        config(),
    )
    journal = EpisodicJournal(tmp_path / "memory.jsonl", arm_id="a", life_id="life-1", projector_version="p4")
    resolver = SourceResolver({ref.source_log_id: episode_path})
    memory = EpisodicMemory(arm_id="a", life_id="life-1", config=config(), resolver=resolver, journal=journal)
    memory.ingest(atom, current_step_in_life=1)
    return memory, resolver, atom, before


def test_fema_records_resolve_positions_from_source_logs(v4_damage_memory):
    memory, resolver, atom, _before = v4_damage_memory
    records = fema_records_from_memory(memory, resolver, body_key=body())
    assert len(records) == 1
    assert records[0].atom_id == atom.atom_id
    assert records[0].position == (3.0, 2.0)
    assert records[0].distance_band == atom.key.distance_band == 0
    assert records[0].sector_delta == atom.key.sector_delta == 0
    assert records[0].outcome is OutcomeType.DAMAGED
    assert records[0].world_seed == 7
    assert records[0].segment_index == 0
    # A different body is filtered out.
    assert fema_records_from_memory(memory, resolver, body_key=dataclass_replace(body(), stride_class=9)) == []


def test_fema_adapter_vetoes_the_repeated_action_and_keeps_the_alternative(v4_damage_memory):
    memory, resolver, atom, _before = v4_damage_memory
    adapter = FemaActionAdapter(
        memory,
        world_seed=9,
        body_key=body(),
        resolver=resolver,
        scope=Scope.LIFE,
        k=1,
    )
    hazard = ObservedEntity("danger", "hazard", 3.0, 2.0, 10.0)
    before = observation(position=(2.0, 2.0), hazards=(hazard,))
    actions = (Action.move(1.0, 0.0), Action.move(0.0, 1.0))
    assert adapter.filter_actions(before, actions, [0, 1], current_step_in_life=1) == [1]
    events = adapter.decision_events
    assert [event.action_index for event in events if event.vetoed] == [0]
    vetoed = events[0]
    assert vetoed.memory_read_references == (atom.atom_id,)
    assert vetoed.safe_memory_read_references == ()
    assert (vetoed.damage_support, vetoed.safe_support) == (1, 0)
    assert vetoed.allowed_before == (0, 1)
    assert vetoed.query_key.relation.value == "damage"
    # Record-parity attributes the run summary reads.
    assert adapter.counterevidence is False
    assert adapter.min_damage_support == 0
    assert adapter.life_step_offset == 0
    assert adapter.k == 1


def test_fema_adapter_falls_back_when_every_candidate_is_vetoed(v4_damage_memory):
    memory, resolver, _atom, _before = v4_damage_memory
    adapter = FemaActionAdapter(
        memory,
        world_seed=9,
        body_key=body(),
        resolver=resolver,
        scope=Scope.LIFE,
        k=1,
    )
    hazard = ObservedEntity("danger", "hazard", 3.0, 2.0, 10.0)
    before = observation(position=(2.0, 2.0), hazards=(hazard,))
    actions = (Action.move(1.0, 0.0),)
    # The only candidate is vetoed; the vetoer must abstain rather than freeze.
    assert adapter.filter_actions(before, actions, [0], current_step_in_life=1) == [0]


def test_fema_adapter_without_visible_hazards_passes_everything_through(v4_damage_memory):
    memory, resolver, _atom, _before = v4_damage_memory
    adapter = FemaActionAdapter(
        memory,
        world_seed=9,
        body_key=body(),
        resolver=resolver,
        scope=Scope.LIFE,
        k=1,
    )
    before = observation(position=(2.0, 2.0))
    actions = (Action.move(1.0, 0.0), Action.move(0.0, 1.0))
    assert adapter.filter_actions(before, actions, [0, 1], current_step_in_life=1) == [0, 1]
    assert adapter.decision_events == ()


def test_fema_adapter_query_factory_defaults_to_the_frozen_query(v4_damage_memory):
    from viability_agi.episodic_action_v4 import damage_query_v4

    memory, resolver, _atom, _before = v4_damage_memory
    adapter = FemaActionAdapter(memory, world_seed=9, body_key=body(), resolver=resolver)
    assert adapter.query_factory is damage_query_v4


def test_fema_adapter_query_factory_injection_switches_stationary_key(v4_damage_memory):
    """--fema-ablate-action-key (docs/50 §A): the adapter's query factory is injectable.

    The fixture atom is a MOVE damage record at (sector_delta=0, band=0). A
    stationary REST action with the hazard on the agent's own position keys on
    sector_delta=None with the frozen ``damage_query_v4`` (no same-category
    record, no veto), but on the v3 sector value 0 with the ablated factory --
    the same value the ablated projection stores for stationary records -- and
    vetoes under the damage_ge_safe rule.
    """
    from scripts.episodic_cross_world_v4_ablation import (
        damage_query_v4_without_action_aware_stationary_key,
    )

    memory, resolver, _atom, _before = v4_damage_memory
    hazard = ObservedEntity("danger", "hazard", 2.0, 2.0, 10.0)
    before = observation(position=(2.0, 2.0), hazards=(hazard,))
    actions = (Action.rest(),)
    frozen = FemaActionAdapter(memory, world_seed=9, body_key=body(), resolver=resolver, k=1)
    assert frozen.filter_actions(before, actions, [0], current_step_in_life=1) == [0]
    assert frozen.decision_events[0].vetoed is False
    assert frozen.decision_events[0].damage_support == 0
    ablated = FemaActionAdapter(
        memory,
        world_seed=9,
        body_key=body(),
        resolver=resolver,
        k=1,
        query_factory=damage_query_v4_without_action_aware_stationary_key,
    )
    # The only candidate is vetoed; the vetoer still abstains rather than freeze.
    assert ablated.filter_actions(before, actions, [0], current_step_in_life=1) == [0]
    assert ablated.decision_events[0].vetoed is True
    assert ablated.decision_events[0].damage_support == 1


def test_fema_projection_kit_selects_the_alignment_pair():
    from scripts.episodic_cross_world_v4_ablation import (
        damage_query_v4_without_action_aware_stationary_key,
        fema_projection_kit,
        project_transition_v4_without_action_aware_stationary_key,
    )
    from viability_agi.episodic_action_v4 import damage_query_v4, project_transition_v4

    frozen = fema_projection_kit({"k": 3, "veto_rule": "damage_ge_safe"})
    assert frozen == (project_transition_v4, damage_query_v4, "training_steps")
    aligned = fema_projection_kit({"k": 3, "veto_rule": "damage_ge_safe", "ablate_action_key": True})
    assert aligned == (
        project_transition_v4_without_action_aware_stationary_key,
        damage_query_v4_without_action_aware_stationary_key,
        "training_steps",
    )
