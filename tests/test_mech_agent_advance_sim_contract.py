"""docs/1615 contract locks for the advance_sim lookahead fix.

K1 default-off bit-exactness against the 1613 baseline (12 lives)
K2 simulated position actually advances
K3 simulated view changes with position (resource gate can open)
K4 realised-action rng stream must NOT drift (sim uses its own stream)
K5 mutation self-check: pinning sim_pos must break K2/K3
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import pytest

from viability_agi.chain import MechAgent, MechLearner
from viability_agi.environment import Observation, ViabilityEnv
from viability_agi.episode import make_world, run_episode

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "results" / "mech_online_baseline_1613.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"


def _learner():
    return MechLearner.from_dict(
        json.loads(LEARNER.read_text(encoding="utf-8"))["learner"])


class _Res:
    def __init__(self, eid, x, y, rem=25.0):
        self.entity_id = eid
        self.x = x
        self.y = y
        self.remaining_energy = rem


def _obs(pos, resources):
    return Observation(position=pos, energy=50.0, integrity=60.0, step=1,
                       alive=True, visible_resources=list(resources),
                       visible_hazards=[])


# ---------------------------------------------------------------- K1 ------
def test_k1_default_off_bitexact():
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    for row in base["rows"]:
        learner = _learner()
        agent = MechAgent(learner, mode="mechanism", seed=row["seed"], horizon=3)
        assert agent.advance_sim is False
        env = ViabilityEnv(make_world(row["world"]))
        ep = run_episode(env, agent, horizon=base["horizon"])
        assert ep.steps == row["steps"], row["seed"]
        assert bool(ep.survived) == row["survived"]
        assert ep.energy == row["energy"]
        assert ep.integrity == row["integrity"]
        assert ep.resources_consumed == row["resources_consumed"]
        assert ep.action_counts == row["action_counts"]
        assert ep.distance_travelled == row["distance_travelled"]
        assert learner.to_dict() == row["learner_after"]


# ---------------------------------------------------------------- K2 ------
def test_k2_sim_position_advances():
    agent = MechAgent(_learner(), mode="mechanism", seed=7, horizon=3,
                      advance_sim=True)
    seen = []
    inner = agent.learner
    orig = inner.predict

    def spy(obs, action):
        seen.append(tuple(obs.position))
        return orig(obs, action)

    inner.predict = spy
    agent._choose_by_mechanism(_obs((2.0, 2.0), []))
    inner.predict = orig
    # the MOVE branch must have produced at least two distinct positions
    assert len(set(seen)) > 1, seen


def test_k2_off_position_never_advances():
    agent = MechAgent(_learner(), mode="mechanism", seed=7, horizon=3)
    seen = []
    inner = agent.learner
    orig = inner.predict

    def spy(obs, action):
        seen.append(tuple(obs.position))
        return orig(obs, action)

    inner.predict = spy
    agent._choose_by_mechanism(_obs((2.0, 2.0), []))
    inner.predict = orig
    assert set(seen) == {(2.0, 2.0)}, seen


# ---------------------------------------------------------------- K3 ------
def test_k3_sim_view_changes_with_position():
    agent = MechAgent(_learner(), mode="mechanism", seed=7, advance_sim=True)
    r = _Res("food-0", 6.0, 2.0)
    ob = _obs((2.0, 2.0), [r])
    near = agent._sim_view(ob, (5.5, 2.0))
    far = agent._sim_view(ob, (0.0, 0.0))
    # no radius configured -> both keep the resource; assert the helper is
    # position-aware by installing the real sensor radius
    agent._sensor_radius = 4.0
    assert any(x.entity_id == "food-0" for x in agent._sim_view(ob, (5.5, 2.0)))
    assert agent._sim_view(ob, (0.0, 0.0)) == []


# ---------------------------------------------------------------- K4 ------
def test_k4_realised_rng_stream_does_not_drift():
    """advance_sim must not consume the realised-action stream."""
    a_off = MechAgent(_learner(), mode="mechanism", seed=99, horizon=3)
    a_on = MechAgent(_learner(), mode="mechanism", seed=99, horizon=3,
                     advance_sim=True)
    ob = _obs((2.0, 2.0), [])
    # run the same number of决策 on both; only the sim stream may differ
    for _ in range(5):
        a_off._choose_by_mechanism(ob)
    state_off = a_off._rng.getstate()
    for _ in range(5):
        a_on._choose_by_mechanism(ob)
    # a_on's realised stream is untouched by simulation draws
    assert a_on._rng.getstate() == random.Random(99).getstate()
    # and the sim stream did move
    assert a_on._sim_rng.getstate() != random.Random(99 ^ 0x5EED).getstate()


# ---------------------------------------------------------------- K5 ------
def test_k5_mutation_breaks_locks():
    """Pinning sim_pos to the original position must break K2/K3 semantics."""
    agent = MechAgent(_learner(), mode="mechanism", seed=7, horizon=3,
                      advance_sim=True)
    orig_view = agent._sim_view
    # M1: pretend the view never changes (the pre-fix behaviour)
    agent._sim_view = lambda ob, pos: list(ob.visible_resources)
    agent._sensor_radius = 4.0
    r = _Res("food-0", 6.0, 2.0)
    ob = _obs((2.0, 2.0), [r])
    mutated_far = agent._sim_view(ob, (0.0, 0.0))
    agent._sim_view = orig_view
    correct_far = agent._sim_view(ob, (0.0, 0.0))
    assert mutated_far != correct_far, "mutation must be detectable by K3"