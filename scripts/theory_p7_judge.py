"""docs/795: judge P7 on the band pair that was fixed by position before anything was measured.

P7 was registered in docs/793 with three clauses keyed on the fit-band arm gap.  This script
reads that registration, reads the ladder run, picks the clause the measured gap falls into, and
records holds / refuted / grey.  It also reports, separately, whether the four points now
available are still monotone in the gap - because a threshold rule can survive while the trend
it was read off does not, and that distinction is the whole point of writing predictions down.

output: results/theory_p7_judgement_20261120.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(ROOT, "configs", "theory_P7_20261120.json")
RUN = os.path.join(ROOT, "results", "causal_scm_ladder_p7_20261120.json")
OUT = os.path.join(ROOT, "results", "theory_p7_judgement_20261120.json")


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    cfg = json.load(open(CFG, encoding="utf-8"))
    run = json.load(open(RUN, encoding="utf-8"))
    pred = cfg["prediction"]

    g = float(run["device"]["fit_gap"])
    v = run["ladder"]["L24"]
    delta, mde, units = float(v["mean"]), float(v["mde"]), int(v["n"])
    hi, lo, rng = pred["if_gap_ge"], pred["if_gap_le"], pred["delta_range"]

    if units != 144:
        verdict, clause, why = "p7_device_broken", None, f"units {units} != 144"
    elif g >= hi:
        clause = "high_gap"
        ok = (rng[0] <= delta <= rng[1]) and (delta >= mde)
        verdict = "p7_holds" if ok else "p7_refuted"
        why = (f"g={g:.6f} >= {hi}: delta {delta:+.6f} in [{rng[0]}, {rng[1]}] and "
               f">= MDE {mde:.6f} -> {ok}")
    elif g <= lo:
        clause = "low_gap"
        ok = delta < pred["delta_lt"]
        verdict = "p7_holds" if ok else "p7_refuted"
        why = f"g={g:.6f} <= {lo}: delta {delta:+.6f} < {pred['delta_lt']} -> {ok}"
    else:
        clause, verdict = "grey_zone", "p7_grey_zone"
        why = f"g={g:.6f} in ({lo}, {hi}): no prediction registered"

    points = [{"source": p["source"], "fit_gap": p["fit_gap"], "delta": p["delta"]}
              for p in cfg["prior_points"] if p["in_scope"]]
    points.append({"source": "docs/795", "fit_gap": round(g, 6), "delta": round(delta, 6)})
    ordered = sorted(points, key=lambda p: p["fit_gap"])
    monotone = all(ordered[i]["delta"] <= ordered[i + 1]["delta"]
                   for i in range(len(ordered) - 1))
    inversions = [{"lower_gap_point": ordered[i]["source"],
                   "lower_gap_delta": ordered[i]["delta"],
                   "higher_gap_point": ordered[i + 1]["source"],
                   "higher_gap_delta": ordered[i + 1]["delta"]}
                  for i in range(len(ordered) - 1)
                  if ordered[i]["delta"] > ordered[i + 1]["delta"]]

    out = {"registry": "docs/795", "theory_id": cfg["theory_id"], "clause": clause,
           "fit_gap": round(g, 6), "test_gap": round(float(run["device"]["test_gap"]), 6),
           "delta": round(delta, 6), "mde": round(mde, 6), "units": units,
           "verdict": verdict, "why": why,
           "points_sorted_by_gap": ordered, "monotone_in_gap": monotone,
           "inversions": inversions,
           "reading": "the threshold rule is judged as written; monotonicity is reported "
                      "separately because a rule can hold while the trend it came from does not",
           "prior_status": "pending -> " + ("holds" if verdict == "p7_holds" else verdict)}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("g %.6f | delta %+.6f [%+.6f,%+.6f] mde %.6f | clause %s"
          % (g, delta, v["ci95"][0], v["ci95"][1], mde, clause))
    print("why", why)
    print("points by gap", [(p["source"], p["fit_gap"], p["delta"]) for p in ordered])
    print("monotone", monotone, "| inversions", len(inversions))
    print("verdict", verdict)
    print("json", OUT)
    return 0 if verdict != "p7_device_broken" else 1


if __name__ == "__main__":
    raise SystemExit(main())
