"""FEMA factor add-backs (2026-11-01 factor decomposition preregistration §2).

One test per factor switch plus the no-switch bit-identity requirement: with
every factor at its default, ``FemaActionAdapterFactors`` decisions are
bit-identical to the frozen ``FemaActionAdapter``.
"""

from __future__ import annotations

from dataclasses import replace as dataclass_replace
from itertools import count

import pytest

from episodic_fixtures import body, config, observation, source

from viability_agi.environment import Action, ObservedEntity
from viability_agi.episodic_action import EpisodicActionMemory
from viability_agi.episodic_action_v4 import project_transition_v4
from viability_agi.episodic_fema import FemaActionAdapter
from viability_agi.episodic_journal import EpisodicJournal, SourceResolver
from viability_agi.episodic_memory import EpisodicMemory
from viability_agi.episodic_types import LifecycleState, OutcomeType, Scope
from viability_agi.event_log import JsonlEventLog

from scripts.episodic_cross_world_v4_ablation import (
    FemaActionAdapterFactors,
    FemaKnnDecisionBridge,
    fema_records_full,
    fema_record_visible,
)

_FACTORY_COUNTER = count()


def _hazard_at(x, y):
    return ObservedEntity("danger", "hazard", x, y, 10.0)


@pytest.fixture
def memory_factory(tmp_path):
    """Build a LIFE memory whose DAMAGE atoms share the query category.

    Each spec projects one MOVE atom: agent pre-move at ``agent``, move
    (1.0, 0.0), hazard exactly at the landing (band 0, sector_delta 0). The
    atom's log position is the landing, so atom positions are spread by the
    pre-move ``agent`` x value. ``integrity`` 80.0 -> DAMAGED, 100.0 ->
    NO_EFFECT. ``step`` is the source step_in_life (valid_to = step + 100).
    """

    def make(atoms):
        n = next(_FACTORY_COUNTER)
        log_id = f"episode-{n}"
        episode_path = tmp_path / f"{log_id}.jsonl"
        log = JsonlEventLog(episode_path)
        log.append("reset", 0, {"world_seed": 7})
        projected = []
        for spec in atoms:
            agent = spec.get("agent", (2.0, 2.0))
            integrity = spec.get("integrity", 80.0)
            step = spec.get("step", 1)
            landing = (agent[0] + 1.0, agent[1])
            record = log.append(
                "step", step, {"observation": {"position": [landing[0], landing[1]], "integrity": integrity}}
            )
            ref = dataclass_replace(
                source(),
                step=step,
                step_in_life=step,
                source_log_id=log_id,
                source_event_id=record.event_id,
                source_record_hash=record.record_hash,
            )
            before = observation(position=agent, hazards=(_hazard_at(*landing),), integrity=100.0, step=step - 1)
            after = observation(position=landing, step=step, integrity=integrity)
            atom = project_transition_v4(
                before, Action.move(1.0, 0.0), after, {}, ref, Scope.LIFE, body(), config()
            )
            projected.append((atom, step))
        # The resolver reads the log at construction: create it after all appends.
        resolver = SourceResolver({log_id: episode_path})
        journal = EpisodicJournal(
            tmp_path / f"memory-{n}.jsonl", arm_id="a", life_id="life-1", projector_version="p4"
        )
        memory = EpisodicMemory(
            arm_id="a", life_id="life-1", config=config(), resolver=resolver, journal=journal
        )
        for atom, step in projected:
            memory.ingest(atom, current_step_in_life=step)
        return memory, resolver

    return make


QUERY_AGENT = (2.0, 2.0)
QUERY_HAZARD = _hazard_at(3.0, 2.0)
QUERY_OBSERVATION = observation(position=QUERY_AGENT, hazards=(QUERY_HAZARD,))
ACTIONS = (Action.move(1.0, 0.0), Action.move(0.0, 1.0))


def _factors_adapter(memory, resolver, **factors):
    return FemaActionAdapterFactors(
        memory,
        world_seed=9,
        body_key=body(),
        resolver=resolver,
        scope=Scope.LIFE,
        k=factors.pop("k", 3),
        **factors,
    )


