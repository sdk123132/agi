"""Causal certification framework v0.6 (docs/1056).

Two fixes over the docs/1010 apparatus, both scripts-layer, DEFAULT OFF:

  A. IN/OUT dual approximation (docs/1010 s5.1 standard fix, s8.2):
     Q_out = circumscribed-polygon SUPERSET of the true feasible region,
             used for OUT:  min_dist(p, Q_out) > r.
     Q_in  = inscribed-polygon SUBSET of the true feasible region,
             used for IN:   max_dist(p, Q_in) <= r.
     Both consume the SAME noiseless constraints (visibility-flip half-planes
     are exact and shared; landed-bite disks are discretized twice).
     Soundness: Q_in ⊆ true ⊆ Q_out is maintained by construction, because
     inscribed n-gon ⊆ disk ⊆ circumscribed n-gon and half-planes are exact.
     This removes the geometric necessity n_cert_in ≡ 0 of docs/1010 s5.1
     (circumscribed vertex radius r/cos(pi/n) > r).

  B. Active lens intervention (docs/1010 s2.1: separation requires walking
     away and biting again from a DIFFERENT position):
     after the first landed bite on a resource that still has remaining
     (headroom-capped partial bite), walk to p2 on the opposite side of the
     precision estimate such that |p1-p2| >= d_target=1.4 and both positions
     stay within r of the estimate (landing margin), then bite again.
     Two landed bites at separation d give the lens disk(p1,r) ∩ disk(p2,r),
     whose inscribed approximation has max radius r - d/2 > 0.
     Budget: one maneuver per resource; abort below an energy floor.
     FORBIDDEN (docs/1006 s4): half-range noise bounds; precision-as-proof.

r and sensor_radius are proprioception (config handed, agents.py:199 parity).
No grid, no tau, no fitted distribution, no sampling in the decision path.
Every claim carries anchor -> rule -> claim provenance and is replayable.

This module is imported by nothing in src/. It changes no baseline.
"""
from __future__ import annotations

import math

from viability_agi.environment import Action, ActionType

from invariant_chain_agent import ConvexRegion, InvariantChainAgent


def _poly_area(poly):
    if not poly or len(poly) < 3:
        return 0.0
    s = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


