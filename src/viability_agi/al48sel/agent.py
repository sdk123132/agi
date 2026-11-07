# -*- coding: utf-8 -*-
"""AL48 agents: the adaptation-mode selector on the AL32 dynamic-body harness.

The selector is AL42 mine-3's SelectorAgent REUSED READ-ONLY (import, zero
duplication, zero modification) -- nocap sampling + convergence-armed
two-sided CUSUM (k=0.05, h=0.25; first n_arm=2 exact samples of the life do
not feed the detector) + epoch restart (P_s<-1e6, CUSUM reset). Both modes
share the same RLS update (AL17 information equivalence); the mode state is
a reporting/epoch bookkeeping quantity.

This module only adds the dispatch + the custom life runner for cells that
harness_al32.run_life cannot express (selector arm; S07/S14 static truth
families). Non-selector arms on AL32 families go through harness_al32
itself (bit-exactness by construction).

[ALGO-LAB 探索]
"""
from __future__ import annotations

import os
import sys
from dataclasses import replace

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
AL32_DIR = HERE
AL42_DIR = HERE
for p in (AL32_DIR, AL42_DIR, HERE, os.path.join(ROOT, "src"), ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

import harness_al32 as H  # noqa: E402  binds the pinned module FIRST (md5)
from al42_agent import make_agent42  # noqa: E402  read-only reuse (AL42)
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

HORIZON = H.HORIZON

# AL42 static truth families (prior 1.0 != truth) -- same definitions as the
# AL42 mine-3 probe, now at formal scale
STATIC_TRAJ = {"S07_static": [0.7] * HORIZON, "S14_static": [1.4] * HORIZON}
STATIC_FAMS = ("F0_static", "S07_static", "S14_static")
DYN_FAMS = ("F1_step_up", "F2_step_back", "F3_drift")

SELECTOR_CUSUM = {"k": 0.05, "h": 0.25}   # AL32 frozen detector
SELECTOR_N_ARM = 2                        # AL42 convergence arming


def truth_of(family: str, band: int, seed: int):
    """Truth trajectory + change points, arm-independent (pairing)."""
    if family in STATIC_TRAJ:
        return list(STATIC_TRAJ[family]), {}
    return H.make_traj(family, band, seed)


def run_life_custom(arm: str, family: str, band: int, seed: int) -> dict:
    """One life for arms/cells outside harness_al32's dispatch (selector on
    any family; nocap/v2/static-family arms). The loop body is the
    harness_al32.run_life loop VERBATIM (same op order); the record carries
    the same fields plus selector det_log."""
    cfg = transfer_world("same_density", int(seed))
    traj, chg = truth_of(family, band, seed)
    env = ViabilityEnv(cfg)
    if arm == "selector":
        agent = make_agent42("selector", cfg, traj)
    else:
        agent = H.make_agent(arm, cfg, traj)
    agent.reset()
    obs = env.reset()
    steps = 0
    for t in range(HORIZON):
        if not obs.alive:
            break
        env.config = replace(env.config, max_move_distance=float(traj[t]))
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    rec = {"arm": arm, "family": family, "band": band, "seed": int(seed),
           "steps": steps, "survived": bool(obs.alive), "changes": chg,
           "truth_traj": [round(float(v), 4) for v in traj],
           "traj_plan": list(agent.traj_plan),
           "traj_move": list(agent.traj_move)}
    if hasattr(agent, "diag"):
        rec.update(agent.diag())
    if hasattr(agent, "sample_log"):
        rec["sample_log"] = list(agent.sample_log)
    if hasattr(agent, "det_log"):
        rec["det_log"] = list(agent.det_log)
    return rec


def run_job(job: dict) -> dict:
    """job = {arm, family, band, seed}. Dynamic non-selector cells are
    delegated to harness_al32.run_life itself (bit-exact by construction);
    everything else goes through run_life_custom."""
    arm, family = job["arm"], job["family"]
    task = (arm, family, job["band"], job["seed"])
    if family in DYN_FAMS and arm != "selector":
        rec = H.run_life(task)
    else:
        rec = run_life_custom(arm, family, job["band"], job["seed"])
    return rec
