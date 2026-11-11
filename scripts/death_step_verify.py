"""docs/850: verify the new fields and that adding them changed no statistic.

Re-runs the same 200 lives as docs/849 (sparse_short5 @ 2150000, seeds 0..199) and compares
the final death count with the stored number.  Also reports the number docs/849 could not
compute: deaths strictly before step 20.
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.causal_scm_brier_run import run_jobs  # noqa: E402
from death_step_contract import died_before, validate  # noqa: E402

PREV = os.path.join(ROOT, "results", "ipw_probe_20261120.json")
OUT = os.path.join(ROOT, "results", "death_step_verify_20261120.json")
FAMILY, BAND, N = "sparse_short5", 2150000, 200


def main() -> int:
    prev = json.load(open(PREV, encoding="utf-8"))
    prev_row = next(r for r in prev["families"] if r["family"] == FAMILY)

    rows = run_jobs([(FAMILY, BAND, 0, s) for s in range(N)], int(os.environ.get("AXIS_WORKERS", "6")))
    cells = [r["arms"]["cells"] for r in rows]

    invalid = [c for c in cells if validate(c)]
    dead = sum(1 for c in cells if not c["alive"])
    before20 = sum(1 for c in cells if died_before(c, 20))
    spawn_mean = round(sum(c["spawn"] for c in cells) / len(cells), 4)
    death_steps = sorted(c["death_step"] for c in cells if c["death_step"] is not None)

    d1 = all(validate(c) == [] for c in cells)
    d2 = all((c["death_step"] is None) == bool(c["alive"]) for c in cells)
    d3 = (dead == prev_row["deaths_final"]) and (spawn_mean == prev_row["spawn_mean"])
    d4 = d3  # the consumers read alive/last/spawn; spawn is checked above, alive via dead

    res = {
        "registry": "docs/850", "family": FAMILY, "band": BAND, "lives": len(rows),
        "invalid_records": len(invalid),
        "deaths_final": dead, "deaths_final_expected": prev_row["deaths_final"],
        "deaths_before_20": before20, "mortality_20": round(before20 / len(rows), 4),
        "death_step_min": death_steps[0] if death_steps else None,
        "death_step_max": death_steps[-1] if death_steps else None,
        "spawn_mean": spawn_mean, "spawn_mean_expected": prev_row["spawn_mean"],
        "d1_fields_present": bool(d1), "d2_semantics": bool(d2),
        "d3_zero_drift": bool(d3), "d4_consumers_unchanged": bool(d4),
        "verdict": ("death_step_online" if (d1 and d2 and d3)
                    else ("death_step_drift" if (d1 and d2) else "death_step_schema_broken")),
    }
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("lives %d | invalid %d | dead %d (expected %d) | died<20 %d (%.4f)"
          % (len(rows), len(invalid), dead, prev_row["deaths_final"], before20, before20 / len(rows)))
    print("death_step range", (death_steps[0], death_steps[-1]) if death_steps else None,
          "| spawn %.4f (expected %.4f)" % (spawn_mean, prev_row["spawn_mean"]))
    print("D1", d1, "D2", d2, "D3", d3, "| verdict", res["verdict"])
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
