"""Invariant-anchored causal chain candidate (docs/1006 §5, docs/1007).

Three layers, separately ablatable, each with a different epistemic status:

  P  precision      arithmetic mean of repeated observations of a STATIC
                    resource. Warrant: Resource is a frozen dataclass and the
                    world never moves it. Gives accuracy, NOT certification.
  C  certification  intersection of NOISELESS constraints only: visibility
                    flips (the sensor filter tests TRUE distance, so visibility
                    is noise-free) and landed bites. r and sensor_radius are
                    proprioception, the same way agents.py:199 gives the
                    official baseline. Gives soundness, NOT accuracy.
  D  decision       certified claims override the precision layer; every
                    decision carries a readable proof chain.

The feasible region is kept as a convex polygon SUPERSET: disks are replaced by
circumscribed n-gons, so the polygon contains the true region. Both tests are
then conservative in the sound direction:

  certified IN  at p:  max_dist(p, poly) <= r   (max attained at a vertex)
  certified OUT at p:  min_dist(p, poly) >  r

No grid, no cell radius, no tau, no fitted distribution, no sampling. Every
constraint stores the event that produced it, so a claim can be read back as
anchor -> rule -> claim and replayed.

DEFAULT OFF: this module is imported by nothing in src/. It changes no baseline.
"""

from __future__ import annotations

import math

from viability_agi.environment import Action, ActionType


def _seg_dist(p, a, b):
    ax, ay = a
    bx, by = b
    px, py = p
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 <= 1e-18:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / L2
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


class ConvexRegion:
    """Convex polygon superset of the feasible set, with provenance."""

    __slots__ = ("poly", "anchors", "n_poly", "empty")

    def __init__(self, box, n_poly=32):
        x0, y0, x1, y1 = box
        self.poly = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        self.anchors = []
        self.n_poly = n_poly
        self.empty = False

    def clip(self, ax, ay, rhs, anchor):
        """Keep {q : ax*qx + ay*qy <= rhs}. Sutherland-Hodgman, one half-plane."""
        if self.empty:
            return
        poly = self.poly
        out = []
        n = len(poly)
        for i in range(n):
            cur = poly[i]
            nxt = poly[(i + 1) % n]
            dc = ax * cur[0] + ay * cur[1] - rhs
            dn = ax * nxt[0] + ay * nxt[1] - rhs
            if dc <= 0.0:
                out.append(cur)
            if (dc < 0.0 < dn) or (dn < 0.0 < dc):
                t = dc / (dc - dn)
                out.append((cur[0] + t * (nxt[0] - cur[0]),
                            cur[1] + t * (nxt[1] - cur[1])))
        self.poly = out
        self.anchors.append(anchor)
        if len(out) < 3:
            self.empty = True

    def clip_disk(self, p, r, anchor):
        """Intersect with a circumscribed n-gon of apothem r => SUPERSET of disk."""
        n = self.n_poly
        rv = r / math.cos(math.pi / n)
        for k in range(n):
            ang = 2.0 * math.pi * k / n
            ax, ay = math.cos(ang), math.sin(ang)
            self.clip(ax, ay, ax * p[0] + ay * p[1] + r, anchor)
            if self.empty:
                return

    def min_dist(self, p):
        if self.empty:
            return math.inf
        poly = self.poly
        n = len(poly)
        inside = True
        best = math.inf
        for i in range(n):
            a = poly[i]
            b = poly[(i + 1) % n]
            cross = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
            if cross < -1e-12:
                inside = False
            best = min(best, _seg_dist(p, a, b))
        return 0.0 if inside else best

    def max_dist(self, p):
        if self.empty:
            return math.inf
        return max(math.hypot(v[0] - p[0], v[1] - p[1]) for v in self.poly)

    def centroid(self):
        if self.empty or not self.poly:
            return None
        n = len(self.poly)
        return (sum(v[0] for v in self.poly) / n, sum(v[1] for v in self.poly) / n)


