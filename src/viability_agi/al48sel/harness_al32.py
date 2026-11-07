# -*- coding: utf-8 -*-
"""AL32 harness: one life of one arm in one dynamic-body family world.

Base world = transfer_world("same_density", seed) (mainline docs/130 stride
line base). The stride trajectory is applied by swapping env.config each step
with dataclasses.replace(max_move_distance=s_t) -- the environment clamps
moves by self.config.max_move_distance (:212-213), the agent's beliefs never
auto-follow (self.stride is a constructor-time copy) -- so the body truly
changes under the agent while the observation channels stay legal.

Truth trajectories are produced deterministically per (band, seed, family)
from an isolated numpy Generator, IDENTICALLY across arms (pairing).

[ALGO-LAB 探索]
"""
from __future__ import annotations

import os
import sys
from dataclasses import replace

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for p in (os.path.join(ROOT, "src"), ROOT, HERE,
          os.path.join(ROOT, "algo_lab", "algorithms", "rls_theta"),
          os.path.join(ROOT, "algo_lab", "algorithms", "cal_order")):
    if p not in sys.path:
        sys.path.insert(0, p)

import al32_agent as AL  # noqa: E402  binds the pinned module FIRST
from al32_agent import (DfltAgent, StaticCalAgent, RLSBodyAgent,  # noqa: E402
                       OracleDynAgent)
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

HORIZON = 300
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
STRIDE_PRIOR = 1.0
# AL17 frozen reach-RLS config (al17_prereg.json v4 / al17_frozen.json)
FROZEN_C = {"lam": 1.0, "s_n": 0.15, "P0": 0.25, "max_step": None,
            "decision_margin": 0.0}

FAMILIES = ["F1_step_up", "F2_step_back", "F3_drift", "F0_static"]
BANDS = {"A": 910_000, "B": 910_500, "C": 911_000}
ARMS = ["dflt", "static_cal", "rls", "rls_restart", "rls_nocap",
        "rls_forget", "oracle_dyn"]

_FAM_IDX = {"F0_static": 0, "F1_step_up": 1, "F2_step_back": 2, "F3_drift": 3}


def make_traj(family: str, band: int, seed: int):
    """Deterministic truth trajectory + change points (arm-independent)."""
    rng = np.random.default_rng([int(band), int(seed), _FAM_IDX[family]])
    if family == "F1_step_up":
        t1 = 80 + int(rng.integers(0, 81))          # [80,160]
        traj = [1.0 if t < t1 else 1.4 for t in range(HORIZON)]
        return traj, {"t1": t1}
    if family == "F2_step_back":
        t1 = 80 + int(rng.integers(0, 41))          # [80,120]
        t2 = t1 + 100 + int(rng.integers(0, 41))    # [t1+100, t1+140]
        traj = [1.0 if t < t1 else (1.4 if t < t2 else 1.0)
                for t in range(HORIZON)]
        return traj, {"t1": t1, "t2": t2}
    if family == "F3_drift":
        traj = [round(min(1.4, 1.0 + 0.005 * max(0, t - 40)), 6)
                for t in range(HORIZON)]
        return traj, {"t0": 40, "eps": 0.005, "t_end": 120}
    if family == "F0_static":
        return [1.0] * HORIZON, {}
    raise ValueError(family)


def make_agent(arm: str, cfg, traj):
    theta = dict(THETA)
    if arm == "dflt":
        return DfltAgent(cfg, plan=True, theta=theta)
    if arm == "static_cal":
        return StaticCalAgent(cfg, plan=True, theta=theta,
                              self_calibrate=True, reach_mode="fit",
                              cal_stride=True, stride_prior=STRIDE_PRIOR)
    if arm == "rls":
        return RLSBodyAgent(cfg, plan=True, theta=theta,
                            stride_prior=STRIDE_PRIOR, rls_cfg=FROZEN_C,
                            stride_lam=1.0, probe_cap=4,
                            sentinel=None, cusum=None)
    if arm == "rls_restart":
        return RLSBodyAgent(cfg, plan=True, theta=theta,
                            stride_prior=STRIDE_PRIOR, rls_cfg=FROZEN_C,
                            stride_lam=1.0, probe_cap=4,
                            sentinel={"S": 40, "delta": 10.0},
                            cusum={"k": 0.05, "h": 0.25})
    if arm == "rls_nocap":
        return RLSBodyAgent(cfg, plan=True, theta=theta,
                            stride_prior=STRIDE_PRIOR, rls_cfg=FROZEN_C,
                            stride_lam=1.0, probe_cap=None,
                            sentinel=None, cusum=None)
    if arm == "rls_forget":
        return RLSBodyAgent(cfg, plan=True, theta=theta,
                            stride_prior=STRIDE_PRIOR, rls_cfg=FROZEN_C,
                            stride_lam=0.95, probe_cap=None,
                            sentinel=None, cusum=None)
    if arm == "rls_restart_v2":
        # post-hoc arm (prereg amendment 1): wide-net sampling (no cap)
        # + sentinel + CUSUM restart -- the mechanism-correct component form.
        return RLSBodyAgent(cfg, plan=True, theta=theta,
                            stride_prior=STRIDE_PRIOR, rls_cfg=FROZEN_C,
                            stride_lam=1.0, probe_cap=None,
                            sentinel={"S": 40, "delta": 10.0},
                            cusum={"k": 0.05, "h": 0.25})
    if arm == "oracle_dyn":
        theta["forage_est"] = 1.0   # family reach truth (privileged)
        return OracleDynAgent(cfg, plan=True, theta=theta, traj=traj)
    raise ValueError(arm)


def run_life(task, wrap: bool = True):
    """task = (arm, family, band, seed). wrap=False runs the same agents on
    the unwrapped static world (anchor A2: wrapper silence)."""
    arm, family, band, seed = task
    cfg = transfer_world("same_density", int(seed))
    traj, chg = make_traj(family, band, seed)
    env = ViabilityEnv(cfg)
    agent = make_agent(arm, cfg, traj)
    agent.reset()
    obs = env.reset()
    steps = 0
    for t in range(HORIZON):
        if not obs.alive:
            break
        if wrap:
            # the body changes: only max_move_distance moves, all other
            # fields are byte-identical (frozen dataclass replace)
            env.config = replace(env.config, max_move_distance=float(traj[t]))
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    rec = {"arm": arm, "family": family, "band": band, "seed": int(seed),
           "steps": steps, "survived": bool(obs.alive),
           "changes": chg,
           "truth_traj": [round(float(v), 4) for v in traj],
           "traj_plan": list(agent.traj_plan),
           "traj_move": list(agent.traj_move)}
    if hasattr(agent, "diag"):
        rec.update(agent.diag())
    if hasattr(agent, "sample_log"):
        rec["sample_log"] = list(agent.sample_log)
    return rec
