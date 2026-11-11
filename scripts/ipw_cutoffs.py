"""docs/856: one probe, three pre-registered cutoffs, all reported.

Same families, band and seeds as docs/852.  Reports mortality at 20, 50 and 100 steps plus the
shape of the death-step distribution, and refuses to pick a cutoff - that would be fishing.
"""
from __future__ import annotations

import json
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.causal_scm_brier_run import run_jobs  # noqa: E402
from death_step_contract import died_before, validate  # noqa: E402

FAMILIES = ["sparse_short5", "sparse_short6", "sense_long"]
CUTOFFS = (20, 50, 100)          # frozen in docs/856; no others are tried
BAND, N = 2150000, 200
PREV = os.path.join(ROOT, "results", "ipw_probe_v2_20261120.json")
OUT = os.path.join(ROOT, "results", "ipw_cutoffs_20261120.json")


def main() -> int:
    t0 = time.time()
    prev = {r["family"]: r for r in json.load(open(PREV, encoding="utf-8"))["families"]}
    workers = int(os.environ.get("AXIS_WORKERS", "6"))

    rows = []
    for fam in FAMILIES:
        got = run_jobs([(fam, BAND, 0, s) for s in range(N)], workers)
        cells = [r["arms"]["cells"] for r in got]
        invalid = sum(1 for c in cells if validate(c))
        dead = sum(1 for c in cells if not c["alive"])
        mort = {str(c): round(sum(1 for x in cells if died_before(x, c)) / len(cells), 4)
                for c in CUTOFFS}
        ds = sorted(x["death_step"] for x in cells if x["death_step"] is not None)
        pct = {f"p{p}": (round(float(np.percentile(ds, p)), 1) if ds else None)
               for p in (10, 25, 50, 75, 90)}
        rows.append({
            "family": fam, "lives": len(got), "unique_seeds": len({r["seed"] for r in got}),
            "invalid": invalid, "deaths_final": dead,
            "deaths_final_852": prev[fam]["deaths_final"],
            "mortality": mort, "death_step_pct": pct,
            "spawn_mean": round(sum(c["spawn"] for c in cells) / len(cells), 4),
            "spawn_mean_852": prev[fam]["spawn_mean"],
        })

    f1 = all(r["lives"] == N and r["unique_seeds"] == N and r["invalid"] == 0 for r in rows)
    f2 = all(r["mortality"]["20"] <= r["mortality"]["50"] <= r["mortality"]["100"] for r in rows)
    f3 = all(r["deaths_final"] == r["deaths_final_852"] and r["spawn_mean"] == r["spawn_mean_852"]
             for r in rows)
    f5 = all(all(v is not None for v in r["death_step_pct"].values()) for r in rows)

    res = {
        "registry": "docs/856", "band": BAND, "lives_per_family": N, "cutoffs": list(CUTOFFS),
        "families": rows, "f1_complete": bool(f1), "f2_monotone": bool(f2),
        "f3_zero_drift_vs_852": bool(f3), "f5_percentiles": bool(f5),
        "rule": "report all three cutoffs; no cutoff is selected here",
        "predicted": "at20 all zero; at100 short5 10-15%, short6 5-10%, sense_long 0-5%",
        "lives_used": sum(r["lives"] for r in rows),
        "seconds": round(time.time() - t0, 1),
    }
    if not (f1 and f2 and f5):
        res["verdict"] = "cutoff_profile_broken"
    elif not f3:
        res["verdict"] = "cutoff_profile_drift"
    else:
        res["verdict"] = "cutoff_profile_reported"
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in rows:
        print("  %-14s @20 %.4f | @50 %.4f | @100 %.4f | final %.4f | p10-p90 %s"
              % (r["family"], r["mortality"]["20"], r["mortality"]["50"], r["mortality"]["100"],
                 r["deaths_final"] / r["lives"], r["death_step_pct"]))
    print("F1", f1, "F2", f2, "F3", f3, "F5", f5, "| verdict", res["verdict"], "|", res["seconds"], "s")
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
