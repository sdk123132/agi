# -*- coding: utf-8 -*-
"""AL50 worlds: the adaptation-mode selector's BIFURCATION domain -- the
region AL48 §5.5 declared untested ("|Delta| > 0.5 or prior != initial truth
dynamic worlds"): the selector (registered AL48 form) vs rls_nocap vs
rls_restart_v2, plus two AL50 diagnostic arms.

World families (truth trajectories arm-independent per (family, band, seed),
isolated numpy Generator -- harness_al32.make_traj convention; wrapper =
harness_al32's per-step dataclasses.replace(max_move_distance=s_t)):

  G1_step_up_big    t1~U[80,160]   1.0 -> 1.6
      |D|=+0.6 EXCEEDS the +0.5 probe margin: the perpetual +0.5 probe
      requests min(d, s_hat+0.5) = 1.5 < truth 1.6 -> never clamped -> the
      nocap-form exact stream is structurally SILENT after the change
      ("deaf"). Prediction (prereg): selector == nocap bit-identical (no
      samples -> no CUSUM feed -> no restart), net value exactly 0; the
      sentinel's wide request min(d, s_hat+10) still clamps -> v2 / sel_sent
      keep sampling and track. Static-form probe-off arms (static_cal) are
      equally deaf (normal moves request min(1.0, d) = 1.0 < 1.6).
  G1_step_down_big  t1~U[80,160]   1.0 -> 0.4
      |D|=-0.6 downward: ANY move with d > 0.4 clamps -> the stream stays
      alive for every probing arm -> CUSUM-visible. Prediction: selector
      fires on the first post-change sample and snaps (epoch restart),
      nocap crawls (lambda=1 running mean over all history), static_cal
      self-heals by the engine's own downward re-measure overwrite.
  G2_wprior_down    t1~U[120,200]  1.4 -> 0.9   (S14-type birth: prior 1.0,
      truth 1.4 -- mismatch +0.4 < margin so birth samples flow) + a REAL
      in-life change (|D|=-0.5, visible). Both selector mechanisms stressed
      at once: the arming gate must suppress the birth structural FP
      (raw CUSUM fires on the first birth sample e=+0.4: C+=0.35 > h=0.25)
      AND the detector must still fire at t1 (e=-0.5).
  G2_wprior_up      t1~U[120,200]  1.4 -> 2.0
      birth mismatch + upward change BEYOND the margin from the converged
      belief (2.0 > 1.4+0.5) -> deaf after t1 (same structural silence as
      G1_step_up_big, on top of a wrong prior).

Arms:
  static_cal      AL32 frozen arm (mainline one-measurement self-test).
  rls_nocap       nocap form: probe_cap=None (perpetual +0.5 probe stream),
                  no sentinel, no detector -- the batch-equivalent online
                  reference (AL17), the "no-cap" arm of the task.
  selector        AL48 REGISTERED form, read-only reuse (al42 SelectorAgent):
                  nocap sampling + convergence-armed CUSUM (k=0.05, h=0.25,
                  first n_arm=2 exact samples do not feed the detector) +
                  epoch restart (P_s<-1e6).
  rls_restart_v2  AL32 amendment-1 reference: nocap sampling + sentinel
                  (S=40, delta=10) + RAW CUSUM + restart (D2 reference).
  sel_sent        [AL50 diagnostic, non-gating] the selector FRAMEWORK with
                  the AL32 sentinel re-mounted as the sampling component
                  (AL48 §6.3: "v2 的哨兵在其设计域（|D|>0.5 宽网）未废--
                  哨兵作为采样组件回挂，选择器框架不变"). Armed CUSUM kept.
  raw_nocap       [AL50 diagnostic, non-gating, G2 cells only] nocap + RAW
                  (un-armed) CUSUM, no sentinel -- the exact arming
                  counterfactual for D3: its birth-window fires are the
                  structural C_FP events, and its restarts are provably
                  belief-neutral on the exact channel while the stream is
                  identical to nocap's.

The runner loop is harness_al32.run_life's loop VERBATIM (anchor-validated);
only the truth source and the agent factory are AL50's.
[ALGO-LAB 探索]
"""
from __future__ import annotations

