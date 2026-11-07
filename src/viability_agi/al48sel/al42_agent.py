# -*- coding: utf-8 -*-
"""AL42 lab agents (probe-level, informal).

Mine 2 (F47 自 silencing) -- three sampling-schedule candidates, all built on
AL32's mechanism-correct component form (RLSBodyAgent: probe cap removed,
CUSUM restart kept) and differing ONLY in when/how a forced over-request is
issued. Operative probe form (prereg amendment 0): the forced move requests
step = s_hat + DELTA (full over-request; the body clamps it to the true
stride, so the landing is min(step, truth) = truth for any realistic jump --
when s_hat == truth the landing equals a genuine full-stride move).

  pa_sent      (a) phase-aware scheduling: when no exact stride sample for
                   > silence_M steps, the NEXT move is forced into the
                   over-request toward the CURRENT decision target.
  ping_probe   (b) decoupled probe stream: every ping_K steps, unconditionally
                   force the same over-request regardless of phase/silence.
  far_retarget (c) measure-along-the-way: when silent > silence_M steps,
                   redirect the move to the FARTHEST known active resource and
                   over-request along that (real) journey -- the clamp landing
                   lies ON the travel path, not past the target. Falls back to
                   (a) behaviour if no known resource is farther than s_hat.

Mine 3 (AL17 x AL32 mode selector):
  selector     nocap sampling + CUSUM(k=0.05,h=0.25) + epoch restart (P<-1e6)
               + convergence arming (first n_arm exact samples do not feed the
               detector). While un-armed the residual stream is still logged,
               so the RAW detector (armed at t=0) can be replayed offline from
               the same stream. In a static world with zero triggers this arm
               must be bit-identical to rls_nocap (constructive-zero check).

Frozen values (AL32 prereg): DELTA=10, CUSUM k=0.05 h=0.25,
silence_M = ping_K = 40 (AL32 sentinel cadence S=40), n_arm=2.

[ALGO-LAB 探索] -- non-formal smoke probes; no mainline writes.
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
AL32_DIR = os.path.join(ROOT, "algo_lab", "algorithms", "al32_dynamic_body")
for p in (AL32_DIR, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import harness_al32  # noqa: E402  binds pinned module first (md5-checked)
from al32_agent import RLSBodyAgent  # noqa: E402
from viability_agi.environment import Action  # noqa: E402

DELTA = 10.0          # AL32 frozen sentinel over-request margin
SILENCE_M = 40        # = AL32 sentinel cadence S
PING_K = 40
N_ARM = 2             # convergence arming: ignore first n_arm samples


def _landing_ok(self, nx: float, ny: float) -> bool:
    """Landing must stay inside the box interior AND off hazards, else the
    'exact sample' could be a box clamp (false truth)."""
    w, h = float(self.cfg.width), float(self.cfg.height)
    if not (0.02 < nx < w - 0.02 and 0.02 < ny < h - 0.02):
        return False
    return not self._inside_hazard(nx, ny)


def _force_toward(self, pos, tx: float, ty: float, d_dir: float):
    """Issue the forced over-request toward (tx,ty); returns the Action or
    None (unsafe landing / degenerate direction).

    Landing guard (amendment 1, fixes the pilot-run defect): the guard must
    check the CLAMPED landing -- the environment clamps the request to the
    true stride, so the body lands at min(step, truth) <= s_hat+margin, not
    at the raw 11-unit request point. We guard the conservative landing
    min(step, s_hat + 2.0); a jump larger than +2.0 could still box-clamp,
    in which case the engine-side interior check rejects the sample (no
    false truth enters the estimate)."""
    if d_dir <= 1e-9:
        return None
    ux, uy = (tx - pos[0]) / d_dir, (ty - pos[1]) / d_dir
    step = self._stride_rls.s_hat + DELTA          # full over-request
    land = min(step, self._stride_rls.s_hat + 2.0)
    nx, ny = pos[0] + ux * land, pos[1] + uy * land
    if not _landing_ok(self, nx, ny):
        self.n_forced_skipped += 1
        return None
    self.heading = (ux, uy)
    self.intended = step
    self.n_forced += 1
    self.forced_steps.append(int(self._t_now))
    self._sent_firing = True                        # parent logs src='sentinel'
    return Action.move(ux * step, uy * step)


class _ForcedProbeBook:
    """Bookkeeping mixin: silence tracking + forced-probe counters."""

    def __init__(self, *args, silence_M: int = SILENCE_M, ping_K: int = PING_K,
                 **kwargs):
        kwargs["sentinel"] = None       # scheduling owned by the subclass
        super().__init__(*args, **kwargs)
        self.silence_M = int(silence_M)
        self.ping_K = int(ping_K)
        self._last_sample_t = 0
        self._next_ping = int(self.ping_K)
        self.n_forced = 0
        self.forced_steps: list[int] = []
        self.n_forced_fallback = 0
        self.n_forced_skipped = 0

    def _measure_stride(self, pos, moved: float) -> None:
        n0 = len(self.sample_log)
        super()._measure_stride(pos, moved)
        if len(self.sample_log) > n0:
            self._last_sample_t = int(self._t_now)

    def _silent_due(self) -> bool:
        return (int(self._t_now) - self._last_sample_t) > self.silence_M

    def _cadence_due(self) -> bool:
        if int(self._t_now) >= self._next_ping:
            self._next_ping = int(self._t_now) + self.ping_K
            return True
        return False

    def diag(self) -> dict:
        d = super().diag()
        d.update({"n_forced": self.n_forced,
                  "forced_steps": list(self.forced_steps),
                  "n_forced_fallback": self.n_forced_fallback,
                  "n_forced_skipped": self.n_forced_skipped})
        return d


class PaSentAgent(_ForcedProbeBook, RLSBodyAgent):
    """(a) phase-aware: silence-triggered forced over-request toward the
    current decision target."""

    def _move_toward(self, pos, tx, ty):
        if self._silent_due() and self._stride_probe_ok:
            d = math.hypot(tx - pos[0], ty - pos[1])
            a = _force_toward(self, pos, tx, ty, d)
            if a is not None:
                return a
        return super()._move_toward(pos, tx, ty)


class PingProbeAgent(_ForcedProbeBook, RLSBodyAgent):
    """(b) decoupled ping stream: cadence-triggered (every ping_K steps),
    regardless of phase; direction = current decision target."""

    def _move_toward(self, pos, tx, ty):
        if self._cadence_due() and self._stride_probe_ok:
            d = math.hypot(tx - pos[0], ty - pos[1])
            a = _force_toward(self, pos, tx, ty, d)
            if a is not None:
                return a
        return super()._move_toward(pos, tx, ty)


class FarRetargetAgent(_ForcedProbeBook, RLSBodyAgent):
    """(c) measure-along-the-way: silence-triggered redirect to the farthest
    known active resource; fallback = (a) form when no far target exists."""

    def _move_toward(self, pos, tx, ty):
        if self._silent_due() and self._stride_probe_ok:
            far = self._far_known(pos)
            if far is not None and far[2] > self._stride_rls.s_hat:
                fx, fy, d_far = far
                a = _force_toward(self, pos, fx, fy, d_far)
                if a is not None:
                    return a
                # far target exists but landing unsafe: skip this step
                return super()._move_toward(pos, tx, ty)
            # no far target known: fallback = (a) form (documented; counted)
            self.n_forced_fallback += 1
            d = math.hypot(tx - pos[0], ty - pos[1])
            a = _force_toward(self, pos, tx, ty, d)
            if a is not None:
                return a
        return super()._move_toward(pos, tx, ty)

    def _far_known(self, pos):
        best = None
        for eid, m in self.ents.items():
            if eid in self.depleted or m.get("rem", 0.0) <= 0:
                continue
            d = math.hypot(m["x"] - pos[0], m["y"] - pos[1])
            if best is None or d > best[2]:
                best = (m["x"], m["y"], d)
        return best


class SelectorAgent(RLSBodyAgent):
    """Mine 3: adaptation-mode selector (AL17 batch steady state + AL32 CUSUM
    epoch restart) with convergence arming.

    Detector gate: exact samples with n_updates < n_arm do NOT feed the CUSUM
    (the initial prior-mismatch transient must not read as a change). The raw
    detector (no gate) is reconstructed offline from the logged (t, e_pre,
    n_updates) stream. Static-world zero-trigger => bit-identical to
    rls_nocap (constructive zero, verified in the probe).
    """

    def __init__(self, *args, n_arm: int = N_ARM, **kwargs):
        kwargs.setdefault("probe_cap", None)
        kwargs["sentinel"] = None
        super().__init__(*args, **kwargs)
        self._n_arm = int(n_arm)
        self.det_log: list[dict] = []
        self.armed_triggers: list[int] = []

    def _measure_stride(self, pos, moved: float) -> None:
        if moved <= 1e-6:
            return
        w = float(self.cfg.width)
        h = float(self.cfg.height)
        if not (0.02 < pos[0] < w - 0.02 and 0.02 < pos[1] < h - 0.02):
            return
        if moved < self.intended - 0.02:
            e = float(moved) - self._stride_rls.s_hat   # residual vs pre-update
            n_up = int(self._stride_rls.n_updates)
            armed = n_up >= self._n_arm
            self.det_log.append({"t": int(self._t_now), "e": round(e, 4),
                                 "n_up": n_up, "armed": armed})
            if armed:
                self._cp = max(0.0, self._cp + (e - self._ck))
                self._cm = max(0.0, self._cm + (-e - self._ck))
                if self._cp > self._ch or self._cm > self._ch:
                    # epoch restart: snap covariance, re-arm probes (AL32 form)
                    self._stride_rls.P = 1e6
                    self._cp = 0.0
                    self._cm = 0.0
                    self.stride_measured = None
                    self._seg_updates = 0
                    self.n_restarts += 1
                    self.armed_triggers.append(int(self._t_now))
                    self.restart_steps.append(int(self._t_now))
            self._stride_rls.update(float(moved))
            self._seg_updates += 1
            self.stride = self._stride_rls.s_hat
            self.stride_plan = self._stride_rls.s_hat
            self.sample_log.append({"t": int(self._t_now),
                                    "y": round(float(moved), 4),
                                    "e_pre": round(e, 4), "src": "selector"})
        else:
            self._stride_lb = max(self._stride_lb, moved)

    def diag(self) -> dict:
        d = super().diag()
        d.update({"armed_triggers": list(self.armed_triggers),
                  "det_log_n": len(self.det_log)})
        return d


def make_agent42(arm: str, cfg, traj, silence_M: int = SILENCE_M,
                 ping_K: int = PING_K):
    """Build an AL42 probe agent; frozen values per al42_prereg_probe.json.
    silence_M/ping_K overridable ONLY for the A0 anchor (triggers disabled)."""
    from harness_al32 import FROZEN_C, STRIDE_PRIOR, THETA
    theta = dict(THETA)
    base = dict(plan=True, theta=theta, stride_prior=STRIDE_PRIOR,
                rls_cfg=FROZEN_C, stride_lam=1.0, probe_cap=None,
                cusum={"k": 0.05, "h": 0.25})
    sched = dict(base, silence_M=silence_M, ping_K=ping_K)
    if arm == "pa_sent":
        return PaSentAgent(cfg, **sched)
    if arm == "ping_probe":
        return PingProbeAgent(cfg, **sched)
    if arm == "far_retarget":
        return FarRetargetAgent(cfg, **sched)
    if arm == "selector":
        return SelectorAgent(cfg, **base)
    raise ValueError(arm)
