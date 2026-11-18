"""docs/1665/1666 contract locks for the cross-device RSI (CuriosityAgent).

K1: default off reproduces the host action stream bit-for-bit (50 steps,
    2 seeds, both families).
K2: certified library is exactly {harvest_first} and the source reads no
    world truth (cfg.resources / config.resources forbidden).
K3: adoption only from the library (empty library => no adoption).
K4: closed-loop smoke on a T2 seed: self-adopt happens early and the agent
    then behaves with harvest_first semantics.
"""
from __future__ import annotations

import inspect
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from scripts.curiosity_exploration import CuriosityAgent  # noqa: E402
from scripts.rsi_curiosity_1665 import (  # noqa: E402
    CERTIFIED_FIXES_C, RSICuriosityAgent)
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

HORIZON = 300


def _kwargs():
    return dict(plan=True, marginal_pricing=True, frontier_pick="cells",
                sweep_cutoff=0.95, deep_sweep=False, harvest_first=False)


def _run(fam, seed, cls, **extra):
    ag = cls(perturbed_world(fam, seed), **_kwargs(), **extra)
    ag.reset()
    env = ViabilityEnv(perturbed_world(fam, seed))
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return ag, obs


def test_k1_default_off_bitexact():
    for fam, seed in (("p_body", 8400000), ("clean", 8500000)):
        host = CuriosityAgent(perturbed_world(fam, seed), **_kwargs())
        host.reset()
        mine = RSICuriosityAgent(perturbed_world(fam, seed), **_kwargs())
        mine.reset()
        e1 = ViabilityEnv(perturbed_world(fam, seed))
        e2 = ViabilityEnv(perturbed_world(fam, seed))
        o1, o2 = e1.reset(), e2.reset()
        for _ in range(50):
            if not o1.alive:
                break
            a1 = host.act(o1)
            a2 = mine.act(o2)
            assert (a1.kind, a1.dx, a1.dy) == (a2.kind, a2.dx, a2.dy)
            r1 = e1.step(a1)
            r2 = e2.step(a2)
            host.learn_step(a1, r1.info, r1.observation)
            mine.learn_step(a2, r2.info, r2.observation)
            o1, o2 = r1.observation, r2.observation
        assert mine.rsi_c_journal == []


def test_k2_library_no_oracle():
    assert CERTIFIED_FIXES_C == {"harvest_first"}
    src = inspect.getsource(RSICuriosityAgent)
    assert "cfg.resources" not in src and "config.resources" not in src


def test_k3_adoption_only_from_library(monkeypatch):
    import scripts.rsi_curiosity_1665 as mod
    ag, obs = _run("p_body", 8400000, RSICuriosityAgent, rsi_c_enabled=True)
    monkeypatch.setattr(mod, "CERTIFIED_FIXES_C", set())
    ag2, _ = _run("p_body", 8400000, RSICuriosityAgent, rsi_c_enabled=True)
    assert ag2._self_adopted is False
    assert ag2.rsi_c_journal == []


def test_k4_closed_loop_smoke():
    ag, obs = _run("p_body", 8400000, RSICuriosityAgent, rsi_c_enabled=True)
    assert ag._self_adopted is True
    assert ag.harvest_first is True
    assert ag.rsi_c_journal[0]["fix"] == "harvest_first"
    assert ag.rsi_c_journal[0]["step"] <= 60   # early adoption (docs/1666)
