"""docs/1656 contract locks for RSI v3 (D3 wandering-without-gain detector).

DEFAULT OFF: rsi_v3_enabled=False reproduces MechAgent bit-for-bit (K1).
K2: library unchanged, no oracle. K3: adoption only from the library.
K4: D3 fires on the wandering signature (synthetic: moves, no meals, net
energy decline) and NOT on productive movement (meals reset the streak).
K5: cross-world smoke -- on p_resource_layout the static detector never
fires but D3 does, and the agent survives like oracle.
"""
from __future__ import annotations

import inspect
import json
from pathlib import Path

from viability_agi.chain import MechAgent, MechLearner
from viability_agi.chain.rsi_loop import RSILoopV3Agent
from viability_agi.environment import Action, ViabilityEnv
from viability_agi.episode import make_world, run_episode
from viability_agi.perturbations import perturbed_world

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
        agent = RSILoopV3Agent(learner, mode="mechanism", seed=row["seed"],
                               horizon=3, advance_sim=True)  # rsi_v3 default off
        assert agent.rsi_v3_enabled is False
        env = ViabilityEnv(make_world(row["world"]))
        ep = run_episode(env, agent, horizon=base["horizon"])
        assert ep.action_counts == row["action_counts"]
        assert ep.energy == row["energy"]
        assert agent.rsi_journal == []


def test_k2_library_unchanged_no_oracle():
    from viability_agi.chain import rsi_loop
    assert rsi_loop.CERTIFIED_FIXES == {"coverage_explore"}
    src = inspect.getsource(RSILoopV3Agent)
    assert "cfg.resources" not in src and "config.resources" not in src


def test_k3_adoption_only_from_library(monkeypatch):
    from viability_agi.chain import rsi_loop
    learner = _learner()
    agent = RSILoopV3Agent(learner, mode="mechanism", seed=7900000,
                           horizon=3, advance_sim=True, rsi_v3_enabled=True)
    env = ViabilityEnv(perturbed_world("p_resource_layout", 7900000))
    monkeypatch.setattr(rsi_loop, "CERTIFIED_FIXES", set())
    run_episode(env, agent, horizon=30)
    assert agent._adopted == set()
    assert agent.rsi_journal == []


def test_k4_d3_signature_only_on_starving_wandering():
    learner = _learner()
    agent = RSILoopV3Agent(learner, mode="mechanism", seed=7900000,
                           horizon=3, advance_sim=True, rsi_v3_enabled=True)
    # synthetic: 5 MOVE steps, no meals, energy falling 50 -> 44
    from viability_agi.environment import Observation
    for i in range(5):
        o = Observation(position=(20.0, 20.0), energy=50.0 - i,
                        integrity=10.0, step=i, alive=True,
                        visible_resources=[], visible_hazards=[])
        a = Action.move(1.0, 0.0)
        agent._update_detectors(o, a)
        agent._self_diagnose(o)
    assert "coverage_explore" in agent._adopted
    assert agent.rsi_journal[-1]["detector"] == "D3_wandering"
    # productive movement resets: new agent, an energy RISE (== meal, the only
    # energy-raising event in this device) breaks the streak
    agent2 = RSILoopV3Agent(learner, mode="mechanism", seed=7900000,
                            horizon=3, advance_sim=True, rsi_v3_enabled=True)
    from viability_agi.environment import ActionType  # noqa: F401
    energies = [50.0, 49.0, 48.0, 70.0, 69.0]  # rise at index 3 == meal
    for i in range(3):
        o = Observation(position=(20.0, 20.0), energy=energies[i],
                        integrity=10.0, step=i, alive=True,
                        visible_resources=[], visible_hazards=[])
        agent2._update_detectors(o, Action.move(1.0, 0.0))
    assert agent2._wander_streak == 3
    o = Observation(position=(21.0, 20.0), energy=energies[3],
                    integrity=10.0, step=3, alive=True,
                    visible_resources=[], visible_hazards=[])
    agent2._update_detectors(o, Action.move(1.0, 0.0))
    assert agent2._wander_streak == 0  # energy rise reset the streak
    o = Observation(position=(22.0, 20.0), energy=energies[4],
                    integrity=10.0, step=4, alive=True,
                    visible_resources=[], visible_hazards=[])
    agent2._update_detectors(o, Action.move(1.0, 0.0))
    assert agent2._wander_streak == 1  # streak restarts, fresh start_e
    assert agent2._adopted == set()


def test_k4b_d4_visible_unreachable_signature():
    from viability_agi.environment import Observation, ObservedEntity
    learner = _learner()
    agent = RSILoopV3Agent(learner, mode="mechanism", seed=7900000,
                           horizon=3, advance_sim=True, rsi_v3_enabled=True)
    # visible usable resource OUT of bite radius (distance 3.0 > 1.0)
    res = ObservedEntity(entity_id="r0", kind="resource", x=23.0, y=20.0,
                         remaining_energy=25.0)
    for i in range(3):
        o = Observation(position=(20.0, 20.0), energy=50.0 - i,
                        integrity=10.0, step=i, alive=True,
                        visible_resources=[res], visible_hazards=[])
        agent._update_detectors(o, Action.forage())
        agent._self_diagnose(o)
    assert "coverage_explore" in agent._adopted
    assert agent.rsi_journal[-1]["detector"] == "D4_visible_unreachable"
    # legit bites: first forage SUCCEEDS (energy rises) => no trigger
    agent2 = RSILoopV3Agent(learner, mode="mechanism", seed=7900000,
                            horizon=3, advance_sim=True, rsi_v3_enabled=True)
    res2 = ObservedEntity(entity_id="r0", kind="resource", x=20.5, y=20.0,
                          remaining_energy=25.0)
    for i, e in enumerate((50.0, 74.0, 73.0)):  # rise at i=1 == meal
        o = Observation(position=(20.0, 20.0), energy=e,
                        integrity=10.0, step=i, alive=True,
                        visible_resources=[res2], visible_hazards=[])
        agent2._update_detectors(o, Action.forage())
        agent2._self_diagnose(o)
    assert agent2._adopted == set()  # real feeding resets before K=3


def test_k5_layout_cross_world_smoke():
    learner = _learner()
    agent = RSILoopV3Agent(learner, mode="mechanism", seed=7900000,
                           horizon=3, advance_sim=True, rsi_v3_enabled=True)
    env = ViabilityEnv(perturbed_world("p_resource_layout", 7900000))
    ep = run_episode(env, agent, horizon=100)
    detectors = {e["detector"] for e in agent.rsi_journal}
    assert "coverage_explore" in agent._adopted
    assert detectors and "D2_static" not in detectors  # static never fires here
    assert ep.resources_consumed > 0