def _v41_decision_adapter(memory, resolver, k):
    """The F_DECISION construction exactly as run_life_ablated builds it."""
    base_query = FemaActionAdapter(
        memory, world_seed=9, body_key=body(), resolver=resolver, scope=Scope.LIFE, k=k
    ).query_factory
    bridge = FemaKnnDecisionBridge(memory, resolver, body(), k=k, query_factory=base_query)
    return EpisodicActionMemory(
        bridge,
        world_seed=9,
        body_key=body(),
        scope=Scope.LIFE,
        counterevidence=True,
        min_damage_support=2,
        life_step_offset=0,
        query_factory=bridge.make_query,
    )


def test_no_switch_matches_frozen_adapter_bit_for_bit(memory_factory):
    memory, resolver = memory_factory([
        {"agent": (2.0, 2.0), "integrity": 80.0},
        {"agent": (2.4, 2.0), "integrity": 80.0},
        {"agent": (3.0, 2.0), "integrity": 100.0},
        {"agent": (5.0, 2.0), "integrity": 80.0},
        {"agent": (7.0, 2.0), "integrity": 100.0},
    ])
    frozen = FemaActionAdapter(memory, world_seed=9, body_key=body(), resolver=resolver, scope=Scope.LIFE, k=3)
    factors = _factors_adapter(memory, resolver)
    scenarios = [
        (QUERY_OBSERVATION, ACTIONS, [0, 1], 1),
        (QUERY_OBSERVATION, ACTIONS, [0], 5),
        (observation(position=QUERY_AGENT), ACTIONS, [0, 1], 10),  # no hazard
        (QUERY_OBSERVATION, ACTIONS, [], 30),  # nothing allowed
    ]
    for obs, actions, allowed, step in scenarios:
        assert frozen.filter_actions(obs, actions, list(allowed), step) == \
            factors.filter_actions(obs, actions, list(allowed), step)
    assert frozen.decision_events == factors.decision_events
    # Record-parity attributes agree as well.
    assert factors.counterevidence is False
    assert factors.min_damage_support == 0
    assert factors.life_step_offset == 0
    assert factors.recall_mode == "fema_knn"
    assert factors.decision_events[0].query_key.sector_delta == 0
    assert factors.decision_events[0].query_key.distance_band == 0


def test_fema_ce_requires_strictly_more_damage_votes(memory_factory):
    memory, resolver = memory_factory([
        {"agent": (2.0, 2.0), "integrity": 80.0},   # damage at the query position
        {"agent": (3.0, 2.0), "integrity": 100.0},  # safe nearby
    ])
    base = _factors_adapter(memory, resolver, k=2)
    strict = _factors_adapter(memory, resolver, k=2, counterevidence=True, veto_rule="damage_gt_safe")
    # Tie (1 damage vs 1 safe): the registered damage_ge_safe rule vetoes, the
    # F_CE strict rule does not.
    assert base.filter_actions(QUERY_OBSERVATION, ACTIONS, [0, 1], 1) == [1]
    assert strict.filter_actions(QUERY_OBSERVATION, ACTIONS, [0, 1], 1) == [0, 1]
    assert base.decision_events[0].vetoed is True
    assert strict.decision_events[0].vetoed is False
    assert (strict.decision_events[0].damage_support, strict.decision_events[0].safe_support) == (1, 1)
    assert strict.counterevidence is True
    assert strict.veto_rule == "damage_gt_safe"


def test_fema_mds_blocks_vetoes_below_the_support_floor(memory_factory):
    memory, resolver = memory_factory([
        {"agent": (2.0, 2.0), "integrity": 80.0},   # single damage vote
    ])
    base = _factors_adapter(memory, resolver, k=1)
    gated = _factors_adapter(memory, resolver, k=1, min_damage_support=2)
    # One damage vote vetoes under the base rule but not under min_damage_support=2.
    assert base.filter_actions(QUERY_OBSERVATION, ACTIONS, [0, 1], 1) == [1]
    assert gated.filter_actions(QUERY_OBSERVATION, ACTIONS, [0, 1], 1) == [0, 1]
    assert base.decision_events[0].vetoed is True
    assert gated.decision_events[0].vetoed is False
    assert gated.decision_events[0].damage_support == 1
    assert gated.min_damage_support == 2
    # Two damage votes clear the floor and veto again.
    memory2, resolver2 = memory_factory([
        {"agent": (2.0, 2.0), "integrity": 80.0},
        {"agent": (2.2, 2.0), "integrity": 80.0},
    ])
    gated2 = _factors_adapter(memory2, resolver2, k=2, min_damage_support=2)
    assert gated2.filter_actions(QUERY_OBSERVATION, ACTIONS, [0, 1], 1) == [1]
    assert gated2.decision_events[0].vetoed is True


