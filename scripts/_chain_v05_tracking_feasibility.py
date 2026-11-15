"""docs/991 §5.4 feasibility probe: does true-position tracking localise at all?

OFFLINE. Reads the existing certified logs (2193000 / 2194000) and runs only the
tracker. No worlds are run, no src is modified. If docs/991 §5.2's lower floor
triggers (certainty < 0.05), the pre-registration says: do NOT build the main
device, write the negative result and close the route.

Constraints implemented (docs/991 §3), none of which contains tau:
  visibility flip   e visible at p1, invisible at p2, never consumed
                    => |p1-q| <= R < |p2-q|  =>  |p1-q| < |p2-q|   (half-plane, R-free)
  bite flip         landed at p1, missed at p2 (e non-empty, headroom>0)
                    => |p1-q| < |p2-q|                              (half-plane, r-free)
  bite at p         r >= min_{q in Q} |p-q|      (raises r.lo)
  miss at p         r <  max_{q in Q} |p-q|      (lowers r.hi)

Leak guards (docs/991 §5.3): the tracker never sees true resource coordinates,
never initialises Q from an observed coordinate, and never reads sensor_noise_std,
interaction_radius or sensor_radius. The grid box is a DECLARED prior, recorded
in the output, and its adequacy is checked against the truth afterwards.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.episode import make_world  # noqa: E402

H = 0.25
BOX = 24.0          # declared prior, NOT read from the world
INF = float("inf")
TOL = 1e-9
BANDS = ((2193000, "logs/chain_mech_2193000"), (2194000, "logs/chain_mech_2194000"))
N_FIT, N_VAL = 60, 40


class Tracker:
    """Per-resource feasible-position set on a grid, plus a bracket for r."""

    def __init__(self, h=H, box=BOX):
        self.h, self.box = h, box
        self.cr = h * math.sqrt(2.0) / 2.0   # max centre-to-point distance in a cell
        self.n = int(round(box / h))
        ax = (np.arange(self.n) + 0.5) * h
        self.gx, self.gy = np.meshgrid(ax, ax, indexing="ij")
        self.gx = self.gx.ravel()
        self.gy = self.gy.ravel()
        self.ncell = self.n * self.n
        self.Q: dict[str, np.ndarray] = {}
        self.consumed: set[str] = set()
        self.last_visible: dict[str, tuple[float, float]] = {}
        self.last_invisible: dict[str, tuple[float, float]] = {}
        self.r_lo, self.r_hi = 0.0, INF
        self.n_flip = 0
        self.n_bite_constraints = 0
        self.history: list[tuple[int, int]] = []   # (step, median |Q|)

    def _ensure(self, eid):
        if eid not in self.Q:
            self.Q[eid] = np.ones(self.ncell, dtype=bool)

    def _halfplane(self, eid, p1, p2):
        """|p1-q| < |p2-q|  <=>  (p2-p1).q < (|p2|^2-|p1|^2)/2.

        Squaring both sides: |p1|^2 - 2 p1.q < |p2|^2 - 2 p2.q, so
        2 (p2-p1).q < |p2|^2 - |p1|^2. Sanity: p1=(0,0), p2=(2,0) gives
        2 qx < 2, i.e. qx < 1 -- the half-plane nearer p1, as required.

        A cell stands for every q within h/2 of its centre, so the centre can
        violate a constraint the true q satisfies. Projecting that box onto the
        normal gives the margin |a|_1 * h/2; without it aggressive cuts clip the
        true cell (measured: 6/40 greedy trials lost truth, all with margin
        < 0.125 -- results/chain_v05_flip_budget_sound_20261112.json).
        """
        self._ensure(eid)
        ax, ay = p2[0] - p1[0], p2[1] - p1[1]
        rhs = (p2[0] ** 2 + p2[1] ** 2 - p1[0] ** 2 - p1[1] ** 2) / 2.0
        m = (abs(ax) + abs(ay)) * self.h / 2.0
        self.Q[eid] &= (ax * self.gx + ay * self.gy) < rhs + m - TOL
        self.n_flip += 1

    def _d2(self, p):
        return np.hypot(self.gx - p[0], self.gy - p[1])

    def observe(self, pos, visible, step):
        """visible: {eid: (x_obs, y_obs, remaining)}; pos is EXACT."""
        seen = set(visible)
        for eid in seen:
            self._ensure(eid)
        # visible -> invisible:  |p1-q| <= R < |p2-q|
        for eid, p1 in list(self.last_visible.items()):
            if eid in seen or eid in self.consumed:
                continue
            self._halfplane(eid, p1, pos)      # §3.1, guarded by §3.3
        # invisible -> visible:  |p1-q| <= R < |p2-q| with p1 = now, p2 = before
        for eid in seen:
            p2 = self.last_invisible.get(eid)
            if p2 is not None and eid not in self.consumed:
                self._halfplane(eid, pos, p2)
        for eid in seen:
            self.last_visible[eid] = pos
            self.last_invisible.pop(eid, None)
        for eid in list(self.last_visible):
            if eid not in seen:
                del self.last_visible[eid]
        for eid in self.Q:
            if eid not in seen:
                self.last_invisible[eid] = pos
        if self.Q:
            med = int(np.median([int(q.sum()) for q in self.Q.values()]))
            self.history.append((step, med))

    def bite(self, pos, landed, eid, headroom_ok):
        cr = self.cr
        if landed and eid is not None:
            self._ensure(eid)
            self.consumed.add(eid)
            d = self._d2(pos)
            q = self.Q[eid]
            if q.any():
                self.r_lo = max(self.r_lo, max(0.0, float(d[q].min()) - cr))
                # a bite also says q is within r.hi of p
                if math.isfinite(self.r_hi):
                    self.Q[eid] = q & (d <= self.r_hi + cr + TOL)
            self.n_bite_constraints += 1
        elif headroom_ok:
            # miss: every never-consumed resource is farther than r
            for e, q in self.Q.items():
                if e in self.consumed or not q.any():
                    continue
                d = self._d2(pos)
                self.r_hi = min(self.r_hi, float(d[q].max()) + cr)
                q &= d > self.r_lo - cr - TOL
            self.n_bite_constraints += 1

    def classify(self, pos):
        """Per-resource: 'in' (certainly in range), 'out', or 'amb'.

        Both tests are widened by the cell radius so that a cell is only called
        'in' when EVERY point in it is within r.lo, and only 'out' when every
        point is beyond r.hi. Calling the centre the position would manufacture
        certainty the grid does not support.
        """
        out = {}
        cr = self.cr
        for eid, q in self.Q.items():
            if not q.any():
                out[eid] = "empty"      # contradiction: feasible set wiped out
                continue
            d = self._d2(pos)[q]
            if float(d.max()) + cr <= self.r_lo + TOL:
                out[eid] = "in"
            elif float(d.min()) - cr > self.r_hi - TOL:
                out[eid] = "out"
            else:
                out[eid] = "amb"
        return out


def read_life(path):
    recs = [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return recs


def run_life(recs, seed, truth=None):
    """truth: {eid: (x,y)} used ONLY to validate soundness after tracking.

    The tracker itself never receives it (docs/991 §5.3 leak guards).
    """
    tr = Tracker()
    n_forage = n_decidable = n_violation = n_amb = 0
    n_empty_contradiction = 0
    energy_plateau = 0.0      # counted, not the true max_energy
    cls_hist, r_lo_seen, r_hi_seen = [], [], []
    for rec in recs:
        pl = rec.get("payload", {})
        obs = pl.get("observation")
        if obs is None:
            continue
        pos = tuple(obs["position"])
        energy_plateau = max(energy_plateau, obs["energy"])
        vis = {e["entity_id"]: (e["x"], e["y"], e.get("remaining_energy"))
               for e in obs.get("visible_resources", [])}
        act = pl.get("action") or {}
        info = pl.get("info") or {}
        if rec.get("event_type") == "step" and act.get("kind") == "forage":
            # energy < the highest energy ever observed => headroom > 0, because
            # an observed energy is always <= the true ceiling. Counted, not oracle.
            headroom_ok = obs["energy"] < energy_plateau - TOL
            landed = info.get("consumed_resource_id") is not None
            cls = tr.classify(pos)
            n_forage += 1
            if any(v == "empty" for v in cls.values()):
                n_empty_contradiction += 1
            hist = {"in": 0, "out": 0, "amb": 0}
            for v in cls.values():
                if v in hist:
                    hist[v] += 1
            cls_hist.append(hist)
            r_lo_seen.append(tr.r_lo)
            r_hi_seen.append(tr.r_hi if math.isfinite(tr.r_hi) else -1.0)
            # The bite lands iff the nearest non-empty resource is within r.
            # So ONE certainly-in resource decides "lands"; only ALL certainly-out
            # decides "misses". Requiring every resource classified was too strict.
            if hist["in"] > 0:
                n_decidable += 1
                if not landed:
                    n_violation += 1
            elif cls and hist["amb"] == 0:
                n_decidable += 1
                if landed:
                    n_violation += 1
            else:
                n_amb += 1
            tr.bite(pos, landed, info.get("consumed_resource_id"), headroom_ok)
        tr.observe(pos, vis, obs["step"])

    sizes = [int(q.sum()) for q in tr.Q.values()]
    retained = lost = 0
    lost_ids = []
    if truth:
        for eid, q in tr.Q.items():
            if eid not in truth:
                continue
            tx, ty = truth[eid]
            ix = min(tr.n - 1, max(0, int(tx / tr.h)))
            iy = min(tr.n - 1, max(0, int(ty / tr.h)))
            if q[ix * tr.n + iy]:
                retained += 1
            else:
                lost += 1
                lost_ids.append(eid)
    return {
        "seed": seed, "n_resources_tracked": len(tr.Q),
        "n_forage": n_forage, "n_decidable": n_decidable, "n_ambiguous": n_amb,
        "n_soundness_violations": n_violation,
        "n_empty_feasible_set": n_empty_contradiction,
        "n_visibility_flips": tr.n_flip, "n_bite_constraints": tr.n_bite_constraints,
        "r_bracket": [tr.r_lo, tr.r_hi if math.isfinite(tr.r_hi) else "inf"],
        "final_Q_sizes": sizes,
        "final_Q_median": int(np.median(sizes)) if sizes else None,
        "final_Q_min": min(sizes) if sizes else None,
        "n_localised_le16": sum(1 for s in sizes if s <= 16),
        "truth_retained": retained, "truth_lost": lost, "truth_lost_ids": lost_ids[:5],
        "diag_max_r_lo": max(r_lo_seen) if r_lo_seen else None,
        "diag_min_r_hi": min([v for v in r_hi_seen if v >= 0], default=None),
        "diag_forage_steps_with_any_in": sum(1 for h in cls_hist if h["in"] > 0),
        "diag_forage_steps_all_out": sum(1 for h in cls_hist
                                         if h["amb"] == 0 and h["in"] == 0 and h["out"] > 0),
        "diag_mean_amb_per_forage": (sum(h["amb"] for h in cls_hist) / len(cls_hist)
                                     if cls_hist else None),
        "history": tr.history[::10],
    }


def truth_check(seeds):
    """Leak guard §5.3: was the true position inside the DECLARED box?"""
    bad = []
    for seed in seeds:
        cfg = make_world(seed)
        for res in cfg.resources:
            if not (0 <= res.x <= BOX and 0 <= res.y <= BOX):
                bad.append((seed, res.entity_id, res.x, res.y))
    return {"box": BOX, "h": H, "n_out_of_box": len(bad), "examples": bad[:5],
            "note": "truth read ONLY here, after tracking, to validate the declared prior"}


def main():
    report = {"probe": "docs/991 §5.4 true-position tracking feasibility",
              "offline": True, "src_modified": False,
              "grid": {"h": H, "box": BOX, "cells_per_resource": int((BOX / H) ** 2)},
              "bands": {}}
    allseeds = []
    for band, logdir in BANDS:
        rows = []
        for seed in range(band + N_FIT, band + N_FIT + N_VAL):
            p = ROOT / logdir / f"life_{seed}.jsonl"
            if not p.exists():
                continue
            rows.append(run_life(read_life(p), seed,
                                 truth={r.entity_id: (r.x, r.y)
                                        for r in make_world(seed).resources}))
            allseeds.append(seed)
        tf = sum(r["n_forage"] for r in rows)
        td = sum(r["n_decidable"] for r in rows)
        tv = sum(r["n_soundness_violations"] for r in rows)
        te = sum(r["n_empty_feasible_set"] for r in rows)
        sizes = [s for r in rows for s in r["final_Q_sizes"]]
        report["bands"][str(band)] = {
            "n_lives": len(rows), "n_forage": tf, "n_decidable": td,
            "certainty_rate": td / tf if tf else 0.0,
            "n_soundness_violations": tv, "n_empty_feasible_set": te,
            "n_visibility_flips": sum(r["n_visibility_flips"] for r in rows),
            "n_bite_constraints": sum(r["n_bite_constraints"] for r in rows),
            "median_final_Q": int(np.median(sizes)) if sizes else None,
            "n_resources_localised_le16": sum(1 for s in sizes if s <= 16),
            "n_resources_tracked": len(sizes),
            "truth_retained": sum(r["truth_retained"] for r in rows),
            "truth_lost": sum(r["truth_lost"] for r in rows),
            "diag_max_r_lo": max([r["diag_max_r_lo"] for r in rows
                                  if r["diag_max_r_lo"] is not None], default=None),
            "diag_min_r_hi": min([r["diag_min_r_hi"] for r in rows
                                  if r["diag_min_r_hi"] is not None], default=None),
            "diag_forage_steps_with_any_in": sum(r["diag_forage_steps_with_any_in"] for r in rows),
            "diag_forage_steps_all_out": sum(r["diag_forage_steps_all_out"] for r in rows),
            "lives": rows,
        }
        b = report["bands"][str(band)]
        print(f"=== band {band}: lives={b['n_lives']} forage={tf} "
              f"decidable={td} certainty={b['certainty_rate']:.6f}")
        print(f"    violations={tv} empty_feasible_set={te} "
              f"flips={b['n_visibility_flips']} bite_constraints={b['n_bite_constraints']}")
        print(f"    median_final_Q={b['median_final_Q']} "
              f"localised<=16: {b['n_resources_localised_le16']}/{b['n_resources_tracked']}")
        print(f"    TRUTH retained={b['truth_retained']} lost={b['truth_lost']} "
              f"(lost>0 means the constraint rules are UNSOUND)")
        print(f"    DIAG max_r_lo={b['diag_max_r_lo']} min_r_hi={b['diag_min_r_hi']} "
              f"steps_with_any_in={b['diag_forage_steps_with_any_in']} "
              f"steps_all_out={b['diag_forage_steps_all_out']}")

    report["truth_box_check"] = truth_check(allseeds)
    rates = [report["bands"][str(b)]["certainty_rate"] for b, _ in BANDS]
    lost = sum(report["bands"][str(b)]["truth_lost"] for b, _ in BANDS)
    retained = sum(report["bands"][str(b)]["truth_retained"] for b, _ in BANDS)
    p_below_floor = all(r < 0.05 for r in rates)
    report["verdict"] = {
        "certainty_rates": rates,
        "truth_retained": retained, "truth_lost": lost,
        "constraint_rules_sound": lost == 0,
        "arm_measured": "P only (passive logs)",
        "P_below_0_05": p_below_floor,
        "lower_floor_0_05_evaluable": False,
        "why_not_evaluable": (
            "docs/991 §5.2's lower floor requires BOTH P and A below 0.05. This probe "
            "replays passive logs, so it can only measure P. Reporting 'floor triggered' "
            "from P alone would be a post-hoc relaxation of the pre-registration, which "
            "§7 forbids. The A arm needs an intervention run, or an owner decision."),
        "precommitted_action": (
            "APPARATUS UNSOUND: truth was eliminated, so the certainty rate is not "
            "interpretable. Fix the constraint rules before applying docs/991 §5.2."
            if lost > 0 else
            ("P arm certainty is below 0.05 on both bands and the constraint rules are "
             "sound. The route is NOT closed: §5.2's two-arm floor is not evaluable "
             "offline. Measure the A arm's flip budget before deciding (docs/991 §5.3)."
             if p_below_floor else
             "P floor not triggered; proceed to build src/viability_agi/chain/tracking.py")),
    }
    print("\n=== verdict")
    print("   certainty rates:", [f"{r:.6f}" for r in rates])
    print(f"   TRUTH retained={retained} lost={lost}  constraint_rules_sound={lost == 0}")
    print("   arm measured: P only (passive logs); P below 0.05:", p_below_floor)
    print("   §5.2 two-arm floor evaluable offline: False")
    print("   truth outside declared box:", report["truth_box_check"]["n_out_of_box"])
    print("   action:", report["verdict"]["precommitted_action"])

    out = ROOT / "results/chain_v05_tracking_feasibility_sound_20261112.json"
    if out.exists():
        raise SystemExit(f"REFUSING to overwrite existing artifact {out.name}")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", out.name)


if __name__ == "__main__":
    main()