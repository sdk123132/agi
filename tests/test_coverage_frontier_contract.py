"""docs/1636 contract locks for coverage-frontier exploration (DEFAULT OFF)."""
from __future__ import annotations

import inspect
import json
import math
from pathlib import Path

from viability_agi.chain import MechAgent, MechLearner
from viability_agi.environment import Observation, ViabilityEnv
from viability_agi.episode import make_world, run_episode

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "results" / "mech_online_baseline_1613.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"


def _learner():
    return MechLearner.from_dict(
        json.loads(LEARNER.read_text(encoding="utf-8"))["learner"])


def _obs(pos, energy=50.0, resources=()):
    return Observation(position=pos, energy=energy, integrity=60.0, step=1,
                       alive=True, visible_resources=list(resources),
                       visible_hazards=[])


def _agent():
    a = MechAgent(_learner(), mode="mechanism", seed=7, horizon=3,
                  advance_sim=True, coverage_explore=True)
    a.reset()   # coverage ledger is initialised in reset()
    return a


def test_k1_default_off_bitexact():
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    for row in base["rows"][:6]:
        learner = _learner()
        agent = MechAgent(learner, mode="mechanism", seed=row["seed"], horizon=3)
        assert agent.coverage_explore is False
        env = ViabilityEnv(make_world(row["world"]))
        ep = run_episode(env, agent, horizon=base["horizon"])
        assert ep.action_counts == row["action_counts"]
        assert ep.energy == row["energy"]


def test_k2_no_world_truth():
    for fn in (MechAgent._cov_mark, MechAgent._cov_frontier):
        src = inspect.getsource(fn)
        assert "cfg.resources" not in src and "config.resources" not in src
    src = inspect.getsource(MechAgent._direction)
    i = src.find("elif self.coverage_explore")
    j = src.find("else:", i)
    block = src[i:j]
    assert "cfg.resources" not in block


def test_k3_coverage_monotone():
    a = _agent()
    a._cov_mark((2.0, 2.0))
    n1 = len(a._cov_uncovered)
    a._cov_mark((6.0, 2.0))
    n2 = len(a._cov_uncovered)
    a._cov_mark((6.0, 2.0))   # repeat visit: no change
    n3 = len(a._cov_uncovered)
    assert n2 <= n1 and n3 == n2
    assert n1 < 41 * 41      # some coverage happened (0.5 grid)


def test_k4_direction_toward_frontier():
    a = _agent()
    a._cov_mark((2.0, 2.0))
    ob = _obs((2.0, 2.0))
    f = a._cov_frontier(ob.position)
    dx, dy = a._direction(ob)
    # moving along (dx,dy) must reduce distance to the frontier target
    d0 = math.hypot(f[0] - 2.0, f[1] - 2.0)
    d1 = math.hypot(f[0] - (2.0 + dx), f[1] - (2.0 + dy))
    assert d1 < d0


def test_k5_mutation_away_increases_distance():
    a = _agent()
    a._cov_mark((2.0, 2.0))
    ob = _obs((2.0, 2.0))
    f = a._cov_frontier(ob.position)
    d0 = math.hypot(f[0] - 2.0, f[1] - 2.0)
    # mutation: step directly AWAY from the frontier target
    ux, uy = (2.0 - f[0]) / d0, (2.0 - f[1]) / d0
    d1 = math.hypot(f[0] - (2.0 + ux), f[1] - (2.0 + uy))
    assert d1 > d0                      # away-step detectably worse
    # while the real frontier-directed step reduces it (K4)
    dx, dy = a._direction(ob)
    d2 = math.hypot(f[0] - (2.0 + dx), f[1] - (2.0 + dy))
    assert d2 < d0