def test_fema_records_full_and_visibility_rule(memory_factory):
    memory, resolver = memory_factory([
        {"agent": (2.0, 2.0), "integrity": 80.0, "step": 1},
        {"agent": (6.0, 2.0), "integrity": 100.0, "step": 150},
    ])
    records = fema_records_full(memory, resolver, body_key=body())
    by_step = {record.step_in_life: record for record in records}
    assert set(by_step) == {1, 150}
    early, late = by_step[1], by_step[150]
    assert early.key.outcome is OutcomeType.DAMAGED
    assert late.key.outcome is OutcomeType.NO_EFFECT
    assert early.valid_from == 1 and early.valid_to == 101
    assert late.valid_from == 150 and late.valid_to == 250
    assert all(record.lifecycle is LifecycleState.ACTIVE for record in records)
    # Frozen EpisodicMemory.recall visibility rule (episodic_memory.py:114-121).
    assert fema_record_visible(early, 10) is True
    assert fema_record_visible(early, 101) is True
    assert fema_record_visible(early, 102) is False  # TTL expiry
    assert fema_record_visible(late, 10) is False    # future atom
    assert fema_record_visible(late, 210) is True    # continuous clock reaches it
    assert fema_record_visible(late, 251) is False


def test_fema_clock_visibility_changes_the_vote(memory_factory):
    memory, resolver = memory_factory([
        {"agent": (2.0, 2.0), "integrity": 80.0, "step": 1},    # damage, expires at 101
        {"agent": (6.0, 2.0), "integrity": 100.0, "step": 150}  # safe, future at t=10
    ])
    base = _factors_adapter(memory, resolver, k=2)
    clocked = _factors_adapter(memory, resolver, k=2, life_clock=True, life_step_offset=200)
    # Base: both records visible -> 1 damage vs 1 safe -> ge rule vetoes.
    assert base.filter_actions(QUERY_OBSERVATION, ACTIONS, [0, 1], 10) == [1]
    # F_CLOCK: effective clock 210 expires the early damage atom (valid_to=101);
    # only the safe record remains -> no veto. The late record becomes visible.
    assert clocked.filter_actions(QUERY_OBSERVATION, ACTIONS, [0, 1], 10) == [0, 1]
    assert base.decision_events[0].vetoed is True
    assert clocked.decision_events[0].vetoed is False
    assert (clocked.decision_events[0].damage_support, clocked.decision_events[0].safe_support) == (0, 1)
    assert clocked.life_clock is True
    assert clocked.life_step_offset == 200


def test_fema_recall_v41_exact_key_replaces_knn(memory_factory):
    damage_specs = [{"agent": (4.0 + 0.2 * i, 2.0), "integrity": 80.0} for i in range(5)]
    safe_specs = [{"agent": (2.0 + 0.2 * i, 2.0), "integrity": 100.0} for i in range(3)]
    memory, resolver = memory_factory(safe_specs + damage_specs)
    base = _factors_adapter(memory, resolver, k=5)
    recall41 = _factors_adapter(memory, resolver, k=5, recall_mode="v41_key")
    # Base k-NN (k=5): the three near safe records + two damage records vote
    # (2 damage vs 3 safe) -> no veto.
    assert base.filter_actions(QUERY_OBSERVATION, ACTIONS, [0, 1], 1) == [0, 1]
    assert (base.decision_events[0].damage_support, base.decision_events[0].safe_support) == (2, 3)
    # v41_key recall: every exact-key record votes (5 damage vs 3 safe, the
    # registered damage_ge_safe rule) -> veto.
    assert recall41.filter_actions(QUERY_OBSERVATION, ACTIONS, [0, 1], 1) == [1]
    assert (recall41.decision_events[0].damage_support, recall41.decision_events[0].safe_support) == (5, 3)
    assert recall41.decision_events[0].vetoed is True
    assert recall41.recall_mode == "v41_key"
    assert len(recall41.decision_events[0].memory_read_references) == 8


