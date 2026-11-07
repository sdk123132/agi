"""docs/285: how many lives actually fire, on the seeds where docs/258 saw the gain?

Runs selector on G1_step_up_big / G1_step_down_big at bands 973520 and 973600,
32 seeds each, and counts triggers per life. This turns 'sparse' from inference
into measurement.

output: results/trigger_census_20261108.json
"""
from __future__ import annotations

import json
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "scripts"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

FAMS = ("G1_step_up_big", "G1_step_down_big")
BANDS = (973_520, 973_600)
N = 32


def one(task):
    fam, band, seed = task
    from viability_agi.al48sel import al50_agent as P
    rec = P.run_job({"arm": "selector", "family": fam, "band": band, "seed": seed})
    det = rec.get("det_log") or []
    trig = [d for d in det if isinstance(d, dict) and d.get("trigger")]
    return {"family": fam, "band": band, "seed": seed, "steps": rec["steps"],
            "det": len(det), "triggers": len(trig),
            "first_t": (trig[0].get("t") if trig else None)}


def main() -> int:
    tasks = [(fam, band, band + i) for fam in FAMS for band in BANDS for i in range(N)]
    with Pool(6) as pool:
        rows = pool.map(one, tasks, chunksize=4)

    by_cell = {}
    for fam in FAMS:
        for band in BANDS:
            rs = [r for r in rows if r["family"] == fam and r["band"] == band]
            firing = [r for r in rs if r["triggers"] > 0]
            by_cell[f"{fam}|{band}"] = {
                "lives": len(rs),
                "lives_firing": len(firing),
                "fire_rate": len(firing) / max(1, len(rs)),
                "triggers_total": sum(r["triggers"] for r in rs),
                "first_t": [r["first_t"] for r in firing][:8],
            }

    payload = {"families": FAMS, "bands": list(BANDS), "seeds": N,
               "lives": len(rows), "by_cell": by_cell, "rows": rows}
    out = ROOT / "results" / "trigger_census_20261108.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in by_cell.items():
        print(f"{k:34s} firing={v['lives_firing']}/{v['lives']} "
              f"rate={v['fire_rate']:.2f} trig={v['triggers_total']} first_t={v['first_t']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
