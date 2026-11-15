"""docs/991 §5.3 follow-up: how many visibility flips does localisation NEED?

The offline feasibility probe found certainty 0 on both bands with SOUND constraint
rules (truth retained 509/509). Diagnosed cause: only ~3 visibility flips per life,
so Q stays at ~97% of the box and r stays at [0.17, 6.74] instead of 1.0 -- a
bootstrap deadlock.

That probe ran on PASSIVE logs, so it measured the P arm only. docs/991 §5.2's
lower floor requires BOTH P and A below 0.05, so it is not yet evaluable. This
probe measures instead how much intervention localisation COSTS.

Two arms, and the distinction matters:
  random flips  -- a LOWER bound on the cost of optimal intervention. It cannot
                   close the route on its own, however bad the numbers look.
  greedy flips  -- docs/991 §4's actual pre-registered rule: among candidate
                   positions, take the one that eliminates the MOST feasible
                   cells. This is the arm the pre-registration named.

ORACLE PROBE, clearly labelled: true positions and the true sensor radius are used
HERE ONLY, to generate flips and to score localisation. They are never fed to the
tracker's decision path. This is the project's "有空间" oracle check, not a result.

Neither arm is a proof of impossibility: greedy-with-12-candidates is itself only
one heuristic, not the optimum. What they bound is the price, and the price is
compared against a 100-step life's flip budget.
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.episode import make_world  # noqa: E402

H = 0.25
BOX = 24.0
R_TRUE = 4.0          # oracle: used only to generate flips
R_INT_TRUE = 1.0      # oracle: used only to generate bites and to score
TOL = 1e-9
MAX_FLIPS = 200
N_TRIALS = 40
SEED = 2195100        # docs/991 §5.4 probe band, registration placeholder


def grid():
    n = int(round(BOX / H))
    ax = (np.arange(n) + 0.5) * H
    gx, gy = np.meshgrid(ax, ax, indexing="ij")
    return n, gx.ravel(), gy.ravel()


def halfplane(q_mask, gx, gy, p1, p2, inflate=0.0):
    """|p1-q| < |p2-q|  <=>  (p2-p1).q < (|p2|^2-|p1|^2)/2.

    inflate is the soundness margin for grid discretisation: a cell of side h
    stands for every q within h/2 of its centre, so the centre may sit on the
    wrong side of a constraint the true q satisfies. Projecting that box onto the
    normal a gives |a|_1 * h/2. Without it, aggressive cuts clip the true cell.
    """
    ax, ay = p2[0] - p1[0], p2[1] - p1[1]
    rhs = (p2[0] ** 2 + p2[1] ** 2 - p1[0] ** 2 - p1[1] ** 2) / 2.0
    return q_mask & ((ax * gx + ay * gy) < rhs + inflate * (abs(ax) + abs(ay)) - TOL)


def cell_inflate():
    return H / 2.0


def margin(q, p1, p2):
    """How far inside the half-plane the TRUE q sits. Small margin => a cell
    centre h/2 away can fall outside it."""
    return (math.dist(p2, q) ** 2 - math.dist(p1, q) ** 2) / 2.0


def make_flip(rng, q):
    """An adjacent-step visibility flip: p1 sees q, p2 = p1 + unit step does not."""
    for _ in range(200):
        th = rng.uniform(0, 2 * math.pi)
        d1 = rng.uniform(0.0, R_TRUE)
        p1 = (q[0] + d1 * math.cos(th), q[1] + d1 * math.sin(th))
        if not (0 <= p1[0] <= BOX and 0 <= p1[1] <= BOX):
            continue
        ph = rng.uniform(0, 2 * math.pi)
        p2 = (p1[0] + math.cos(ph), p1[1] + math.sin(ph))
        if not (0 <= p2[0] <= BOX and 0 <= p2[1] <= BOX):
            continue
        if math.hypot(p2[0] - q[0], p2[1] - q[1]) > R_TRUE:
            return p1, p2
    return None


def true_cell(q, n):
    ix = min(n - 1, max(0, int(q[0] / H)))
    iy = min(n - 1, max(0, int(q[1] / H)))
    return ix * n + iy


def run_trial(rng, q, n, gx, gy, inflate=0.0):
    Q = np.ones(n * n, dtype=bool)
    tc = true_cell(q, n)
    curve = {}
    r_lo, r_hi = 0.0, float("inf")
    targets = (256, 64, 16, 4)
    hit_at = {t: None for t in targets}
    flips = 0
    lost_at, lost_margin = None, None
    for k in range(1, MAX_FLIPS + 1):
        f = make_flip(rng, q)
        if f is None:
            break
        Q = halfplane(Q, gx, gy, f[0], f[1], inflate)
        flips = k
        if lost_at is None and not Q[tc]:
            lost_at, lost_margin = k, margin(q, f[0], f[1])
        s = int(Q.sum())
        for t in targets:
            if hit_at[t] is None and s <= t:
                hit_at[t] = k
        if k in (1, 2, 3, 5, 10, 20, 40, 80, 160, 200):
            curve[k] = s
        if not Q.any():
            break
        # Once localised, a bite at a known position starts to pin r.
        # Bite inside r: raises r.lo. Miss outside r: lowers r.hi.
        if s <= 64:
            th = rng.uniform(0, 2 * math.pi)
            db = rng.uniform(0, R_INT_TRUE)
            p = (q[0] + db * math.cos(th), q[1] + db * math.sin(th))
            dd = np.hypot(gx - p[0], gy - p[1])
            if Q.any():
                r_lo = max(r_lo, float(dd[Q].min()))
            th = rng.uniform(0, 2 * math.pi)
            db = rng.uniform(R_INT_TRUE + 0.05, R_INT_TRUE + 1.5)
            p = (q[0] + db * math.cos(th), q[1] + db * math.sin(th))
            dd = np.hypot(gx - p[0], gy - p[1])
            if Q.any():
                r_hi = min(r_hi, float(dd[Q].max()))
                Q = Q & (dd > r_lo - TOL)
    return {
        "flips_used": flips, "final_Q": int(Q.sum()), "curve": curve,
        "flips_to_reach": hit_at, "r_bracket": [r_lo, r_hi if math.isfinite(r_hi) else "inf"],
        "r_width": (r_hi - r_lo) if math.isfinite(r_hi) else "inf",
        "r_contains_truth": r_lo - TOL <= R_INT_TRUE <= (r_hi + TOL),
        "truth_retained": bool(Q[tc]),
        "truth_lost_at_flip": lost_at, "truth_lost_margin": lost_margin,
    }


def run_greedy_trial(rng, q, n, gx, gy, inflate=0.0, n_cand=12, max_flips=120):
    """docs/991 §4's pre-registered intervention rule: pick the flip that
    eliminates the MOST feasible cells. Random flips are only a lower bound for
    this, so the random arm alone cannot close the route.
    """
    Q = np.ones(n * n, dtype=bool)
    tc = true_cell(q, n)
    targets = (256, 64, 16, 4)
    hit_at = {t: None for t in targets}
    curve = {}
    flips = 0
    lost_at, lost_margin = None, None
    for k in range(1, max_flips + 1):
        best, best_size, best_f = None, None, None
        for _ in range(n_cand):
            f = make_flip(rng, q)
            if f is None:
                continue
            Q2 = halfplane(Q, gx, gy, f[0], f[1], inflate)
            s = int(Q2.sum())
            if best_size is None or s < best_size:
                best, best_size, best_f = Q2, s, f
        if best is None:
            break
        Q = best
        flips = k
        if lost_at is None and not Q[tc]:
            lost_at, lost_margin = k, margin(q, best_f[0], best_f[1])
        s = int(Q.sum())
        for t in targets:
            if hit_at[t] is None and s <= t:
                hit_at[t] = k
        if k in (1, 2, 3, 5, 10, 20, 40, 80, 120):
            curve[k] = s
        if not Q.any():
            break
    return {"flips_used": flips, "final_Q": int(Q.sum()), "curve": curve,
            "flips_to_reach": hit_at, "truth_retained": bool(Q[tc]),
            "truth_lost_at_flip": lost_at, "truth_lost_margin": lost_margin}


def run_greedy_geometry_trial(rng, q, n, gx, gy, inflate, n_cand=12, max_flips=120):
    """Necessary condition for an 'in' decision, with r ORACLE-PINNED at truth.

    classify() calls a resource certainly-in only when every feasible point is
    within r.lo, widened by the cell radius. So an 'in' decision is geometrically
    possible at all only if some standing position p has
        max_{q in Q} |p-q| + cr <= r.
    Giving r its true value is the most favourable case imaginable; if even that
    cannot be satisfied within a life's flip budget, no policy can. This is a
    LOWER bound on the A arm's cost, not a measurement of any agent.
    """
    cr = H * math.sqrt(2.0) / 2.0
    Q = np.ones(n * n, dtype=bool)
    tc = true_cell(q, n)
    first_in = None
    curve = {}
    flips = 0
    for k in range(1, max_flips + 1):
        best, best_size = None, None
        for _ in range(n_cand):
            f = make_flip(rng, q)
            if f is None:
                continue
            Q2 = halfplane(Q, gx, gy, f[0], f[1], inflate)
            s = int(Q2.sum())
            if best_size is None or s < best_size:
                best, best_size = Q2, s
        if best is None:
            break
        Q = best
        flips = k
        if not Q.any():
            break
        qx, qy = gx[Q], gy[Q]
        # Cheap SOUND skip: the Chebyshev radius is at least half of Q's largest
        # bounding-box side, so if that already exceeds r - cr no standing point
        # can make every feasible point in range. Avoids an O(|Q|^2) matrix on
        # the early flips where Q still covers most of the box.
        span = max(float(qx.max() - qx.min()), float(qy.max() - qy.min()))
        if span / 2.0 + cr > R_INT_TRUE + TOL:
            if k in (1, 5, 10, 15, 20, 30, 50, 75, 100, 120):
                curve[k] = {"Q": int(Q.sum()), "cheb_radius_lb": span / 2.0,
                            "in_possible": False}
            continue
        # The Chebyshev centre lies in Q's convex hull, so searching every grid
        # point in Q's bounding box (one cell of slack) is exact up to grid
        # resolution -- restricting to Q's own centres would overstate the
        # radius and inflate the flip count.
        x0, x1 = float(qx.min()) - H, float(qx.max()) + H
        y0, y1 = float(qy.min()) - H, float(qy.max()) + H
        cand = (gx >= x0) & (gx <= x1) & (gy >= y0) & (gy <= y1)
        px, py = gx[cand], gy[cand]
        dmax = np.sqrt((px[:, None] - qx[None, :]) ** 2
                       + (py[:, None] - qy[None, :]) ** 2).max(axis=1)
        cheb = float(dmax.min())
        if k in (1, 5, 10, 15, 20, 30, 50, 75, 100, 120):
            curve[k] = {"Q": int(Q.sum()), "cheb_radius": cheb,
                        "in_possible": cheb + cr <= R_INT_TRUE + TOL}
        if first_in is None and cheb + cr <= R_INT_TRUE + TOL:
            first_in = k
    return {"flips_used": flips, "final_Q": int(Q.sum()),
            "first_flip_in_decision_possible": first_in,
            "curve": curve, "truth_retained": bool(Q[tc]),
            "cell_radius": cr, "r_oracle_pinned_at": R_INT_TRUE}


def summarise(rows):
    def med(key):
        vals = [t[key] for t in rows if isinstance(t[key], (int, float))]
        return float(np.median(vals)) if vals else None

    reach = {}
    for t in (256, 64, 16, 4):
        vals = [tr["flips_to_reach"][t] for tr in rows
                if tr["flips_to_reach"][t] is not None]
        reach[str(t)] = {"n_reached": len(vals), "n_trials": len(rows),
                         "median_flips": float(np.median(vals)) if vals else None,
                         "max_flips": max(vals) if vals else None}
    lost = [t for t in rows if not t["truth_retained"]]
    out = {
        "median_final_Q": med("final_Q"),
        "flips_to_reach_Q": reach,
        "n_truth_retained": len(rows) - len(lost),
        "n_truth_lost": len(lost),
        "truth_lost_detail": [
            {"flip": t["truth_lost_at_flip"], "margin": t["truth_lost_margin"]}
            for t in lost],
    }
    if "r_width" in rows[0]:
        rw = [t["r_width"] for t in rows if isinstance(t["r_width"], (int, float))]
        out["n_r_contains_truth"] = sum(t["r_contains_truth"] for t in rows)
        out["median_r_width"] = float(np.median(rw)) if rw else None
        out["n_r_width_finite"] = len(rw)
    return out


def main():
    n, gx, gy = grid()
    # real resource positions from the certified bands' world generator
    qs = []
    for seed in range(2193060, 2193060 + N_TRIALS):
        cfg = make_world(seed)
        if cfg.resources:
            r = cfg.resources[seed % len(cfg.resources)]
            qs.append((r.x, r.y))

    infl = cell_inflate()
    arms = {}
    for label, inflate in (("point", 0.0), ("sound", infl)):
        rng = random.Random(SEED)
        arms[f"random_{label}"] = [run_trial(rng, q, n, gx, gy, inflate) for q in qs]
        arms[f"greedy_{label}"] = [
            run_greedy_trial(random.Random(SEED + 1 + i), q, n, gx, gy, inflate)
            for i, q in enumerate(qs)]
    geom = [run_greedy_geometry_trial(random.Random(SEED + 1 + i), q, n, gx, gy, infl)
            for i, q in enumerate(qs)]

    summary = {k: summarise(v) for k, v in arms.items()}
    gfirst = [g["first_flip_in_decision_possible"] for g in geom
              if g["first_flip_in_decision_possible"] is not None]
    summary["greedy_sound_geometry"] = {
        "semantics": "r ORACLE-PINNED at its true value: the most favourable case "
                     "imaginable. Counts flips until an 'in' decision is even "
                     "geometrically possible. A LOWER bound on the A arm's cost.",
        "n_trials": len(geom),
        "n_reached_in_possible": len(gfirst),
        "median_flips_to_in_possible": float(np.median(gfirst)) if gfirst else None,
        "max_flips_to_in_possible": max(gfirst) if gfirst else None,
        "min_flips_to_in_possible": min(gfirst) if gfirst else None,
        "n_truth_retained": sum(g["truth_retained"] for g in geom),
        "median_final_Q": float(np.median([g["final_Q"] for g in geom])),
        "cell_radius": geom[0]["cell_radius"],
        "r_oracle_pinned_at": R_INT_TRUE,
    }
    cmp = {}
    for label in ("point", "sound"):
        rr = summary[f"random_{label}"]["flips_to_reach_Q"]
        gr = summary[f"greedy_{label}"]["flips_to_reach_Q"]
        cmp[label] = {
            str(t): {
                "random_median_flips": rr[str(t)]["median_flips"],
                "greedy_median_flips": gr[str(t)]["median_flips"],
                "random_n_reached": rr[str(t)]["n_reached"],
                "greedy_n_reached": gr[str(t)]["n_reached"],
                "speedup": (rr[str(t)]["median_flips"] / gr[str(t)]["median_flips"]
                            if rr[str(t)]["median_flips"] and gr[str(t)]["median_flips"]
                            else None),
            } for t in (256, 64, 16, 4)
        }

    report = {
        "probe": "docs/991 §5.3 flip-budget cost, random vs greedy, point vs sound grid "
                 "(ORACLE, not a result)",
        "oracle_use": "true q and true R used ONLY to generate flips/bites and to score; "
                      "never fed to the tracker's decision path",
        "arm_semantics": "random flips are a LOWER bound on optimal intervention cost; "
                         "greedy (max eliminated cells, 12 candidates) is docs/991 §4's "
                         "pre-registered rule and is itself a heuristic, not the optimum. "
                         "Neither arm proves impossibility.",
        "grid_variant_semantics": {
            "point": "cell centre treated as the position; NO discretisation margin",
            "sound": "half-plane inflated by |a|_1 * h/2 so a cell is kept whenever any "
                     "q inside it could satisfy the constraint",
            "inflate_value": infl,
        },
        "grid": {"h": H, "box": BOX, "cells": n * n},
        "n_trials": len(qs), "max_flips_random": MAX_FLIPS, "max_flips_greedy": 120,
        "n_candidates_greedy": 12,
        "arms": summary,
        "random_vs_greedy": cmp,
        "budget_context": {
            "passive_flips_per_life_measured": [133 / 40, 159 / 40],
            "probe_life_length_steps": 100,
            "note": "a flip costs ~2 steps (approach + cross), so a 100-step life "
                    "affords at most ~50 flips for ONE resource, realistically far fewer",
        },
        "trials": dict(arms, greedy_sound_geometry=geom),
    }
    print("=== ORACLE flip-budget cost (docs/991 §5.3)")
    print(f"   trials={len(qs)} grid={n*n} cells  sound inflate={infl}")
    for k, a in summary.items():
        print(f"  [{k}] median_final_Q={a['median_final_Q']} "
              f"truth_retained={a['n_truth_retained']}/{len(qs)}")
        for t, d in a.get("flips_to_reach_Q", {}).items():
            print(f"     Q<={t:>3}: reached {d['n_reached']}/{d['n_trials']}  "
                  f"median flips={d['median_flips']}  max={d['max_flips']}")
        if a.get("truth_lost_detail"):
            print(f"     LOST={a['n_truth_lost']} detail: {a['truth_lost_detail']}")
        if "median_flips_to_in_possible" in a:
            print(f"     r oracle-pinned at {a['r_oracle_pinned_at']}, cell radius "
                  f"{a['cell_radius']:.6f}")
            print(f"     'in' decision geometrically possible: "
                  f"{a['n_reached_in_possible']}/{a['n_trials']}  "
                  f"median flips={a['median_flips_to_in_possible']}  "
                  f"min={a['min_flips_to_in_possible']}  "
                  f"max={a['max_flips_to_in_possible']}")
    for label, c in cmp.items():
        print(f"  [random vs greedy / {label}]")
        for t, d in c.items():
            print(f"     Q<={t:>3}: {d['random_median_flips']} -> {d['greedy_median_flips']}"
                  f"  speedup={d['speedup']}")
    print(f"   passive flips/life measured: {report['budget_context']['passive_flips_per_life_measured']}")

    out = ROOT / "results/chain_v05_flip_budget_all_20261112.json"
    if out.exists():
        raise SystemExit(f"REFUSING to overwrite existing artifact {out.name}")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", out.name)


if __name__ == "__main__":
    main()