def test_fema_decision_v41_frozen_decision_over_knn_recall(memory_factory):
    memory, resolver = memory_factory([
        {"agent": (2.0, 2.0), "integrity": 80.0},   # damage at the query position
        {"agent": (6.0, 2.0), "integrity": 100.0},  # safe, farther
    ])
    base = FemaActionAdapter(memory, world_seed=9, body_key=body(), resolver=resolver, scope=Scope.LIFE, k=2)
    v41_decision = _v41_decision_adapter(memory, resolver, k=2)
    # Base FEMA vote: 1 damage >= 1 safe -> veto. The frozen v4.1 decision
    # (min_damage_support=2) abstains: 1 < 2.
    assert base.filter_actions(QUERY_OBSERVATION, ACTIONS, [0, 1], 1) == [1]
    assert v41_decision.filter_actions(QUERY_OBSERVATION, ACTIONS, [0, 1], 1) == [0, 1]
    assert base.decision_events[0].vetoed is True
    assert v41_decision.decision_events[0].vetoed is False
    assert (v41_decision.decision_events[0].damage_support, v41_decision.decision_events[0].safe_support) == (1, 1)
    assert v41_decision.decision_events[0].memory_read_references[0] in set(memory._atoms)
    assert v41_decision.counterevidence is True
    assert v41_decision.min_damage_support == 2
    assert v41_decision.life_step_offset == 0

    # Tie 2 vs 2: the base ge rule vetoes, the v4.1 strict rule does not.
    memory2, resolver2 = memory_factory([
        {"agent": (2.0, 2.0), "integrity": 80.0},
        {"agent": (2.2, 2.0), "integrity": 80.0},
        {"agent": (3.0, 2.0), "integrity": 100.0},
        {"agent": (3.2, 2.0), "integrity": 100.0},
    ])
    base2 = FemaActionAdapter(memory2, world_seed=9, body_key=body(), resolver=resolver2, scope=Scope.LIFE, k=4)
    v41_decision2 = _v41_decision_adapter(memory2, resolver2, k=4)
    assert base2.filter_actions(QUERY_OBSERVATION, ACTIONS, [0, 1], 1) == [1]
    assert v41_decision2.filter_actions(QUERY_OBSERVATION, ACTIONS, [0, 1], 1) == [0, 1]
    assert (v41_decision2.decision_events[0].damage_support, v41_decision2.decision_events[0].safe_support) == (2, 2)


def test_fema_decision_bridge_abstains_on_empty_memory(tmp_path):
    n = next(_FACTORY_COUNTER)
    log_id = f"episode-{n}"
    episode_path = tmp_path / f"{log_id}.jsonl"
    log = JsonlEventLog(episode_path)
    log.append("reset", 0, {"world_seed": 7})
    journal = EpisodicJournal(tmp_path / f"memory-{n}.jsonl", arm_id="a", life_id="life-1", projector_version="p4")
    resolver = SourceResolver({log_id: episode_path})
    memory = EpisodicMemory(arm_id="a", life_id="life-1", config=config(), resolver=resolver, journal=journal)
    adapter = _v41_decision_adapter(memory, resolver, k=3)
    assert adapter.filter_actions(QUERY_OBSERVATION, ACTIONS, [0, 1], 1) == [0, 1]
    assert adapter.decision_events[0].vetoed is False
    assert adapter.decision_events[0].memory_read_references == ()


def test_factors_adapter_rejects_unknown_recall_mode(memory_factory):
    memory, resolver = memory_factory([])
    with pytest.raises(ValueError):
        _factors_adapter(memory, resolver, recall_mode="raw_distance")
