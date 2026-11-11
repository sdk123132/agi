"""docs/848: which family has enough early mortality for IPW to mean anything?

200 lives per family, one fresh band, default arm.  Reports two numbers per family:
mortality before the 20-step checkpoint (`last` is None) and final mortality.

No effect is estimated here - this is a site selection, not a comparison.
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

FAMILIES = ["sparse_short5", "sparse_short6", "sense_long"]   # frozen order (docs/848)
BAND = 2150000
N = 200
OUT = os.path.join(ROOT, "results", "ipw_probe_20261120.json")


def main() -> int:
    t0 = time.time()
    workers = int(os.environ.get("AXIS_WORKERS", "6"))
    res_rows = []
    for fam in FAMILIES:
        seeds = list(range(N))
        rows = run_jobs([(fam, BAND, 0, s) for s in seeds], workers)
        rows = [r for r in rows if r["band"] == BAND]
        cells = [r["arms"]["cells"] for r in rows]
        died_final = sum(1 for c in cells if not c["alive"])
        # docs/848: `last` is the step-20 snapshot, not a death marker - a dead life still carries
        # anchor=20.  So this rig cannot say WHEN a life died; the only honest reading is that the
        # 20-step mortality is unmeasurable here, not that it is zero.
        anchors_dead = sorted({c["last"]["anchor"] for c in cells
                               if not c["alive"] and c.get("last")})
        death_time_available = bool(anchors_dead) and min(anchors_dead) < 20
        spawn = [c["spawn"] for c in cells if c.get("spawn") is not None]
        res_rows.append({
            "family": fam, "band": BAND, "lives": len(rows),
            "unique_seeds": len({r["seed"] for r in rows}),
            "deaths_final": died_final, "mortality_final": round(died_final / len(rows), 4),
            "anchors_of_dead": anchors_dead,
            "death_time_available": death_time_available,
            "mortality_20": (round(sum(1 for c in cells if c.get("last") is None) / len(rows), 4)
                             if death_time_available else None),
            "proxy_note": "last is the step-20 snapshot; dead lives still carry it, so the "
                          "zero obtained from `last is None` is an artifact, not a measurement",
            "spawn_mean": round(sum(spawn) / len(spawn), 4) if spawn else None,
        })

    p1 = all(r["lives"] == N and r["unique_seeds"] == N for r in res_rows)
    measurable = all(r["death_time_available"] for r in res_rows)
    best = max(res_rows, key=lambda r: r["mortality_final"])
    chosen = best["family"] if (measurable and (best["mortality_20"] or 0) >= 0.05) else None

    res = {
        "registry": "docs/848", "band": BAND, "lives_per_family": N,
        "families": res_rows, "p1_complete": bool(p1),
        "p2_measurable": bool(measurable),
        "rule": "pick max mortality_20; requires >= 0.05",
        "chosen_family": chosen,
        "predicted": "sparse_short5 highest, 8-15%; sense_long 1-3%",
        "lives_used": sum(r["lives"] for r in res_rows),
        "seconds": round(time.time() - t0, 1),
    }
    if not p1 or not measurable:
        res["verdict"] = "ipw_probe_broken"
    elif chosen:
        res["verdict"] = "ipw_probe_family_chosen"
    else:
        res["verdict"] = "ipw_probe_no_family_above_5pct"
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in res_rows:
        print("  %-14s lives %d | 20-step %s | final %.4f (%d) | spawn %.3f | death-time %s"
              % (r["family"], r["lives"],
                 "n/a" if r["mortality_20"] is None else "%.4f" % r["mortality_20"],
                 r["mortality_final"], r["deaths_final"], r["spawn_mean"] or 0,
                 r["death_time_available"]))
    print("chosen", chosen, "| verdict", res["verdict"], "|", res["seconds"], "s")
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
