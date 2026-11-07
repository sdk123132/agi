# -*- coding: utf-8 -*-
"""AL32 lab agents: dynamic-body worlds on the stride channel.

Pinned base: byte-exact copy of scripts/curiosity_exploration.py
(md5 08f2e1727093ba2790bfcf1cc0322dbd, verified at bind time), bound into
sys.modules as 'scripts.curiosity_exploration' BEFORE anything imports it
(AL21/AL26/AL31 convention).

Arms (prereg: algo_lab/results/al32_prereg.json):
  dflt         -- pinned CuriosityAgent verbatim + per-step belief trace.
  static_cal   -- mainline current self-test (docs/130/133 semantics verbatim):
                  self_calibrate + reach fit + cal_stride; the +0.5 clamp probe
                  fires once per life and the measurement writes BOTH
                  self.stride and stride_plan ("planning follows measurement",
                  engine :880-884). No custom code, trace only.
  rls          -- AL17 frozen filters (reach: lam=1.0/s_n=0.15/P0=0.25;
                  stride: ExactRLS P0_s=1e6, probe cap 4, landing guard) with
                  the AL32 application semantics: every stride update writes
                  BOTH self.stride and stride_plan. (AL17's own agent never
                  wrote stride_plan -- empirically inert -- see prereg note.)
  rls_restart  -- rls + frozen change-point restart component:
                  sentinel sampling every 40 steps (request min(d, s_hat+10),
                  behaviour-neutral when s_hat == truth by construction) +
                  two-sided CUSUM (k=0.05, h=0.25) on exact-channel residuals
                  + on trigger: P_s<-1e6, CUSUM<-0, probe flow re-armed.
  rls_nocap    -- rls with the probe cap removed (exploratory, mechanism).
  rls_forget   -- rls_nocap with stride-channel lam=0.95 (exploratory).
  oracle_dyn   -- privileged: per-step self.stride = stride_plan = s_true(t)
                  (trajectory injected by the harness); no probing.

True trajectories NEVER enter any estimate/decision except oracle_dyn
(privileged reference). [ALGO-LAB 探索]
"""
from __future__ import annotations

import hashlib
import importlib.util
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
RLS_DIR = os.path.join(ROOT, "algo_lab", "algorithms", "rls_theta")
CAL_DIR = os.path.join(ROOT, "algo_lab", "algorithms", "cal_order")

PIN_PATH = os.path.join(HERE, "cur_pinned.py")
PIN_MD5 = "08f2e1727093ba2790bfcf1cc0322dbd"


