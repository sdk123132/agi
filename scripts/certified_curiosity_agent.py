"""Stage3 hybrid (docs/1060): certification as a HARD CONSTRAINT on the strong
CuriosityAgent decision layer, with drift-triggered invalidation.

Design (Stage2 docs/1059 conclusions):
  - keep the FULL v0.15 decision (_act unchanged); certification only VETOES a
    FORAGE that is certified OUT at the current position, redirecting to a
    sound-region navigation. It never replaces the decision layer.
  - certification beliefs are invalidated when the dual-signal drift trigger
    fires (same frozen rule as multitrig1039: A miss-surge OR B discovery-
    confirmation collapse, K=3, window=100, clip=2.0). This implements
    "certification must be revocable" (docs/1059 s6).

scripts-layer, DEFAULT OFF (certify_constraint=False => pure CuriosityAgent,
bit-identical). src/ and curiosity_exploration.py are NOT modified.
"""
from __future__ import annotations

import math

from viability_agi.environment import Action, ActionType

from curiosity_exploration import CuriosityAgent
from invariant_chain_agent import ConvexRegion
import multitrig1039_device as D

TRIG_K = D.TRIG_K
TRIG_WINDOW = D.TRIG_WINDOW
CONTRA_CLIP = D.CONTRA_CLIP


