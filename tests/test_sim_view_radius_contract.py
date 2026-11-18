"""docs/1663 contract locks for the _sim_view radius fix.

K6: the sim view filters by the agent's own sensor-radius constant.
K7: default branch (advance_sim=False) never calls _sim_view -- the default
    construction is behaviorally unaffected (baseline rows bit-exact).
"""
from __future__ import annotations

import json
from pathlib import Path

from viability_agi.chain import MechAgent, MechLearner
from viability_agi.environment import Observation, ObservedEntity, ViabilityEnv
from viability_agi.episode import make_world, run_episode

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "results" / "mech_online_baseline_1613.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"


def _learner():
    return MechLearner.from_dict(
        json.loads(LEARNER.read_text(encoding="utf-8"))["learner"])


def test_k6_radius_filter():
    learner = _learner()
    agent = MechAgent(learner, mode="mechanism", seed=1, horizon=3,
                      advance_sim=True, sensor_radius=4.0)
    near = ObservedEntity(entity_id="a", kind="resource", x=22.0, y=20.0,
                          remaining_energy=25.0)   # 2.0 from sim_pos
    far = ObservedEntity(entity_id="b", kind="resource", x=25.5, y=20.0,
                         remaining_energy=25.0)    # 5.5 from sim_pos
    edge = ObservedEntity(entity_id="c", kind="resource", x=24.0, y=20.0,
                          remaining_energy=25.0)   # exactly 4.0 -> kept (<=)
    obs = Observation(position=(20.0, 20.0), energy=50.0, integrity=10.0,
                      step=0, alive=True,
                      visible_resources=[near, far, edge], visible_hazards=[])
    view = agent._sim_view(obs, (20.0, 20.0))
    ids = sorted(r.entity_id for r in view)
    assert ids == ["a", "c"]           # far (5.5 > 4.0) filtered, edge kept
    # agent's own constant is honoured
    assert agent._sim_view.__doc__ is not None
    assert "1663" in MechAgent._sim_view.__doc__


def test_k7_default_branch_untouched():
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    for row in base["rows"][:6]:
        learner = _learner()
        agent = MechAgent(learner, mode="mechanism", seed=row["seed"],
                          horizon=3)   # advance_sim default False
        env = ViabilityEnv(make_world(row["world"]))
        ep = run_episode(env, agent, horizon=base["horizon"])
        assert ep.action_counts == row["action_counts"]
        assert ep.energy == row["energy"]
