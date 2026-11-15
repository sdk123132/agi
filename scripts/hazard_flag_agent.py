"""docs/1246: formal six-flag hazard agent (adopt step 2, scripts layer).

HazardFlagAgent(CertTTLAgent) ports the GLM V10 R5c flagset from inbox temp devices
into a formal module. Six DEFAULT-OFF flags; curiosity_exploration.py defaults are
NOT modified (v0.11 anchor 3.013 preserved). Bit-identical to GLM V10Agent when the
same flags are set (cross-implementation anchor, docs/1246).

Flags (GLM verify_v10_r5 §11.1):
  p1_f1        : _inside_hazard clearance 1.5 -> 1.0 (HAZ_TIGHT)
  p1_f2_snap   : _perceive resource memory residual>2.0 -> snap to observed
  p1_f2_reject : _move_toward phantom stand (d<1e-9, target eids invisible) -> nearest live
  v3_r3        : _act rest + nearest hazard<=1.5 -> flee one step away
  v8_haz_snap  : _perceive hazard memory residual>2.0 -> snap to observed
  v3_r5        : _move_toward sidestep-fallback -> rest (final) / clamp (runner-up)

Read-only instrumentation always on (zero behavior change): chain_calls, p1_snaps,
p1_rejects, v3_rest_relocs, v8_hzs_snaps, v8_chaos_rests, v3_r5_fires, v10_mt_logs.
"""
from __future__ import annotations

import inspect
import math
import textwrap

import curiosity_exploration as CE
from cert_ttl_agent import CertTTLAgent

# ---- frozen constants (GLM frozen_decl_v10 / v3 / v8) -------------------------
HAZ_TIGHT = 1.0
CONTRA_CLIP_SNAP = 2.0
V8_HAZ_SNAP_THR = 2.0
V3_RZ = 1.5
V3_R1_E = 30.0
V3_R1_I = 60.0
V3_F3_THR = 60.0
V10_R5_LADDER_N = 10
V10_DETECT_EPS = 1e-6
TTL = 3

# ---- v3 F3 mechanical _act patch (anchor unique, verified count==1) -----------
_SRC = inspect.getsource(CE.CuriosityAgent._act)
_OLD = "if d <= self.inter + self.stride and (threat is None or d < threat[0]):"
_NEW = ("if d <= (self.inter if self._v3_f3_tight(energy) else (self.inter + self.stride)) "
        "and (threat is None or d < threat[0]):")
assert _SRC.count(_OLD) == 1, f"F3 patch anchor not unique: {_SRC.count(_OLD)}"
_NS = dict(vars(CE))
exec(compile(textwrap.dedent(_SRC.replace(_OLD, _NEW)), "<hazard_flag_act_patch>", "exec"), _NS)
_ACT_PATCHED = _NS["_act"]


