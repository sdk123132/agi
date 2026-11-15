"""Stage3b (docs/1062): certification TTL + instant contradiction invalidation.

Extends CertifiedCuriosityAgent (docs/1060) with three DEFAULT-OFF knobs:
  cert_ttl         : int|None  -- anchors older than this many agent steps expire
                     (lazy region rebuild from live anchors). None = never expire
                     (= docs/1061 behaviour).
  invalidate_scope : "none"|"eid"|"global" -- on a contradiction event
                     (re-observation of a KNOWN eid with residual > CONTRA_CLIP,
                     detected in _perceive BEFORE the engine updates memory):
                       "eid"    -> drop that eid's anchors only
                       "global" -> drop ALL certification state (_cert_reset)
                       "none"   -> no instant invalidation (K=3 dual trigger only)
  certify_constraint inherited (False => pure CuriosityAgent, bit-identical).

The dual-signal K=3 global invalidation of docs/1060 is UNCHANGED and always on
when certify_constraint=True (same as 1061).  Contradiction events still feed
signal B exactly as in 1061; the instant invalidation is an ADDITIONAL action.

Claim semantics, geometry (inscribed IN / circumscribed OUT 32-gons), decision
layer (full v0.15 + certified-OUT veto) are UNCHANGED from 1061.  TTL only drops
anchors; it never changes geometry, so for a fixed evidence stream soundness can
only improve.

scripts-layer only.  src/, curiosity_exploration.py, certified_curiosity_agent.py
and stage3_hybrid_run.py are NOT modified.
"""
from __future__ import annotations

import math

from viability_agi.environment import ActionType

from certified_curiosity_agent import CertifiedCuriosityAgent, CONTRA_CLIP
from invariant_chain_agent import ConvexRegion