class InvariantChainAgent:
    version = "invariant-chain-0.1"
    name = "invariant_chain"

    def __init__(self, config, precision="mean", certify=True, n_poly=32,
                 hazard_margin=0.5, out_energy_guard=False,
                 out_bite_target=False, out_fallback_est=False,
                 out_guard_margin=10.0):
        self.cfg = config
        self.precision = precision          # "mean" | "last"
        self.certify = bool(certify)
        self.n_poly = n_poly
        self.hazard_margin = hazard_margin
        # docs/1622 D1 REPLACEMENT (OUT side), ALL DEFAULT OFF.
        # docs/1423 judged OUT green ON THIS FAMILY (its load_units reads
        # d1_exit_family_probe_1419.json), but warned GREEN != beneficial.
        # The OUT reaction here is _nav_out's ordering face (-clearance, dist).
        #   V-A out_energy_guard : skip an OUT target whose walk would starve us
        #   V-B out_bite_target  : prefer a point we can actually bite from
        #                          (uses OWN observation ledger, never world truth)
        #   V-C out_fallback_est : when no sound candidate exists, fall back to
        #                          the precision estimate instead of skipping
        self.out_energy_guard = bool(out_energy_guard)
        self.out_bite_target = bool(out_bite_target)
        self.out_fallback_est = bool(out_fallback_est)
        self.out_guard_margin = float(out_guard_margin)
        self.r = float(config.interaction_radius)      # proprioception
        self.R = float(config.sensor_radius)           # proprioception
        self.reset()

    def reset(self):
        self.obs = {}            # eid -> list of (x, y, step)
        self.remaining = {}      # eid -> last observed remaining (exact)
        self.regions = {}        # eid -> ConvexRegion
        self.consumed = set()
        self.miss_points = []    # positions where a FORAGE provably found nothing
        self.last_visible = {}   # eid -> position where it was last visible
        self.last_invisible = {}
        self.hazards = {}        # eid -> list of (x, y)
        self.known = set()
        self.t = 0
        self.chain = []          # readable proof chain of the last decision
        self.claims = []         # every certified claim, for the soundness audit
        self.n_cert_in = 0
        self.n_cert_out = 0
        self.n_cert_forage = 0
        self.n_precision_forage = 0
        self.n_contradiction = 0
        self.n_out_guard_block = 0
        self._sweep = None
        self._si = 0

    # ---- layer P: precision ----
    def estimate(self, eid):
        lst = self.obs.get(eid)
        if not lst:
            return None
        if self.precision == "last":
            return (lst[-1][0], lst[-1][1])
        n = len(lst)
        return (sum(o[0] for o in lst) / n, sum(o[1] for o in lst) / n)

    def k(self, eid):
        return len(self.obs.get(eid, ()))

    # ---- layer C: certification ----
    def _region(self, eid):
        reg = self.regions.get(eid)
        if reg is None:
            reg = ConvexRegion((0.0, 0.0, self.cfg.width, self.cfg.height), self.n_poly)
            self.regions[eid] = reg
        return reg

    def _flip(self, eid, p_in, p_out, step):
        """visible at p_in, invisible at p_out => |p_in-q| <= R < |p_out-q|.

        Rearranged to a half-plane in q. Visibility is noiseless because
        environment._observe filters on TRUE distance.
        """
        ax = 2.0 * (p_out[0] - p_in[0])
        ay = 2.0 * (p_out[1] - p_in[1])
        rhs = (p_out[0] ** 2 + p_out[1] ** 2) - (p_in[0] ** 2 + p_in[1] ** 2)
        self._region(eid).clip(ax, ay, rhs, {
            "kind": "visibility_flip", "step": step,
            "p_visible": list(p_in), "p_invisible": list(p_out),
            "rule": "|p_vis-q| <= R < |p_invis-q|  =>  2(p_invis-p_vis).q <= |p_invis|^2-|p_vis|^2",
            "R": self.R,
        })

    def observe(self, obs):
        p = tuple(obs.position)
        seen = {}
        for e in obs.visible_resources:
            seen[e.entity_id] = (e.x, e.y)
            self.obs.setdefault(e.entity_id, []).append((e.x, e.y, obs.step))
            if e.remaining_energy is not None:
                self.remaining[e.entity_id] = e.remaining_energy
            self.known.add(e.entity_id)
        for e in obs.visible_hazards:
            self.hazards.setdefault(e.entity_id, []).append((e.x, e.y))

        if self.certify:
            for eid, p1 in list(self.last_visible.items()):
                if eid in seen or eid in self.consumed:
                    continue
                self._flip(eid, p1, p, obs.step)
            for eid in seen:
                p2 = self.last_invisible.get(eid)
                if p2 is not None and eid not in self.consumed:
                    self._flip(eid, p, p2, obs.step)
            for eid in seen:
                self.last_visible[eid] = p
                self.last_invisible.pop(eid, None)
            for eid in list(self.last_visible):
                if eid not in seen:
                    del self.last_visible[eid]
            for eid in self.known:
                if eid not in seen:
                    self.last_invisible[eid] = p
        self._p = p

    def bite(self, p, landed, eid, step, gained=0.0, headroom_ok=True):
        if landed and eid is not None:
            if self.certify:
                self._region(eid).clip_disk(p, self.r, {
                    "kind": "bite_landed", "step": step, "p": list(p),
                    "rule": "landed => |p-q| <= r", "r": self.r,
                })
            # remaining is reported noiselessly, so depletion is exact arithmetic.
            # A partial bite (headroom-capped) leaves the resource edible.
            rem = self.remaining.get(eid)
            if rem is not None:
                rem = rem - gained
                self.remaining[eid] = rem
                if rem <= 0.0:
                    self.consumed.add(eid)
        elif headroom_ok:
            # _forage returns no id iff no resource with remaining>0 is within r,
            # OR headroom==0 forces gained to 0. Only the first case is evidence.
            # This is an EXACT disk exclusion, the signal _chain_v05 discarded
            # behind `if math.isfinite(self.r_hi)` (docs/1006 §3.4).
            self.miss_points.append((p[0], p[1]))
        # A miss exclusion is non-convex, so it never shrinks the convex region;
        # it is used as an exact per-position test instead (docs/1007 §3.3).

    def _miss_at(self, p):
        return any(abs(p[0] - m[0]) <= 1e-9 and abs(p[1] - m[1]) <= 1e-9
                   for m in self.miss_points)

    def classify(self, eid, p):
        """Sound certified claim, or 'amb'. Never reads truth."""
        if not self.certify or eid in self.consumed:
            return "amb"
        if self._miss_at(p):
            reg = self.regions.get(eid)
            if reg is not None and not reg.empty and reg.max_dist(p) <= self.r:
                self.n_contradiction += 1   # superset looseness, exact test wins
            return "out"
        return self._region_claim(eid, p)

    def _region_claim(self, eid, p):
        reg = self.regions.get(eid)
        if reg is None or reg.empty:
            return "amb"
        if reg.max_dist(p) <= self.r:
            return "in"
        if reg.min_dist(p) > self.r:
            return "out"
        return "amb"

    def _clearance(self, q):
        """Distance to the nearest provably-empty position. inf if no misses."""
        return min((math.hypot(q[0] - m[0], q[1] - m[1]) for m in self.miss_points),
                   default=math.inf)

    def _nav_out(self, eid, est, p):
        """Navigate a certified-OUT target without re-treading excluded ground.

        p itself has clearance 0, so any candidate with clearance > 0 differs
        from p and the resulting MOVE makes progress. Candidates are the sound
        region's vertices and centroid plus the precision estimate.
        """
        cands = [est]
        reg = self.regions.get(eid)
        if reg is not None and not reg.empty:
            cands.extend(reg.poly)
            c = reg.centroid()
            if c is not None:
                cands.append(c)
        cands = [q for q in cands if self._clearance(q) > 1e-9]
        if not cands:
            # docs/1622 V-C: give the target a chance via the precision estimate
            # instead of dropping it entirely.
            if self.out_fallback_est:
                return est
            return None
        # docs/1622 V-B: prefer a point we could actually BITE from, i.e. within r
        # of one of our OWN recorded sightings of this resource. Never reads the
        # world's true resource coordinates (contract lock K2).
        if self.out_bite_target:
            centres = [(o[0], o[1]) for o in self.obs.get(eid, [])]
            biteable = [q for q in cands
                        if any(math.hypot(q[0] - cx, q[1] - cy) <= self.r
                               for cx, cy in centres)]
            if biteable:
                cands = biteable
        return min(cands, key=lambda q: (-self._clearance(q),
                                         math.hypot(q[0] - p[0], q[1] - p[1])))

    # ---- layer D: decision ----
    def _sweep_waypoints(self):
        if self._sweep is None:
            w, h = self.cfg.width, self.cfg.height
            step = 2.0 * self.R * 0.7
            pts = []
            j = 0
            y = 1.0
            while y < h:
                xs = [x for x in _frange(1.0, w - 1.0, step)]
                if j % 2:
                    xs = xs[::-1]
                pts.extend((x, y) for x in xs)
                y += step
                j += 1
            self._sweep = pts
        return self._sweep

    def _hazard_penalty(self, q):
        pen = 0.0
        for lst in self.hazards.values():
            n = len(lst)
            hx = sum(o[0] for o in lst) / n
            hy = sum(o[1] for o in lst) / n
            d = math.hypot(q[0] - hx, q[1] - hy)
            if d < self.r + self.hazard_margin:
                pen += (self.r + self.hazard_margin - d) * 10.0
        return pen

    def act(self, obs):
        self.observe(obs)
        p = self._p
        self.t = obs.step
        self.chain = []
        energy = float(obs.energy)
        headroom = self.cfg.max_energy - energy

        cert_in = []
        cert_out = []
        missed_here = self._miss_at(p)
        for eid in sorted(self.known):
            if eid in self.consumed or self.remaining.get(eid, 0.0) <= 0.0:
                continue
            c = self.classify(eid, p)
            if c == "amb":
                continue
            reg = self.regions.get(eid)
            self.claims.append({
                "step": obs.step, "eid": eid, "claim": c, "p": list(p),
                "source": "miss_exclusion" if (c == "out" and missed_here)
                          else "convex_region",
                "n_anchors": len(reg.anchors) if reg is not None else 0,
            })
            if c == "in":
                cert_in.append(eid)
                self.n_cert_in += 1
            else:
                cert_out.append(eid)
                self.n_cert_out += 1

        if cert_in:
            eid = cert_in[0]
            self.n_cert_forage += 1
            self.chain.append({
                "decision": "FORAGE", "layer": "C", "eid": eid,
                "claim": "certified IN: every point of the feasible region is within r",
                "anchors": self.regions[eid].anchors,
                "warrant": "noiseless constraints only; r is proprioception",
            })
            return Action(kind=ActionType.FORAGE)

        best = None
        best_key = None
        out_set = set(cert_out)
        # A miss says NOTHING edible is within r of p. This is decision hygiene
        # for every arm: without it a miss leaves p and the estimate unchanged,
        # so the argmax repeats the same FORAGE until death.
        n_override = 0
        for eid in sorted(self.known):
            if eid in self.consumed:
                continue
            rem = self.remaining.get(eid, 0.0)
            if rem <= 0.0:
                continue
            est = self.estimate(eid)
            if est is None:
                continue
            # Layer C overrides layer P: a certified OUT means the estimate is
            # wrong about reachability, so navigate by the sound region and
            # refuse to spend a FORAGE on it.
            if eid in out_set or missed_here:
                nav = self._nav_out(eid, est, p)
                if nav is None:
                    continue        # no sound direction: fall through to sweep
                # docs/1622 V-A: refuse an OUT navigation that would starve us.
                # Uses only proprioception (energy, costs) and the nav distance.
                if self.out_energy_guard:
                    dd = math.hypot(nav[0] - p[0], nav[1] - p[1])
                    kk = math.ceil(dd / max(self.cfg.max_move_distance, 1e-9))
                    proj = float(obs.energy) - kk * (
                        float(self.cfg.passive_energy_cost)
                        + float(self.cfg.move_energy_cost))
                    if proj <= self.out_guard_margin:
                        self.n_out_guard_block += 1
                        continue
                may_forage = False
                n_override += 1
            else:
                nav = est
                may_forage = True
            d = math.hypot(nav[0] - p[0], nav[1] - p[1])
            moves = d / self.cfg.max_move_distance
            cost = moves * (self.cfg.passive_energy_cost + self.cfg.move_energy_cost) \
                + self.cfg.passive_energy_cost
            gain = min(rem, headroom + self.cfg.passive_energy_cost)
            value = gain - cost - self._hazard_penalty(nav)
            key = (-value, d, eid)
            if best_key is None or key < best_key:
                best_key, best = key, (eid, nav, d, value, may_forage, est)

        if best is not None:
            eid, q, d, value, may_forage, est = best
            d_est = math.hypot(est[0] - p[0], est[1] - p[1])
            if may_forage and d_est <= self.r:
                self.n_precision_forage += 1
                self.chain.append({
                    "decision": "FORAGE", "layer": "P", "eid": eid,
                    "claim": f"estimate within r (d={d_est:.6f} <= r={self.r})",
                    "estimate": list(est), "k": self.k(eid),
                    "precision_mode": self.precision,
                    "warrant": "resource is static; NOT a certified claim",
                })
                return Action(kind=ActionType.FORAGE)
            self.chain.append({
                "decision": "MOVE", "layer": "C+P" if not may_forage else "P",
                "eid": eid,
                "claim": f"best net value {value:.4f}, nav distance {d:.6f}",
                "nav_target": list(q), "estimate": list(est), "k": self.k(eid),
                "precision_mode": self.precision,
                "certified_out_override": not may_forage,
                "n_certified_out_overrides": n_override,
                "warrant": "certified OUT navigates by the sound region"
                           if not may_forage else "resource is static; NOT certified",
            })
            return self._toward(p, q)

        wp = self._sweep_waypoints()
        while self._si < len(wp) and math.hypot(wp[self._si][0] - p[0], wp[self._si][1] - p[1]) < 0.5:
            self._si += 1
        target = wp[self._si] if self._si < len(wp) else (self.cfg.width / 2, self.cfg.height / 2)
        self.chain.append({
            "decision": "MOVE", "layer": "explore", "eid": None,
            "claim": "no known unconsumed resource; serpentine sweep to create visibility flips",
            "target": list(target),
        })
        return self._toward(p, target)

    def _toward(self, p, q):
        dx, dy = q[0] - p[0], q[1] - p[1]
        d = math.hypot(dx, dy)
        if d <= 1e-12:
            return Action(kind=ActionType.REST)
        L = min(d, self.cfg.max_move_distance)
        return Action(kind=ActionType.MOVE, dx=dx / d * L, dy=dy / d * L)

    def explain(self):
        return self.chain


def _frange(a, b, step):
    out = []
    x = a
    while x <= b + 1e-9:
        out.append(x)
        x += step
    return out