"""docs/1648 contract locks for the RSI loop (DEFAULT OFF)."""
from __future__ import annotations

import json
from pathlib import Path

from viability_agi.chain import MechAgent, MechLearner
from viability_agi.chain.rsi_loop import RSILoopAgent
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import make_world, run_episode

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "results" / "mech_online_baseline_1613.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"


def _learner():
    return MechLearner.from_dict(
        json.loads(LEARNER.read_text(encoding="utf-8"))["learner"])


def test_k1_default_off_bitexact():
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    for row in base["rows"][:6]:
        learner = _learner()
        agent = RSILoopAgent(learner, mode="mechanism", seed=row["seed"],
                             horizon=3, advance_sim=True)  # rsi_enabled default False
        assert agent.rsi_enabled is False
        env = ViabilityEnv(make_world(row["world"]))
        ep = run_episode(env, agent, horizon=base["horizon"])
        assert ep.action_counts == row["action_counts"]
        assert ep.energy == row["energy"]
        assert agent.rsi_journal == []


def test_k2_self_adopt_only_on_static():
    learner = _learner()
    agent = RSILoopAgent(learner, mode="mechanism", seed=7600000, horizon=3,
                         advance_sim=True, rsi_enabled=True)
    env = ViabilityEnv(make_world(7600000))
    run_episode(env, agent, horizon=100)
    assert agent._self_adopted is True
    assert agent.coverage_explore is True
    assert any(e["event"] == "self_adopt" for e in agent.rsi_journal)


def test_k3_certified_library_no_oracle():
    from viability_agi.chain import rsi_loop
    assert rsi_loop.CERTIFIED_FIXES == {"coverage_explore"}
    import inspect
    src = inspect.getsource(RSILoopAgent)
    assert "cfg.resources" not in src and "config.resources" not in src