class CertTTLAgent(CertifiedCuriosityAgent):
    def __init__(self, config, certify_constraint: bool = False,
                 drift_invalidate: bool = True, n_poly: int = 32,
                 cert_ttl=None, invalidate_scope: str = "none", **kw):
        if invalidate_scope not in ("none", "eid", "global"):
            raise ValueError(f"bad invalidate_scope {invalidate_scope}")
        self.cert_ttl = None if cert_ttl is None else int(cert_ttl)
        self.invalidate_scope = str(invalidate_scope)
        self.n_ttl_expired = 0        # anchors dropped by TTL (cumulative)
        self.n_instant_eid = 0        # instant eid-scope invalidations
        self.n_instant_global = 0     # instant global-scope invalidations
        self._anchors_out = {}        # eid -> list[(step, op, payload)]
        self._anchors_in = {}
        self._live_out = {}           # eid -> id(region) the anchors built
        self._live_in = {}
        self._dirty_out = set()
        self._dirty_in = set()
        super().__init__(config, certify_constraint=certify_constraint,
                         drift_invalidate=drift_invalidate, n_poly=n_poly, **kw)

    # ---- anchor bookkeeping --------------------------------------------------
    def _cert_reset(self):
        super()._cert_reset()
        self._anchors_out = {}
        self._anchors_in = {}
        self._live_out = {}
        self._live_in = {}
        self._dirty_out = set()
        self._dirty_in = set()

    def _push_anchor(self, store, eid, step, op, payload):
        store.setdefault(eid, []).append((step, op, payload))

    def _flip(self, eid, p_in, p_out, step):
        # record the anchor, then let the parent do the geometric clip
        self._push_anchor(self._anchors_out, eid, step, "flip",
                          (tuple(p_in), tuple(p_out)))
        self._push_anchor(self._anchors_in, eid, step, "flip",
                          (tuple(p_in), tuple(p_out)))
        super()._flip(eid, p_in, p_out, step)

    def _bite_anchor(self, eid, p, step):
        self._push_anchor(self._anchors_out, eid, step, "disk_out", tuple(p))
        self._push_anchor(self._anchors_in, eid, step, "disk_in", tuple(p))

    # ---- lazy rebuild --------------------------------------------------------
    def _prune(self, store, dirty, now):
        if self.cert_ttl is None:
            return
        cut = now - self.cert_ttl
        for eid, anchors in store.items():
            kept = [a for a in anchors if a[0] > cut]
            if len(kept) != len(anchors):
                self.n_ttl_expired += len(anchors) - len(kept)
                store[eid] = kept
                dirty.add(eid)

    def _rebuild_region(self, eid, anchors, domain):
        reg = ConvexRegion((0.0, 0.0, self.cfg.width, self.cfg.height),
                           self.n_poly)
        for step, op, payload in anchors:
            if op == "flip":
                p_in, p_out = payload
                ax = 2.0 * (p_out[0] - p_in[0])
                ay = 2.0 * (p_out[1] - p_in[1])
                rhs = ((p_out[0] ** 2 + p_out[1] ** 2)
                       - (p_in[0] ** 2 + p_in[1] ** 2))
                reg.clip(ax, ay, rhs, {"kind": "visibility_flip", "step": step,
                                       "domain": domain})
            elif op == "disk_out":
                reg.clip_disk(payload, self.r,
                              {"kind": "bite_landed", "step": step,
                               "domain": "out"})
            elif op == "disk_in":
                n = self.n_poly
                ap = self.r * math.cos(math.pi / n)
                for k in range(n):
                    ang = 2.0 * math.pi * (k + 0.5) / n
                    ax, ay = math.cos(ang), math.sin(ang)
                    reg.clip(ax, ay, ax * payload[0] + ay * payload[1] + ap,
                             {"kind": "bite_landed", "step": step,
                              "domain": "in"})
                    if reg.empty:
                        break
            if reg.empty:
                break
        return reg

    def _ensure_regions(self, now):
        if self.cert_ttl is None:
            return
        self._prune(self._anchors_out, self._dirty_out, now)
        self._prune(self._anchors_in, self._dirty_in, now)
        for eid in list(self._dirty_out):
            anchors = self._anchors_out.get(eid, [])
            if anchors:
                reg = self._rebuild_region(eid, anchors, "out")
                self.c_regions[eid] = reg
            else:
                self.c_regions.pop(eid, None)
            self._dirty_out.discard(eid)
        for eid in list(self._dirty_in):
            anchors = self._anchors_in.get(eid, [])
            if anchors:
                reg = self._rebuild_region(eid, anchors, "in")
                self.c_regions_in[eid] = reg
            else:
                self.c_regions_in.pop(eid, None)
            self._dirty_in.discard(eid)

    # ---- instant invalidation ------------------------------------------------
    def _instant_invalidate(self, eid):
        if self.invalidate_scope == "global":
            self.n_instant_global += 1
            self._cert_reset()
        elif self.invalidate_scope == "eid":
            self.n_instant_eid += 1
            self._anchors_out.pop(eid, None)
            self._anchors_in.pop(eid, None)
            self.c_regions.pop(eid, None)
            self.c_regions_in.pop(eid, None)
            self.c_last_vis.pop(eid, None)
            self.c_last_invis.pop(eid, None)
            self._dirty_out.discard(eid)
            self._dirty_in.discard(eid)

    # ---- perception: contradiction detection + TTL prune ---------------------
    def _perceive(self, obs):
        if self.certify_constraint:
            for e in obs.visible_resources:
                m = self.ents.get(e.entity_id)
                if (m is not None
                        and math.hypot(e.x - m["x"], e.y - m["y"]) > CONTRA_CLIP):
                    # parent appends this to signal B; instant action is extra
                    self._instant_invalidate(e.entity_id)
        super()._perceive(obs)
        if self.certify_constraint:
            self._ensure_regions(obs.step)

    # ---- bite intake: record anchors alongside parent's geometric clip -------
    def learn_step(self, action, info, obs):
        if not self.certify_constraint:
            super().learn_step(action, info, obs)
            return
        # detect a landed bite BEFORE parent consumes info (parent reads it too)
        eid = info.get("consumed_resource_id")
        gain = float(info.get("energy_gained", 0.0) or 0.0)
        if action.kind == ActionType.FORAGE and eid is not None and gain > 0.0:
            self._bite_anchor(eid, tuple(obs.position), obs.step)
        super().learn_step(action, info, obs)
        self._ensure_regions(obs.step)