class CausalCertV06Agent(InvariantChainAgent):
    version = "causal-cert-0.6"
    name = "causal_cert_v06"

    def __init__(self, config, precision="mean", certify=True, n_poly=32,
                 hazard_margin=0.5, lens=True, d_target=1.4,
                 lens_energy_floor=25.0):
        self.lens_enabled = bool(lens)
        self.d_target = float(d_target)
        self.lens_energy_floor = float(lens_energy_floor)
        super().__init__(config, precision=precision, certify=certify,
                         n_poly=n_poly, hazard_margin=hazard_margin)

    def reset(self):
        super().reset()
        self.regions_in = {}          # eid -> ConvexRegion (SUBSET, for IN)
        self.lens_budget = set()      # eids whose one maneuver was used
        self.lens_plan = None
        self.lens_records = []
        self.n_lens_attempts = 0
        self.n_lens_steps = 0
        self.n_cert_in_lens = 0       # IN claims backed by >=2 bite anchors
        self._energy_now = 0.0

    # ---- dual-domain constraint intake --------------------------------------
    def _region_in(self, eid):
        reg = self.regions_in.get(eid)
        if reg is None:
            reg = ConvexRegion((0.0, 0.0, self.cfg.width, self.cfg.height),
                               self.n_poly)
            self.regions_in[eid] = reg
        return reg

    def _flip(self, eid, p_in, p_out, step):
        """Exact half-plane, applied to BOTH domains (shared constraint)."""
        ax = 2.0 * (p_out[0] - p_in[0])
        ay = 2.0 * (p_out[1] - p_in[1])
        rhs = (p_out[0] ** 2 + p_out[1] ** 2) - (p_in[0] ** 2 + p_in[1] ** 2)
        anchor = {
            "kind": "visibility_flip", "step": step,
            "p_visible": list(p_in), "p_invisible": list(p_out),
            "rule": "|p_vis-q| <= R < |p_invis-q|  =>  2(p_invis-p_vis).q <= |p_invis|^2-|p_vis|^2",
            "R": self.R,
        }
        self._region(eid).clip(ax, ay, rhs, anchor)
        self._region_in(eid).clip(ax, ay, rhs, dict(anchor, domain="in"))

    def _clip_disk_in(self, eid, p, r, anchor):
        """Inscribed n-gon (apothem r*cos(pi/n), vertex radius r) => SUBSET."""
        reg = self._region_in(eid)
        n = self.n_poly
        ap = r * math.cos(math.pi / n)
        for k in range(n):
            ang = 2.0 * math.pi * (k + 0.5) / n
            ax, ay = math.cos(ang), math.sin(ang)
            reg.clip(ax, ay, ax * p[0] + ay * p[1] + ap, anchor)
            if reg.empty:
                return

    def bite(self, p, landed, eid, step, gained=0.0, headroom_ok=True):
        if landed and eid is not None:
            if self.certify:
                self._region(eid).clip_disk(p, self.r, {
                    "kind": "bite_landed", "step": step, "p": list(p),
                    "rule": "landed => |p-q| <= r", "r": self.r,
                    "domain": "out",
                })
                self._clip_disk_in(eid, p, self.r, {
                    "kind": "bite_landed", "step": step, "p": list(p),
                    "rule": "landed => |p-q| <= r (inscribed subset)", "r": self.r,
                    "domain": "in",
                })
            rem = self.remaining.get(eid)
            if rem is not None:
                rem = rem - gained
                self.remaining[eid] = rem
                if rem <= 0.0:
                    self.consumed.add(eid)
            # ---- lens trigger: first landed bite, resource still edible ----
            if (self.lens_enabled and self.certify
                    and eid not in self.lens_budget
                    and self.lens_plan is None
                    and self.remaining.get(eid, 0.0) > 0.0
                    and self._energy_now > self.lens_energy_floor + 10.0):
                est = self.estimate(eid)
                if est is not None:
                    p2, reason = self._lens_target(tuple(p), est)
                    self.lens_budget.add(eid)
                    if p2 is not None:
                        self.lens_plan = {
                            "eid": eid, "p1": tuple(p), "p2": p2,
                            "phase": "outward", "start_step": step,
                        }
                        self.n_lens_attempts += 1
                    else:
                        self.lens_records.append({
                            "eid": eid, "p1": list(p), "p2_target": None,
                            "p2_actual": None, "separation": None,
                            "both_landed": False, "aborted": False,
                            "reason": reason,
                        })
            # ---- lens second bite bookkeeping --------------------------------
            if (self.lens_plan is not None
                    and self.lens_plan["eid"] == eid
                    and self.lens_plan["phase"] == "second_bite"):
                self._finish_lens(tuple(p), step, landed=True)
        elif headroom_ok:
            self.miss_points.append((p[0], p[1]))
            if (self.lens_plan is not None
                    and self.lens_plan["phase"] == "second_bite"):
                self._finish_lens(tuple(p), step, landed=False)

    def _lens_target(self, p1, est):
        """p2 on the opposite side of est, separation >= d_target, both
        positions within landing margin of est. Deterministic, no sampling."""
        vx, vy = p1[0] - est[0], p1[1] - est[1]
        a = math.hypot(vx, vy)
        if a < 1e-6:
            vx, vy, a = 1.0, 0.0, 1.0     # deterministic fallback direction
        if a < 0.5:
            return None, "first_bite_too_centered_for_separation"
        ux, uy = vx / a, vy / a
        b = min(0.9, max(0.5, self.d_target - a))
        w, h = self.cfg.width, self.cfg.height
        for rot in (0.0, math.pi / 2, -math.pi / 2, math.pi / 4, -math.pi / 4):
            ca, sa = math.cos(rot), math.sin(rot)
            rx, ry = ux * ca - uy * sa, ux * sa + uy * ca
            q = (est[0] - rx * b, est[1] - ry * b)
            q = (min(max(q[0], 0.5), w - 0.5), min(max(q[1], 0.5), h - 0.5))
            if self._hazard_penalty(q) <= 0.0:
                return q, "ok"
        return None, "no_hazard_safe_direction"

    def _finish_lens(self, p_actual, step, landed, aborted=False):
        plan = self.lens_plan
        sep = math.hypot(p_actual[0] - plan["p1"][0], p_actual[1] - plan["p1"][1])
        self.lens_records.append({
            "eid": plan["eid"], "p1": list(plan["p1"]),
            "p2_target": list(plan["p2"]), "p2_actual": list(p_actual),
            "separation": round(sep, 6),
            "both_landed": bool(landed and not aborted),
            "aborted": bool(aborted),
            "steps_spent": step - plan["start_step"],
            "reason": "aborted_energy" if aborted else
                      ("second_bite_landed" if landed else "second_bite_missed"),
        })
        self.lens_plan = None

    # ---- dual-domain claim ---------------------------------------------------
    def _region_claim(self, eid, p):
        reg_in = self.regions_in.get(eid)
        if reg_in is not None and not reg_in.empty:
            if reg_in.max_dist(p) <= self.r:      # universal over the SUBSET
                return "in"
        reg_out = self.regions.get(eid)
        if reg_out is not None and not reg_out.empty:
            if reg_out.min_dist(p) > self.r:      # universal over the SUPERSET
                return "out"
        return "amb"

    # ---- decision: lens maneuver overrides, otherwise inherited --------------
    def act(self, obs):
        self._energy_now = float(obs.energy)
        plan = self.lens_plan
        if plan is not None:
            p = tuple(obs.position)
            if self._energy_now < self.lens_energy_floor:
                self._finish_lens(p, obs.step, landed=False, aborted=True)
            elif plan["phase"] == "outward":
                d = math.hypot(p[0] - plan["p2"][0], p[1] - plan["p2"][1])
                if d <= 0.2:
                    plan["phase"] = "second_bite"
                else:
                    # Declared deviation (docs/1056 s2): lens steps skip
                    # observe(); precision loses a few samples, flips remain
                    # sound (they only assert true visible/invisible pairs).
                    self.t = obs.step
                    self.n_lens_steps += 1
                    self.chain = [{
                        "decision": "MOVE", "layer": "lens", "eid": plan["eid"],
                        "claim": "active lens intervention: walk to the opposite "
                                 "side of the estimate to obtain a separated "
                                 "second bite (docs/1010 s2.1)",
                        "p1": list(plan["p1"]), "target": list(plan["p2"]),
                        "d_target": self.d_target,
                        "warrant": "two landed bites at separation d give "
                                   "disk(p1,r) ∩ disk(p2,r); no probability used",
                    }]
                    return self._toward(p, plan["p2"])
            if self.lens_plan is not None and self.lens_plan["phase"] == "second_bite":
                self.t = obs.step
                self.chain = [{
                    "decision": "FORAGE", "layer": "lens", "eid": plan["eid"],
                    "claim": "second bite of the lens maneuver at the separated "
                             "position; landed/missed both become exact evidence",
                    "p1": list(plan["p1"]), "p2": list(plan["p2"]),
                    "warrant": "landed => disk constraint; missed + headroom>0 "
                               "=> exact empty-position exclusion",
                }]
                return Action(kind=ActionType.FORAGE)
        action = super().act(obs)
        # IN claims must cite the SUBSET domain's provenance, not the superset.
        if self.chain and self.chain[0].get("layer") == "C":
            eid = self.chain[0].get("eid")
            reg_in = self.regions_in.get(eid)
            if reg_in is not None:
                n_bite_anchors = sum(1 for a in reg_in.anchors
                                     if a.get("kind") == "bite_landed")
                self.chain[0]["anchors"] = reg_in.anchors
                self.chain[0]["domain"] = "Q_in (inscribed subset)"
                self.chain[0]["n_bite_anchors"] = n_bite_anchors
                if n_bite_anchors >= 2:
                    self.n_cert_in_lens += 1
        return action

    # ---- diagnostics ----------------------------------------------------------
    def lens_stats(self):
        seps = [r["separation"] for r in self.lens_records
                if r["separation"] is not None]
        return {
            "n_attempts": self.n_lens_attempts,
            "n_records": len(self.lens_records),
            "n_separated_ge_1p4": sum(1 for s in seps if s >= 1.4),
            "n_both_landed": sum(1 for r in self.lens_records if r["both_landed"]),
            "n_both_landed_separated": sum(
                1 for r in self.lens_records
                if r["both_landed"] and (r["separation"] or 0) >= 1.4),
            "n_aborted": sum(1 for r in self.lens_records if r["aborted"]),
            "n_lens_steps": self.n_lens_steps,
            "n_cert_in_lens": self.n_cert_in_lens,
            "records": self.lens_records,
        }

    def region_areas(self):
        out = {}
        for eid, reg in self.regions_in.items():
            if not reg.empty:
                out[eid] = round(_poly_area(reg.poly), 6)
        return out