class HazardFlagAgent(CertTTLAgent):
    """CertTTLAgent + six default-off hazard flags (GLM V10 R5c formal port)."""

    name = "hazard_flag_six"

    def __init__(self, config, p1_f1=False, p1_f2_snap=False, p1_f2_reject=False,
                 p1_f3=False, v3_r1=False, v3_f3=False, v3_f3_mode="hi", v3_r3=False,
                 v8_haz_snap=False, v8_chaos_rest=False, v3_r5=False, v3_r5_mode="clamp",
                 certify_constraint=True, **kw):
        if v3_f3_mode not in ("hi", "lo"):
            raise ValueError(f"bad v3_f3_mode {v3_f3_mode}")
        if v3_r5_mode not in ("clamp", "rest"):
            raise ValueError(f"bad v3_r5_mode {v3_r5_mode}")
        self.p1_f1 = bool(p1_f1)
        self.p1_f2_snap = bool(p1_f2_snap)
        self.p1_f2_reject = bool(p1_f2_reject)
        self.p1_f3 = bool(p1_f3)
        self.v3_r1 = bool(v3_r1)
        self.v3_f3 = bool(v3_f3)
        self.v3_f3_mode = str(v3_f3_mode)
        self.v3_r3 = bool(v3_r3)
        self.v8_haz_snap = bool(v8_haz_snap)
        self.v8_chaos_rest = bool(v8_chaos_rest)
        self.v3_r5 = bool(v3_r5)
        self.v3_r5_mode = str(v3_r5_mode)
        self.p1_snaps = []
        self.p1_rejects = []
        self._p1_obs = None
        self.chain_calls = []
        self.v3_rest_relocs = []
        self._v3_obs = None
        self.v8_hzs_snaps = []
        self.v8_chaos_rests = []
        self.v3_r5_fires = []
        self.v10_mt_logs = []
        self.v10_mt_moves = 0
        super().__init__(config, certify_constraint=certify_constraint, drift_invalidate=True,
                         cert_ttl=TTL, invalidate_scope="eid", **kw)
        orig = self._harvest_chain

        def wrapped(pos, energy, _orig=orig):
            r = _orig(pos, energy)
            self.chain_calls.append({
                "t": self.t, "energy": round(float(energy), 6),
                "total": round(float(r[0]), 6),
                "first": None if r[1] is None else [round(r[1][0], 6), round(r[1][1], 6), r[1][2]],
                "steps": int(r[2]), "end": round(float(r[3]), 6),
            })
            return r

        self._harvest_chain = wrapped

    def reset(self):
        super().reset()
        self.p1_snaps = []
        self.p1_rejects = []
        self._p1_obs = None
        self.chain_calls = []
        self.v3_rest_relocs = []
        self._v3_obs = None
        self.v8_hzs_snaps = []
        self.v8_chaos_rests = []
        self.v3_r5_fires = []
        self.v10_mt_logs = []
        self.v10_mt_moves = 0

    def act(self, obs):
        self._p1_obs = obs
        return super().act(obs)

    # -- v3 F3 predicate (covers p1_f3 original semantics) ----------------------
    def _v3_f3_tight(self, energy):
        if self.v3_f3:
            if self.v3_f3_mode == "hi":
                return energy >= V3_F3_THR
            return energy < V3_F3_THR
        return bool(self.p1_f3)

    # -- p1_f1 / v3_r1: clearance disc -----------------------------------------
    def _inside_hazard(self, x, y):
        if self.v3_r1:
            obs = self._v3_obs
            thr = HAZ_TIGHT
            if obs is None or obs.energy < V3_R1_E or obs.integrity < V3_R1_I:
                thr = CE.HAZ_CLEAR
            return any(math.hypot(x - m["x"], y - m["y"]) <= thr
                       for m in self.hazs.values())
        if self.p1_f1:
            return any(math.hypot(x - m["x"], y - m["y"]) <= HAZ_TIGHT
                       for m in self.hazs.values())
        return super()._inside_hazard(x, y)

    # -- p1_f2_snap + v8_haz_snap: memory residual snap ------------------------
    def _perceive(self, obs):
        pre = None
        pre_h = None
        if self.p1_f2_snap:
            pre = {}
            for e in obs.visible_resources:
                m = self.ents.get(e.entity_id)
                if m is not None:
                    pre[e.entity_id] = math.hypot(e.x - m["x"], e.y - m["y"])
        if self.v8_haz_snap:
            pre_h = {}
            for h in obs.visible_hazards:
                m = self.hazs.get(h.entity_id)
                if m is not None:
                    pre_h[h.entity_id] = math.hypot(h.x - m["x"], h.y - m["y"])
        super()._perceive(obs)
        if pre:
            for e in obs.visible_resources:
                r = pre.get(e.entity_id)
                if r is not None and r > CONTRA_CLIP_SNAP:
                    m = self.ents[e.entity_id]
                    self.p1_snaps.append({
                        "t": obs.step, "eid": e.entity_id, "residual": round(r, 4),
                        "frm": [round(m["x"], 4), round(m["y"], 4)],
                        "to": [round(float(e.x), 4), round(float(e.y), 4)]})
                    m["x"] = float(e.x)
                    m["y"] = float(e.y)
        if pre_h:
            for h in obs.visible_hazards:
                r = pre_h.get(h.entity_id)
                if r is not None and r > V8_HAZ_SNAP_THR:
                    m = self.hazs[h.entity_id]
                    self.v8_hzs_snaps.append({
                        "t": obs.step, "eid": h.entity_id, "residual": round(r, 4),
                        "frm": [round(m["x"], 4), round(m["y"], 4)],
                        "to": [round(float(h.x), 4), round(float(h.y), 4)]})
                    m["x"] = float(h.x)
                    m["y"] = float(h.y)

    # -- p1_f2_reject + v3_r5: _move_toward ------------------------------------
    def _move_toward(self, pos, tx, ty):
        if self.p1_f2_reject:
            d = math.hypot(tx - pos[0], ty - pos[1])
            if d < 1e-9:
                mids = [eid for eid, m in self.ents.items()
                        if m["x"] == tx and m["y"] == ty]
                if mids:
                    vis = list(self._p1_obs.visible_resources) if self._p1_obs is not None else []
                    vis_eids = {e.entity_id for e in vis}
                    if not any(eid in vis_eids for eid in mids):
                        vis_live = [e for e in vis if float(e.remaining_energy) > 0.0]
                        tgt = None
                        if vis_live:
                            p0 = tuple(self._p1_obs.position)
                            tgt = min(vis_live,
                                      key=lambda e: math.hypot(e.x - p0[0], e.y - p0[1]))
                            a = super()._move_toward(pos, tgt.x, tgt.y)
                        else:
                            a = super()._move_toward(pos, tx, ty)
                        self.p1_rejects.append({
                            "t": self._p1_obs.step if self._p1_obs is not None else None,
                            "phantom": list(mids),
                            "fallback": None if tgt is None else tgt.entity_id,
                            "act": a.kind.value})
                        return a
        a = super()._move_toward(pos, tx, ty)
        # v3_r5 sidestep guard (GLM V10Agent logic)
        if a.kind.value != "move":
            return a
        dx, dy = tx - pos[0], ty - pos[1]
        d = math.hypot(dx, dy)
        if d < 1e-9:
            return a
        ux, uy = dx / d, dy / d
        step = min(self.stride, d)
        if self.cal_stride and self.stride_measured is None and self._stride_probe_ok:
            step = min(d, self.stride + 0.5)
        nx, ny = pos[0] + ux * step, pos[1] + uy * step
        orig_inside = self._inside_hazard(nx, ny)
        adopted_x, adopted_y = pos[0] + a.dx, pos[1] + a.dy
        is_fallback = (orig_inside
                       and abs(adopted_x - nx) <= V10_DETECT_EPS
                       and abs(adopted_y - ny) <= V10_DETECT_EPS)
        self.v10_mt_moves += 1
        if not is_fallback:
            return a
        mem_d_min = min((math.hypot(nx - m["x"], ny - m["y"])
                         for m in self.hazs.values()), default=None)
        log = {"t": self.t, "pos": [round(pos[0], 4), round(pos[1], 4)],
               "landing": [round(nx, 4), round(ny, 4)],
               "mem_d_min": None if mem_d_min is None else round(mem_d_min, 4)}
        self.v10_mt_logs.append(log)
        if not self.v3_r5:
            return a
        if self.v3_r5_mode == "rest":
            self.v3_r5_fires.append({"t": self.t, "result": "rest",
                                     "landing_mem_d": log["mem_d_min"]})
            self._last_forage_id = None
            self.intended = 0.0
            return CE.Action.rest()
        s = None
        for kk in range(V10_R5_LADDER_N - 1, 0, -1):
            cand = step * kk / V10_R5_LADDER_N
            if not self._inside_hazard(pos[0] + ux * cand, pos[1] + uy * cand):
                s = cand
                break
        if s is None:
            self.v3_r5_fires.append({"t": self.t, "result": "rest",
                                     "landing_mem_d": log["mem_d_min"]})
            self._last_forage_id = None
            self.intended = 0.0
            return CE.Action.rest()
        cx, cy = pos[0] + ux * s, pos[1] + uy * s
        self.heading = (ux, uy)
        self.intended = s
        self.v3_r5_fires.append({"t": self.t, "result": "clamp",
                                 "s_frac": round(s / step, 4),
                                 "landing_mem_d": log["mem_d_min"],
                                 "clamp_to": [round(cx, 4), round(cy, 4)]})
        return CE.Action.move(cx - pos[0], cy - pos[1])

    # -- v3_r3 rest guard + v8_chaos_rest: _act wrapper ------------------------
    def _act(self, obs):
        self._v3_obs = obs
        a = _ACT_PATCHED(self, obs)
        if self.v3_r3 and a.kind.value == "rest":
            a = self._v3_rest_guard(obs, a)
        if self.v8_chaos_rest and obs.step == 0 and a.kind.value != "rest":
            self.v8_chaos_rests.append({"t": obs.step, "orig": a.kind.value})
            self._last_forage_id = None
            self.intended = 0.0
            return CE.Action.rest()
        return a

    def _v3_rest_guard(self, obs, a):
        px, py = obs.position
        best = None
        for m in self.hazs.values():
            d = math.hypot(m["x"] - px, m["y"] - py)
            if best is None or d < best[0]:
                best = (d, float(m["x"]), float(m["y"]))
        for h in obs.visible_hazards:
            d = math.hypot(h.x - px, h.y - py)
            if best is None or d < best[0]:
                best = (d, float(h.x), float(h.y))
        if best is None or best[0] > V3_RZ:
            return a
        hx, hy = best[1], best[2]
        dx, dy = px - hx, py - hy
        d = math.hypot(dx, dy) or 1.0
        ux, uy = dx / d, dy / d
        step = self.stride
        nx, ny = px + ux * step, py + uy * step
        if self._inside_hazard(nx, ny):
            for sgn in (1.0, -1.0):
                rx, ry = -uy * sgn, ux * sgn
                bx, by = px + rx * step, py + ry * step
                if not self._inside_hazard(bx, by):
                    ux, uy, nx, ny = rx, ry, bx, by
                    break
        self.heading = (ux, uy)
        self.intended = step
        self._last_forage_id = None
        self.v3_rest_relocs.append({"t": obs.step, "d_haz": round(best[0], 4),
                                    "to": [round(nx, 4), round(ny, 4)]})
        return CE.Action.move(nx - px, ny - py)