def bind_module() -> dict:
    raw = open(PIN_PATH, "rb").read()
    got = hashlib.md5(raw).hexdigest()
    if got != PIN_MD5:
        raise SystemExit(f"pinned copy drifted: md5 {got}")
    spec = importlib.util.spec_from_file_location(
        "scripts.curiosity_exploration", PIN_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["scripts.curiosity_exploration"] = mod
    for p in (ROOT, os.path.join(ROOT, "src"), RLS_DIR, CAL_DIR):
        if p not in sys.path:
            sys.path.insert(0, p)
    spec.loader.exec_module(mod)
    return {"bound": "worktree-pin", "md5": got, "module_file": PIN_PATH}


BIND = bind_module()
PIN = sys.modules["scripts.curiosity_exploration"]
CuriosityAgent = PIN.CuriosityAgent

from rls import ReachRLS, ExactRLS  # noqa: E402  (AL17 frozen filters, read-only)
from lab_agent import LabAgent      # noqa: E402  (cal_order; attempt log base)
from viability_agi.environment import Action, Observation  # noqa: E402,F401


class _TraceMixin:
    """Per-step belief trace of the values the decision at THIS step uses.

    act() appends BEFORE the decision runs -- so traj_plan[t] is exactly the
    stride_plan the planner prices with at loop index t (metric field), and
    traj_move[t] the movement-request belief. Appends only, no behaviour
    change (bit-identity checked by anchor A2).
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.traj_plan: list[float] = []
        self.traj_move: list[float] = []

    def act(self, obs):
        self.traj_plan.append(round(float(self.stride_plan), 4))
        self.traj_move.append(round(float(self.stride), 4))
        return super().act(obs)


class DfltAgent(_TraceMixin, CuriosityAgent):
    """Arm dflt: no calibration of any body constant."""


class StaticCalAgent(_TraceMixin, CuriosityAgent):
    """Arm static_cal: mainline current self-test, constructed with the
    docs/130/133 composite flags by the harness. Zero custom behaviour."""

    def diag(self) -> dict:
        return {"s_hat": float(self.stride),
                "s_plan": float(self.stride_plan),
                "stride_measured": (None if self.stride_measured is None
                                    else float(self.stride_measured))}


class RLSBodyAgent(_TraceMixin, LabAgent):
    """Arms rls / rls_restart / rls_nocap / rls_forget.

    Transplant of AL17's RLSReachAgent (reach RLS + stride ExactRLS + probe
    cap + probe-landing guard), plus:
      * AL32 application semantics: s_hat writes self.stride AND stride_plan;
      * per-segment probe cap (the cap re-arms after a restart);
      * optional sentinel + CUSUM restart (frozen in the prereg).
    """

    def __init__(self, *args, rls_cfg: dict | None = None,
                 stride_lam: float = 1.0, probe_cap: int | None = 4,
                 sentinel: dict | None = None, cusum: dict | None = None,
                 **kwargs):
        kwargs.setdefault("self_calibrate", True)
        kwargs.setdefault("reach_mode", "fit")
        kwargs.setdefault("cal_stride", True)
        kwargs.setdefault("stride_prior", 1.0)
        super().__init__(*args, **kwargs)
        cfgd = dict(rls_cfg or {})
        self._rls = ReachRLS(
            prior=float(self.forage_est),
            P0=float(cfgd.get("P0", 0.25)),
            lam=float(cfgd.get("lam", 1.0)),
            s_n=float(cfgd.get("s_n", 0.15)),
            bounds=(0.2, 2.5),
            max_step=cfgd.get("max_step"),
        )
        self._stride_rls = ExactRLS(
            prior=float(self._stride_prior if self._stride_prior is not None
                        else 1.0),
            P0=1e6,          # AL17 amendment 4: noiseless channel, K1~1 snap
            lam=float(stride_lam),
            bounds=(0.2, 2.5),
        )
        self._margin = float(cfgd.get("decision_margin", 0.0))
        self.probe_cap = None if probe_cap is None else int(probe_cap)
        self._seg_updates = 0
        # sentinel (restart component sampler)
        self.sentinel = dict(sentinel) if sentinel else None
        self._sent_S = float(sentinel["S"]) if sentinel else 40.0
        self._sent_delta = float(sentinel["delta"]) if sentinel else 10.0
        self._next_sentinel = self._sent_S
        self._sentinel_due = False
        self._sent_firing = False
        self.n_sentinel = 0
        self.sentinel_steps: list[int] = []
        # CUSUM (restart component detector)
        self.cusum = dict(cusum) if cusum else None
        self._ck = float(cusum["k"]) if cusum else 0.05
        self._ch = float(cusum["h"]) if cusum else 0.25
        self._cp = 0.0
        self._cm = 0.0
        self.n_restarts = 0
        self.restart_steps: list[int] = []
        # sample log (learnability check + mechanism)
        self.sample_log: list[dict] = []
        self._t_now = 0
        self._n_log_seen = 0
        self.traj_P: list[float] = []

    # -- decision reach: same override channel as AL17 ----------------------
    def reach_value(self) -> float:
        if self._rls.n_updates >= 1:
            return self._rls.r_hat - self._margin
        return self.forage_est

    # -- movement: AL17 probe-landing guard + sentinel ----------------------
    def _move_toward(self, pos, tx, ty):
        if (self.cal_stride and self.stride_measured is None
                and self._stride_probe_ok):
            # AL17 amendment-3 guard: if the +0.5 probe landing is hazardous,
            # take the normal step instead (publish-and-restore trick).
            dx, dy = tx - pos[0], ty - pos[1]
            d = math.hypot(dx, dy)
            if d > 1e-9:
                ux, uy = dx / d, dy / d
                step = min(d, self.stride + 0.5)
                if step > self.stride:
                    nx, ny = pos[0] + ux * step, pos[1] + uy * step
                    if self._inside_hazard(nx, ny):
                        saved = self.stride_measured
                        self.stride_measured = float(self.stride)
                        try:
                            return super()._move_toward(pos, tx, ty)
                        finally:
                            self.stride_measured = saved
        if (self.sentinel is not None and self._sentinel_due
                and self._stride_probe_ok):
            dx, dy = tx - pos[0], ty - pos[1]
            d = math.hypot(dx, dy)
            if d > 1e-9:
                ux, uy = dx / d, dy / d
                step = min(d, self._stride_rls.s_hat + self._sent_delta)
                if step > self.stride:
                    # a genuine over-request: the body clamps it to truth.
                    # When s_hat == truth the clamp lands exactly where a
                    # normal move lands -> behaviour-neutral by design.
                    nx, ny = pos[0] + ux * step, pos[1] + uy * step
                    if not self._inside_hazard(nx, ny):
                        self.heading = (ux, uy)
                        self.intended = step
                        self.n_sentinel += 1
                        self.sentinel_steps.append(int(self._t_now))
                        self._next_sentinel = self._t_now + self._sent_S
                        self._sentinel_due = False
                        self._sent_firing = True
                        return Action.move(nx - pos[0], ny - pos[1])
                # else (d <= s_hat): no over-request possible this move; the
                # deadline stays due (a normal move with d > truth would clamp
                # anyway and feed the CUSUM). Do not consume the slot.
        return super()._move_toward(pos, tx, ty)

    # -- exact stride channel: CUSUM + reset, then filter, then apply -------
    def _measure_stride(self, pos, moved: float) -> None:
        if moved <= 1e-6:
            return
        w = float(self.cfg.width)
        h = float(self.cfg.height)
        if not (0.02 < pos[0] < w - 0.02 and 0.02 < pos[1] < h - 0.02):
            return
        if moved < self.intended - 0.02:
            e = float(moved) - self._stride_rls.s_hat   # residual vs pre-update
            src = "sentinel" if self._sent_firing else "probe_or_move"
            self._sent_firing = False
            if self.cusum is not None:
                self._cp = max(0.0, self._cp + (e - self._ck))
                self._cm = max(0.0, self._cm + (-e - self._ck))
                if self._cp > self._ch or self._cm > self._ch:
                    # frozen restart: snap the covariance, re-arm the probes
                    self._stride_rls.P = 1e6
                    self._cp = 0.0
                    self._cm = 0.0
                    self.stride_measured = None
                    self._seg_updates = 0
                    self.n_restarts += 1
                    self.restart_steps.append(int(self._t_now))
            self._stride_rls.update(float(moved))
            self._seg_updates += 1
            self.stride = self._stride_rls.s_hat
            # AL32 application semantics: planning follows the estimate
            self.stride_plan = self._stride_rls.s_hat
            self.sample_log.append({"t": int(self._t_now),
                                    "y": round(float(moved), 4),
                                    "e_pre": round(e, 4), "src": src})
            if (self.probe_cap is not None
                    and self._seg_updates >= self.probe_cap):
                self.stride_measured = self._stride_rls.s_hat
        else:
            self._stride_lb = max(self._stride_lb, moved)

    # -- reach channel: AL17 verbatim ---------------------------------------
    def _feed_attempt(self, a: dict) -> None:
        d = float(a["d_noisy"])
        if a["paid"]:
            attributed = (not a["was_probe"]) or (
                a["paid_id"] == a["intended_id"])
            if not attributed:
                return
            self._rls.update(d, 1.0)
        else:
            self._rls.update(d, 0.0)

    def learn_step(self, action, info, obs):
        super().learn_step(action, info, obs)
        self._t_now = int(obs.step)
        if self.sentinel is not None and self._t_now >= self._next_sentinel:
            self._sentinel_due = True
        while self._n_log_seen < len(self.attempt_log):
            self._feed_attempt(self.attempt_log[self._n_log_seen])
            self._n_log_seen += 1
        self.traj_P.append(round(float(self._stride_rls.P), 6))

    def diag(self) -> dict:
        return {"s_hat": float(self._stride_rls.s_hat),
                "s_plan": float(self.stride_plan),
                "P_s_end": float(self._stride_rls.P),
                "n_stride_updates": self._stride_rls.n_updates,
                "seg_updates_end": self._seg_updates,
                "stride_clamped": self._stride_rls.n_clamped,
                "n_restarts": self.n_restarts,
                "restart_steps": list(self.restart_steps),
                "n_sentinel": self.n_sentinel,
                "sentinel_steps": list(self.sentinel_steps),
                "n_samples": len(self.sample_log),
                "r_hat": float(self._rls.r_hat),
                "n_reach_updates": self._rls.n_updates}


class OracleDynAgent(_TraceMixin, CuriosityAgent):
    """Privileged reference: beliefs follow the true stride trajectory each
    step. cal_stride stays False (no probing machinery at all)."""

    def __init__(self, *args, traj, **kwargs):
        super().__init__(*args, **kwargs)
        self._traj = list(traj)

    def act(self, obs):
        t = min(int(obs.step), len(self._traj) - 1)
        s = float(self._traj[t])
        self.stride = s
        self.stride_plan = s
        return super().act(obs)

    def diag(self) -> dict:
        return {"s_hat": float(self.stride), "s_plan": float(self.stride_plan)}
