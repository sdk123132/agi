"""docs/1250: contract tests for HazardFlagAgent (six default-off hazard flags).

Contracts:
  1. six flags default off
  2. default branch soundness: certify_constraint=False + flags off => bit-identical
     to pure CuriosityAgent (CertTTLAgent docstring guarantee)
  3. p1_f1 tightens clearance disc (1.5 -> 1.0)
  4. v3_r5 sidestep guard fires on a constructed fallback scene
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts", ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import pytest  # noqa: E402

import curiosity_exploration as CE  # noqa: E402
from curiosity_exploration import CuriosityAgent  # noqa: E402
from hazard_flag_agent import HazardFlagAgent, HAZ_TIGHT  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

V015 = dict(plan=True, marginal_pricing=True, frontier_pick="cells", harvest_first=True)
FLAGS = ("p1_f1", "p1_f2_snap", "p1_f2_reject", "p1_f3", "v3_r1", "v3_f3",
         "v3_r3", "v8_haz_snap", "v8_chaos_rest", "v3_r5")


def _trace(agent, cfg, n=120):
    env = ViabilityEnv(cfg)
    agent.reset()
    obs = env.reset()
    out = []
    for _ in range(n):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        out.append((round(obs.energy, 6), round(obs.position[0], 6),
                    round(obs.position[1], 6), a.kind.value))
    return out


def test_six_flags_default_off():
    cfg = perturbed_world("clean", 5400000)
    ag = HazardFlagAgent(cfg, **V015)
    for f in FLAGS:
        assert getattr(ag, f) is False, f"flag {f} should default off"


def test_default_branch_bit_identical_to_curiosity():
    # certify_constraint=False => pure CuriosityAgent path; flags off => no override
    cfg = perturbed_world("clean", 5400000)
    pure = CuriosityAgent(cfg, **V015)
    # HazardFlagAgent forces certify_constraint=True; to test the pure path we
    # construct with certify disabled via the certified agent base directly.
    from cert_ttl_agent import CertTTLAgent
    base = CertTTLAgent(cfg, certify_constraint=False, drift_invalidate=False,
                        cert_ttl=None, invalidate_scope="none", **V015)
    t_pure = _trace(pure, cfg)
    t_base = _trace(base, cfg)
    assert t_pure == t_base, "certify_constraint=False must be bit-identical to CuriosityAgent"


def test_p1_f1_tightens_clearance():
    cfg = perturbed_world("clean", 5400000)
    ag_off = HazardFlagAgent(cfg, p1_f1=False, **V015)
    ag_on = HazardFlagAgent(cfg, p1_f1=True, **V015)
    # place a hazard memory at origin; probe a point at distance 1.2 (between 1.0 and 1.5)
    for ag in (ag_off, ag_on):
        ag.hazs = {0: {"x": 0.0, "y": 0.0}}
    px, py = 1.2, 0.0
    assert ag_off._inside_hazard(px, py) is True   # 1.2 <= 1.5 (HAZ_CLEAR)
    assert ag_on._inside_hazard(px, py) is False   # 1.2 > 1.0 (HAZ_TIGHT)
    assert HAZ_TIGHT == 1.0


def test_v3_r5_guard_fires_on_fallback():
    # construct a scene: agent at (0,0), target straight ahead into a hazard disc,
    # both sidesteps blocked => fallback => guard fires (rest mode)
    cfg = perturbed_world("clean", 5400000)
    ag = HazardFlagAgent(cfg, p1_f1=True, v3_r3=True, v3_r5=True, v3_r5_mode="rest", **V015)
    ag.reset()
    # surround with hazards so any landing is inside => fallback guaranteed
    ag.hazs = {i: {"x": float(x), "y": float(y)}
               for i, (x, y) in enumerate([(0, 0), (2, 0), (-2, 0), (0, 2), (0, -2),
                                           (2, 2), (-2, -2), (2, -2), (-2, 2)])}
    ag.stride = 1.0
    ag.cal_stride = False
    a = ag._move_toward((0.0, 0.0), 3.0, 0.0)
    assert len(ag.v3_r5_fires) >= 1, "v3_r5 should fire on a fully-blocked fallback"
    assert a.kind.value == "rest", "rest mode should yield rest on fallback"