import os
import sys
from dataclasses import replace

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
AL32_DIR = HERE
AL42_DIR = HERE
AL48_DIR = os.path.join(ROOT, "algo_lab", "algorithms", "al48_selector")
for p in (AL32_DIR, AL42_DIR, AL48_DIR, HERE, os.path.join(ROOT, "src"), ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

import harness_al32 as H  # noqa: E402  binds the pinned module FIRST (md5)
from al42_agent import SelectorAgent, make_agent42  # noqa: E402  read-only reuse
from al32_agent import RLSBodyAgent  # noqa: E402  read-only reuse
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

HORIZON = H.HORIZON

# AL50 bifurcation families (this module's own truth generator)
FAM_IDX = {"G1_step_up_big": 0, "G1_step_down_big": 1,
           "G2_wprior_down": 2, "G2_wprior_up": 3}
DYN_FAMS = tuple(FAM_IDX)
# AL48 static families (spot-check D4; same constant truths as al48_agent)
STATIC_TRAJ = {"S07_static": [0.7] * HORIZON, "S14_static": [1.4] * HORIZON}
STATIC_FAMS = ("F0_static", "S07_static", "S14_static")
# AL48 dynamic families (anchor path only: my runner must reproduce AL48
# stored lives bit-exactly through the same dispatch)
AL48_DYN_FAMS = ("F1_step_up", "F2_step_back", "F3_drift")

G1_UP_AFTER = 1.6
G1_DOWN_AFTER = 0.4
G2_BASE = 1.4
G2_DOWN_AFTER = 0.9
G2_UP_AFTER = 2.0

SELECTOR_CUSUM = {"k": 0.05, "h": 0.25}   # AL32/AL48 frozen detector
SELECTOR_N_ARM = 2                        # AL42 convergence arming
SENTINEL_S = 40.0                         # AL32 frozen sentinel
SENTINEL_DELTA = 10.0
PROBE_MARGIN = 0.5                        # engine +0.5 probe over-request


class SelSentAgent(SelectorAgent):
    """[AL50 diagnostic] selector framework + sentinel re-mounted.

    Exactly the AL48 registered selector (read-only SelectorAgent: nocap
    sampling, armed CUSUM, epoch restart) with ONE post-construction change:
    the AL32 sentinel (S=40, delta=10 -- identical to rls_restart_v2's
    frozen values, which are also RLSBodyAgent's defaults) is re-mounted as
    the wide-net sampling component, per AL48 §6.3's registration note.
    No estimator, detector or arming change."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.sentinel = {"S": SENTINEL_S, "delta": SENTINEL_DELTA}


def make_traj(family: str, band: int, seed: int):
    """AL50 bifurcation truth trajectory + change points (arm-independent)."""
    rng = np.random.default_rng([int(band), int(seed), FAM_IDX[family]])
    if family == "G1_step_up_big":
        t1 = 80 + int(rng.integers(0, 81))          # [80,160]
        traj = [1.0 if t < t1 else G1_UP_AFTER for t in range(HORIZON)]
        return traj, {"t1": t1}
    if family == "G1_step_down_big":
        t1 = 80 + int(rng.integers(0, 81))          # [80,160]
        traj = [1.0 if t < t1 else G1_DOWN_AFTER for t in range(HORIZON)]
        return traj, {"t1": t1}
    if family == "G2_wprior_down":
        t1 = 120 + int(rng.integers(0, 81))         # [120,200]
        traj = [G2_BASE if t < t1 else G2_DOWN_AFTER for t in range(HORIZON)]
        return traj, {"t1": t1}
    if family == "G2_wprior_up":
        t1 = 120 + int(rng.integers(0, 81))         # [120,200]
        traj = [G2_BASE if t < t1 else G2_UP_AFTER for t in range(HORIZON)]
        return traj, {"t1": t1}
    raise ValueError(family)


def truth_of(family: str, band: int, seed: int):
    """Truth trajectory + change points, arm-independent (pairing).
    AL50 families -> make_traj; AL48 families -> harness_al32.make_traj
    (anchor path); AL48 static families -> constants."""
    if family in STATIC_TRAJ:
        return list(STATIC_TRAJ[family]), {}
    if family in AL48_DYN_FAMS or family in H.FAMILIES:
        # H.FAMILIES covers F0_static (anchor path; AL48's own truth_of
        # routed it to harness_al32.make_traj the same way)
        return H.make_traj(family, band, seed)
    return make_traj(family, band, seed)


def make_agent_al50(arm: str, cfg, traj):
    theta = dict(H.THETA)
    if arm == "static_cal":
        return H.make_agent("static_cal", cfg, traj)
    if arm == "rls_nocap":
        return H.make_agent("rls_nocap", cfg, traj)
    if arm == "rls_restart_v2":
        return H.make_agent("rls_restart_v2", cfg, traj)
    if arm == "selector":
        return make_agent42("selector", cfg, traj)
    if arm == "sel_sent":
        return SelSentAgent(cfg, plan=True, theta=theta,
                            stride_prior=H.STRIDE_PRIOR, rls_cfg=H.FROZEN_C,
                            stride_lam=1.0)
    if arm == "raw_nocap":
        # nocap + RAW (un-armed) CUSUM, no sentinel: the arming
        # counterfactual. Restart form identical to AL32's frozen component.
        return RLSBodyAgent(cfg, plan=True, theta=theta,
                            stride_prior=H.STRIDE_PRIOR, rls_cfg=H.FROZEN_C,
                            stride_lam=1.0, probe_cap=None,
                            sentinel=None, cusum=dict(SELECTOR_CUSUM))
    raise ValueError(arm)


def run_life_custom(arm: str, family: str, band: int, seed: int) -> dict:
    """One life. The loop body is harness_al32.run_life's loop VERBATIM
    (same op order; anchor A2/A3 validates it against the harness itself);
    truth and agent come from AL50's dispatch."""
    cfg = transfer_world("same_density", int(seed))
    traj, chg = truth_of(family, band, seed)
    env = ViabilityEnv(cfg)
    agent = make_agent_al50(arm, cfg, traj)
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
    """job = {arm, family, band, seed}. All AL50 cells go through
    run_life_custom (truth families are AL50's or static constants);
    AL48-family cells are only used by the anchor, where non-selector arms
    may be delegated to harness_al32.run_life itself (bit-exactness by
    construction) and selector cells to al48_agent.run_job."""
    return run_life_custom(job["arm"], job["family"], job["band"],
                           job["seed"])
