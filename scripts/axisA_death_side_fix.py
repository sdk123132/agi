"""docs/698 correction: the dist-per-meal difference was averaged over per-life ratios.

A life with one meal and a long walk has a huge ratio, so the mean of per-life ratios is not
the group's walking cost and came out at -1.23 while the totals say 0.605 against 0.636 (the
candidate walks MORE per meal).  Recomputing block by block as sum(dist)/sum(meals) removes
the small-denominator blowup.

reads:  results/axisA_death_side_20261119.json
writes: results/axisA_death_side_20261119_b.json
"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "results", "axisA_death_side_20261119.json")
DST = os.path.join(ROOT, "results", "axisA_death_side_20261119_b.json")
T23 = 2.011


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - T23 * se, 4), round(m + T23 * se, 4)],
            "mde": round(T23 * se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0)}


def main() -> int:
    if os.path.exists(DST):
        print("REFUSING to overwrite", DST)
        return 2
    d = json.load(open(SRC, encoding="utf-8"))
    rows = d["seed_rows"]
    blocks = sorted({r["block"] for r in rows})

    def ratio(arm, b):
        rs = [r for r in rows if r["block"] == b]
        dd = sum(float(r["dist_" + arm]) for r in rs)
        mm = sum(float(r["meals_" + arm]) for r in rs)
        return dd / mm if mm > 0 else None

    per = {}
    for arm in ("base", "cand"):
        per[arm] = {b: ratio(arm, b) for b in blocks}
    shared = [b for b in blocks
              if per["base"][b] is not None and per["cand"][b] is not None]
    s = stat([per["cand"][b] - per["base"][b] for b in shared])
    mean_ratio = {a: round(sum(v for v in per[a].values() if v is not None)
                           / len([v for v in per[a].values() if v is not None]), 4)
                  for a in per}

    # the ratio is REDUCED only if the interval sits below zero; here it does not
    h2 = bool(s["ci95"][1] < 0)
    h1 = d["h1_affordability"]
    verdict = ("h1_affordability" if h1[0] and h1[1] else
               "h1_half" if h1[0] or h1[1] else
               "h2_efficiency" if h2 else "neither")

    out = {"registry": "docs/698 (correction)", "source": os.path.basename(SRC),
           "dist_per_meal_block": {"base": mean_ratio["base"], "cand": mean_ratio["cand"],
                                   "delta": s, "blocks": len(shared)},
           "h1_affordability": h1, "h2_efficiency": h2, "verdict": verdict,
           "first_meal_step": d["first_meal_step"],
           "died_far_share": d["died_far_share"],
           "energy_at_death": d["energy_at_death"],
           "dist_to_food_at_death": d["dist_to_food_at_death"],
           "note": "ratio recomputed as block sum(dist)/sum(meals); the per-life mean of "
                   "ratios in the first pass was -1.23, an artefact of lives with one meal"}
    json.dump(out, open(DST, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("dist/meal block: base %.4f cand %.4f d %+.4f [%+.4f,%+.4f]"
          % (mean_ratio["base"], mean_ratio["cand"], s["mean"], s["ci95"][0], s["ci95"][1]))
    print("h1", h1, "h2", h2, "->", verdict)
    print("json", DST)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