class CertifiedCuriosityAgent(CuriosityAgent):
    def __init__(self, config, certify_constraint: bool = False,
                 drift_invalidate: bool = True, n_poly: int = 32,
                 cert_in_margin: bool = False, cert_in_w6: bool = False,
                 out_energy_guard: bool = False, out_bite_target: bool = False,
                 out_no_rest_fallback: bool = False,
                 out_guard_margin: float = 10.0, **kw):
        super().__init__(config, **kw)
        self.certify_constraint = bool(certify_constraint)
        self.drift_invalidate = bool(drift_invalidate)
        self.n_poly = n_poly
        # docs/1622 D1 REPLACEMENT (OUT side), ALL THREE DEFAULT OFF.
        # docs/1423's dual-arm gate judged IN red / OUT green on the same device,
        # but explicitly warned GREEN != beneficial: it proved only that there is
        # an object to change and that changing it moves behaviour (demote_out
        # changed the action in 12/20 lives). The BENEFIT was never measured.
        #   V-A out_energy_guard     : do not walk if the walk would starve us
        #   V-B out_bite_target      : aim at a point we can actually bite from,
        #                              not merely the nearest region vertex
        #   V-C out_no_rest_fallback : with no candidate, hand control back to the
        #                              decision layer instead of resting
        self.out_energy_guard = bool(out_energy_guard)
        self.out_bite_target = bool(out_bite_target)
        self.out_no_rest_fallback = bool(out_no_rest_fallback)
        self.out_guard_margin = float(out_guard_margin)
        self.n_out_guard_block = 0
        # docs/1369 D1+W6, BOTH DEFAULT OFF (bit-identical to the previous version).
        # D1: shrink the inscribed-gon apothem by delta = r*(1-cos(pi/n)) so the
        #     polygon vertex lands strictly inside r and max_dist(p) <= r no longer
        #     sits on the floating-point boundary (a 1-ULP rounding could flip it).
        # W6: an IN claim must carry real margin separation -- some contributing
        #     centre must be farther than delta from the query point. Co-located
        #     self-certification ("I am standing where I just bit, therefore I can
        #     reach it") carries no spatial information and is downgraded to amb.
        self.cert_in_margin = bool(cert_in_margin)
        self.cert_in_w6 = bool(cert_in_w6)
        # docs/1415/1416 REGRESSION FIX: these six lines belong to __init__.
        # Commit 75eba68 (docs/1369/1370) inserted the cert_delta property in
        # the middle of __init__, swallowing them into the property body AFTER
        # its return -- dead code that never ran. Consequence: _cert_reset()
        # never executed, so every certify_constraint=True agent (including the
        # R5c six-flag baseline) raised AttributeError on the first act().
        # Restored verbatim; cert_delta stays a lazy property (the real fix from
        # that round is preserved). No new mechanism, no default-value change.
        self.r = float(config.interaction_radius)
        self.R = float(config.sensor_radius)
        self._cert_reset()
        self._trig_events = []
        self._trig_contra = []
        self._trig_ledger = []

    @property
    def cert_delta(self):
        """docs/1369 shrink margin, computed lazily.

        Must NOT be eagerly evaluated in __init__: subclasses (CertTTLAgent ->
        HazardFlagAgent) set self.r AFTER calling super().__init__, so an eager
        read raised AttributeError and broke the six-flag contract tests.
        """
        return self.r * (1.0 - math.cos(math.pi / self.n_poly))

    def _cert_reset(self):
        self.c_obs = {}
        self.c_remaining = {}
        self.c_regions = {}
        self.c_regions_in = {}
        self.c_in_centres = {}   # docs/1369 W6: contributing IN centres per eid
        self.c_consumed = set()
        self.c_miss = []
        self.c_last_vis = {}
        self.c_last_invis = {}
        self.c_known = set()
        self.cert_claims = []
        self.n_veto = 0
        self.n_cert_in = 0
        self.n_cert_out = 0
        self.n_out_guard_block = 0

    # ---- region helpers (dual domain) ----------------------------------------
    def _reg(self, eid):
        if eid not in self.c_regions:
            self.c_regions[eid] = ConvexRegion(
                (0.0, 0.0, self.cfg.width, self.cfg.height), self.n_poly)
        return self.c_regions[eid]

    def _reg_in(self, eid):
        if eid not in self.c_regions_in:
            self.c_regions_in[eid] = ConvexRegion(
                (0.0, 0.0, self.cfg.width, self.cfg.height), self.n_poly)
        return self.c_regions_in[eid]

    def _flip(self, eid, p_in, p_out, step):
        ax = 2.0 * (p_out[0] - p_in[0])
        ay = 2.0 * (p_out[1] - p_in[1])
        rhs = (p_out[0] ** 2 + p_out[1] ** 2) - (p_in[0] ** 2 + p_in[1] ** 2)
        anchor = {"kind": "visibility_flip", "step": step,
                  "p_visible": list(p_in), "p_invisible": list(p_out)}
        self._reg(eid).clip(ax, ay, rhs, anchor)
        self._reg_in(eid).clip(ax, ay, rhs, dict(anchor, domain="in"))

    def _clip_disk_in(self, eid, p, r, anchor):
        reg = self._reg_in(eid)
        n = self.n_poly
        ap = r * math.cos(math.pi / n)
        if self.cert_in_margin:
            # docs/1369 D1: strict shrink, off the float boundary.
            ap = ap - self.cert_delta
        if self.cert_in_w6:
            # docs/1369 W6: remember which centres contributed to this IN region,
            # so _claim can demand real separation instead of self-certification.
            self.c_in_centres.setdefault(eid, []).append((p[0], p[1]))
        for k in range(n):
            ang = 2.0 * math.pi * (k + 0.5) / n
            ax, ay = math.cos(ang), math.sin(ang)
            reg.clip(ax, ay, ax * p[0] + ay * p[1] + ap, anchor)
            if reg.empty:
                return

    # ---- observation: certification intake + signal B ------------------------
    def _perceive(self, obs):
        if self.certify_constraint:
            for e in obs.visible_resources:
                m = self.ents.get(e.entity_id)
                if m is not None and math.hypot(e.x - m["x"], e.y - m["y"]) > CONTRA_CLIP:
                    self._trig_contra.append(obs.step)
        super()._perceive(obs)
        if not self.certify_constraint:
            return
        p = tuple(obs.position)
        seen = {}
        for e in obs.visible_resources:
            seen[e.entity_id] = (e.x, e.y)
            self.c_obs.setdefault(e.entity_id, []).append((e.x, e.y, obs.step))
            if e.remaining_energy is not None:
                self.c_remaining[e.entity_id] = e.remaining_energy
            self.c_known.add(e.entity_id)
        for eid, p1 in list(self.c_last_vis.items()):
            if eid in seen or eid in self.c_consumed:
                continue
            self._flip(eid, p1, p, obs.step)
        for eid in seen:
            p2 = self.c_last_invis.get(eid)
            if p2 is not None and eid not in self.c_consumed:
                self._flip(eid, p, p2, obs.step)
        for eid in seen:
            self.c_last_vis[eid] = p
            self.c_last_invis.pop(eid, None)
        for eid in list(self.c_last_vis):
            if eid not in seen:
                del self.c_last_vis[eid]
        for eid in self.c_known:
            if eid not in seen:
                self.c_last_invis[eid] = p

    # ---- certification claim --------------------------------------------------
    def _miss_at(self, p):
        return any(abs(p[0] - m[0]) <= 1e-9 and abs(p[1] - m[1]) <= 1e-9
                   for m in self.c_miss)

    def _claim(self, eid, p):
        if eid in self.c_consumed:
            return "amb"
        if self._miss_at(p):
            return "out"
        ri = self.c_regions_in.get(eid)
        if ri is not None and not ri.empty and ri.max_dist(p) <= self.r:
            if self.cert_in_w6:
                # docs/1369 W6: demand real margin separation. If every centre
                # that contributed to this IN region is co-located with p, the
                # claim is trivially self-certifying and carries no information.
                centres = self.c_in_centres.get(eid) or []
                if not any(math.hypot(c[0] - p[0], c[1] - p[1]) > self.cert_delta
                           for c in centres):
                    return "amb"
            return "in"
        ro = self.c_regions.get(eid)
        if ro is not None and not ro.empty and ro.min_dist(p) > self.r:
            return "out"
        return "amb"

    # ---- decision: strong layer + certification veto --------------------------
    def act(self, obs):
        action = super().act(obs)
        if not self.certify_constraint or action.kind != ActionType.FORAGE:
            return action
        p = tuple(obs.position)
        eid = self._last_forage_id
        if eid is None:
            return action
        c = self._claim(eid, p)
        self.cert_claims.append({"step": obs.step, "eid": eid, "claim": c,
                                 "p": list(p)})
        if c == "in":
            self.n_cert_in += 1
            return action
        if c == "out":
            self.n_cert_out += 1
            self.n_veto += 1
            ro = self.c_regions.get(eid)
            cands = []
            if ro is not None and not ro.empty:
                cands = list(ro.poly)
                cen = ro.centroid()
                if cen is not None:
                    cands.append(cen)
            cands = [q for q in cands
                     if not self._miss_at(q)
                     and math.hypot(q[0] - p[0], q[1] - p[1]) > 1e-6]
            if cands:
                # docs/1622 V-B: prefer a point we can actually BITE from.
                # Uses only the OUT region's own geometry (poly / centroid) and
                # the agent's own bite-centre ledger c_obs -- NEVER the world's
                # true resource coordinates (contract lock K2).
                if self.out_bite_target:
                    centres = [(o[0], o[1]) for o in self.c_obs.get(eid, [])]
                    biteable = [q for q in cands
                                if any(math.hypot(q[0] - cx, q[1] - cy) <= self.r
                                       for cx, cy in centres)]
                    if biteable:
                        cands = biteable
                q = min(cands, key=lambda z: math.hypot(z[0] - p[0], z[1] - p[1]))
                # docs/1622 V-A: refuse a walk that would starve us.
                if self.out_energy_guard:
                    d = math.hypot(q[0] - p[0], q[1] - p[1])
                    stride = getattr(self, "stride_plan", 1.0) or 1.0
                    k = math.ceil(d / stride)
                    passive = max(float(self.cfg.passive_energy_cost), 1e-9)
                    movec = float(self.cfg.move_energy_cost)
                    proj = float(obs.energy) - movec * k - passive * k
                    if proj <= self.out_guard_margin:
                        self.n_out_guard_block += 1
                        return action
                return self._move_toward(p, q[0], q[1])
            # docs/1622 V-C: no candidate -> hand back instead of resting.
            if self.out_no_rest_fallback:
                return action
            return Action.rest()
        return action

    # ---- learning: bite intake + signal A + drift invalidation ----------------
    def learn_step(self, action, info, obs):
        if not self.certify_constraint:
            super().learn_step(action, info, obs)
            return
        miss_before = sum(m["misses"] for m in self.ents.values())
        super().learn_step(action, info, obs)
        miss_after = sum(m["misses"] for m in self.ents.values())
        p = tuple(obs.position)
        if action.kind == ActionType.FORAGE:
            eid = info.get("consumed_resource_id")
            gain = float(info.get("energy_gained", 0.0) or 0.0)
            headroom_ok = obs.energy < self.cfg.max_energy
            if eid is not None:
                anchor = {"kind": "bite_landed", "step": obs.step, "p": list(p)}
                self._reg(eid).clip_disk(p, self.r, dict(anchor, domain="out"))
                self._clip_disk_in(eid, p, self.r, dict(anchor, domain="in"))
                rem = self.c_remaining.get(eid)
                if rem is not None:
                    rem -= gain
                    self.c_remaining[eid] = rem
                    if rem <= 0.0:
                        self.c_consumed.add(eid)
            elif headroom_ok:
                self.c_miss.append((p[0], p[1]))
        ev = None
        if action.kind.value == "forage" and float(info.get("energy_gained", 0.0) or 0.0) <= 0.0:
            ev = "hard_miss"
        elif action.kind.value == "move" and miss_after > miss_before:
            ev = "chase_miss"
        if ev is not None:
            self._trig_events.append(self.t)
        cut = self.t - TRIG_WINDOW
        if self._trig_events and self._trig_events[0] <= cut:
            self._trig_events[:] = [e for e in self._trig_events if e > cut]
        if self._trig_contra and self._trig_contra[0] <= cut:
            self._trig_contra[:] = [e for e in self._trig_contra if e > cut]
        if len(self._trig_events) >= TRIG_K or len(self._trig_contra) >= TRIG_K:
            self._invalidate()

    def _invalidate(self):
        self._trig_ledger.append({"step": self.t,
                                  "a": len(self._trig_events),
                                  "b": len(self._trig_contra)})
        self._trig_events[:] = []
        self._trig_contra[:] = []
        if self.drift_invalidate:
            self._cert_reset()