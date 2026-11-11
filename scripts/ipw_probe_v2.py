"""docs/852: the same three-family probe as docs/848, now with the death_step field that
docs/850 added - so early mortality is measured instead of inferred from a broken proxy.

Zero-drift check: the final death counts must match docs/848's stored numbers (36/22/19).
"""
from __future__ import annotations

import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.causal_scm_brier_run import run_jobs  # noqa: E402
from death_step_contract import died_before, validate  # noqa: E402

FAMILIES = ["sparse_short5", "sparse_short6", "sense_long"]   # same order as docs/848
BAND = 2150000
N = 200
PREV = os.path.join(ROOT, "results", "ipw_probe_20261120.json")
OUT = os.path.join(ROOT, "results", "ipw_probe_v2_20261120.json")


def main() -> int:
    t0 = time.time()
    prev = {r["family"]: r for r in json.load(open(PREV, encoding="utf-8"))["families"]}
    workers = int(os.environ.get("AXIS_WORKERS", "6"))

    rows_out = []
    for fam in FAMILIES:
        rows = run_jobs([(fam, BAND, 0, s) for s in range(N)], workers)
        cells = [r["arms"]["cells"] for r in rows]
        invalid = sum(1 for c in cells if validate(c))
        dead = sum(1 for c in cells if not c["alive"])
        before20 = sum(1 for c in cells if died_before(c, 20))
        ds = [c["death_step"] for c in cells if c["death_step"] is not None]
        spawn = round(sum(c["spawn"] for c in cells) / len(cells), 4)
        rows_out.append({
            "family": fam, "band": BAND, "lives": len(rows),
            "unique_seeds": len({r["seed"] for r in rows}), "invalid": invalid,
            "deaths_final": dead, "deaths_final_848": prev[fam]["deaths_final"],
            "mortality_final": round(dead / len(rows), 4),
            "deaths_before_20": before20, "mortality_20": round(before20 / len(rows), 4),
            "death_step_min": ds and min(ds) or None, "death_step_max": ds and max(ds) or None,
            "spawn_mean": spawn, "spawn_mean_848": prev[fam]["spawn_mean"],
        })

    q1 = all(r["lives"] == N and r["unique_seeds"] == N and r["invalid"] == 0 for r in rows_out)
    q2 = all(r["mortality_20"] is not None for r in rows_out)
    q3 = all(r["deaths_final"] == r["deaths_final_848"] and r["spawn_mean"] == r["spawn_mean_848"]
             for r in rows_out)
    best = max(rows_out, key=lambda r: r["mortality_20"])
    chosen = best["family"] if best["mortality_20"] >= 0.05 else None

    res = {
        "registry": "docs/852", "band": BAND, "lives_per_family": N,
        "families": rows_out, "q1_complete": bool(q1), "q2_measured": bool(q2),
        "q3_zero_drift_vs_848": bool(q3), "rule": "max mortality_20, needs >= 0.05",
        "chosen_family": chosen,
        "predicted": "all three near zero; expect ipw_no_landing_spot",
        "lives_used": sum(r["lives"] for r in rows_out),
        "seconds": round(time.time() - t0, 1),
    }
    if not (q1 and q2):
        res["verdict"] = "ipw_probe_broken"
    elif not q3:
        res["verdict"] = "ipw_probe_drift"
    elif chosen:
        res["verdict"] = "ipw_family_chosen"
    else:
        res["verdict"] = "ipw_no_landing_spot"
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in rows_out:
        print("  %-14s lives %d | 20-step %.4f (%d) | final %.4f (%d vs %d) | death_step %s-%s | spawn %.4f"
              % (r["family"], r["lives"], r["mortality_20"], r["deaths_before_20"],
                 r["mortality_final"], r["deaths_final"], r["deaths_final_848"],
                 r["death_step_min"], r["death_step_max"], r["spawn_mean"]))
    print("chosen", chosen, "| verdict", res["verdict"], "|", res["seconds"], "s")
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
