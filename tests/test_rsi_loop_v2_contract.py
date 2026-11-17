"""docs/1652 contract locks for RSI v2 (two detectors -> two certified fixes).

DEFAULT OFF: rsi_v2_enabled=False reproduces MechAgent bit-for-bit (K1).
The introspective probe must be veridical in BOTH directions (K2).
The certified library admits no oracle reading (K3) and adoption only
happens for library members (K4).  K5 is a closed-loop smoke on a J2 seed.
"""
from __future__ import annotations

import inspect
import json
from pathlib import Path

from viability_agi.chain import MechAgent, MechLearner
from viability_agi.chain.rsi_loop import CERTIFIED_FIXES_V2, RSILoopV2Agent
from viability_agi.environment import Observation, ViabilityEnv
from viability_agi.episode import make_world, run_episode

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "results" / "mech_online_baseline_1613.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"


def _learner():
    return MechLearner.from_dict(
        json.loads(LEARNER.read_text(encoding="utf-8"))["learner"])


def _obs(position=(20.0, 20.0), energy=50.0, step=0):
    return Observation(position=position, energy=energy, integrity=10.0,
                       step=step, alive=True, visible_resources=[],
                       visible_hazards=[])


def test_k1_default_off_bitexact():
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    for row in base["rows"][:6]:
        learner = _learner()
        agent = RSILoopV2Agent(learner, mode="mechanism", seed=row["seed"],
                               horizon=3, advance_sim=True)  # rsi_v2 default off
        assert agent.rsi_v2_enabled is False
        env = ViabilityEnv(make_world(row["world"]))
        ep = run_episode(env, agent, horizon=base["horizon"])
        assert ep.action_counts == row["action_counts"]
        assert ep.energy == row["energy"]
        assert agent.rsi_journal == []


def test_k2_probe_veridical_both_directions():
    learner = _learner()
    blind = RSILoopV2Agent(learner, mode="mechanism", seed=1, horizon=3,
                           advance_sim=False, rsi_v2_enabled=True)
    assert blind._selftest_lookahead_freeze(_obs()) is True   # defect present
    sighted = RSILoopV2Agent(learner, mode="mechanism", seed=1, horizon=3,
                             advance_sim=True, rsi_v2_enabled=True)
    assert sighted._selftest_lookahead_freeze(_obs()) is False  # no defect


def test_k3_library_no_oracle():
    assert CERTIFIED_FIXES_V2 == {"advance_sim", "coverage_explore"}
    src = inspect.getsource(RSILoopV2Agent)
    assert "cfg.resources" not in src and "config.resources" not in src


def test_k4_adoption_only_from_library(monkeypatch):
    from viability_agi.chain import rsi_loop
    learner = _learner()
    agent = RSILoopV2Agent(learner, mode="mechanism", seed=7800000, horizon=3,
                           advance_sim=False, rsi_v2_enabled=True)
    env = ViabilityEnv(make_world(7800000))
    monkeypatch.setattr(rsi_loop, "CERTIFIED_FIXES_V2", {"coverage_explore"})
    run_episode(env, agent, horizon=10)
    assert "advance_sim" not in agent._adopted      # not certified -> not adopted
    assert all(e["fix"] != "advance_sim" for e in agent.rsi_journal)


def test_k5_closed_loop_smoke():
    learner = _learner()
    agent = RSILoopV2Agent(learner, mode="mechanism", seed=7800000, horizon=3,
                           advance_sim=False, rsi_v2_enabled=True)
    env = ViabilityEnv(make_world(7800000))
    run_episode(env, agent, horizon=100)
    fixes = [e["fix"] for e in agent.rsi_journal]
    assert fixes[0] == "advance_sim"                 # D1 fires first
    assert agent._adopted == {"advance_sim", "coverage_explore"}
    detectors = [e["detector"] for e in agent.rsi_journal]
    assert detectors[0] == "D1_lookahead_freeze"
    assert "D2_static_fixed_point" in detectors
