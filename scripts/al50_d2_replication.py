"""docs/260: replicate AL50's D2 (selector vs rls_restart_v2 non-inferiority).

Paired improvement = RMSE(selector) - RMSE(v2), window [t1, death). Negative means
selector is worse. Non-inferior when CI lower bound >= -0.05.

output: results/al50_d2_replication_v2_20261107.json
"""
from __future__ import annotations

import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "scripts"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

FAMS = ("G1_step_up_big", "G1_step_down_big", "G2_wprior_down", "G2_wprior_up")
BANDS = {"registered": 973_680, "independent": 973_760}
N = 32


def rmse_win(rec):
    plan = rec.get("traj_plan") or []
    truth = rec.get("truth_traj") or []
    ch = rec.get("changes") or {}
    t1 = int(ch.get("t1") or 40)
    n = min(len(plan), len(truth))
    if n <= t1:
        return None
    seg = [(float(plan[t]) - float(truth[t])) ** 2 for t in range(t1, n)]
    return math.sqrt(sum(seg) / len(seg)) if seg else None


def job(t):
    band, fam, seed, arm = t
    from viability_agi.al48sel import al50_agent as P
    rec = P.run_job({"arm": arm, "family": fam, "band": band, "seed": seed})
    return {"band": band, "family": fam, "seed": seed, "arm": arm, "rmse": rmse_win(rec)}


def main() -> int:
    tasks = [(band, fam, band + i, arm)
             for band in BANDS.values() for fam in FAMS
             for i in range(N) for arm in ("selector", "rls_restart_v2")]
    with Pool(6) as pool:
        rows = pool.map(job, tasks, chunksize=4)

    cells = {}
    for band in BANDS.values():
        for fam in FAMS:
            sel = {r["seed"]: r["rmse"] for r in rows if r["band"] == band
                   and r["family"] == fam and r["arm"] == "selector"}
            v2 = {r["seed"]: r["rmse"] for r in rows if r["band"] == band
                  and r["family"] == fam and r["arm"] == "rls_restart_v2"}
            seeds = sorted(s for s in sel if s in v2 and sel[s] is not None and v2[s] is not None)
            if not seeds:
                cells[f"{fam}|{band}"] = {"n": 0, "verdict": "no-data"}
                continue
            d = np.array([v2[s] - sel[s] for s in seeds], float)
            rng = np.random.RandomState(20261107)
            idx = rng.randint(0, len(d), size=(20000, len(d)))
            m = d[idx].mean(axis=1)
            lo, hi = float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))
            if lo >= -0.05:
                verdict = "NON-INFERIOR"
            elif hi < -0.05:
                verdict = "FAIL"
            else:
                verdict = "INDETERMINATE"
            cells[f"{fam}|{band}"] = {"n": len(seeds), "improvement": float(d.mean()),
                                      "ci": [lo, hi], "verdict": verdict}

    fails = [k for k, v in cells.items() if v.get("verdict") == "FAIL"]
    payload = {
        "registry": "docs/260",
        "design": {"bands": BANDS, "families": list(FAMS), "seeds": N,
                   "arms": ["selector", "rls_restart_v2"], "lives": len(tasks),
                   "metric": "RMSE(v2)-RMSE(selector), negative = selector worse (AL50 convention)"},
        "cells": cells,
        "summary": {"fails": fails, "all_non_inferior": not fails},
    }
    out = ROOT / "results" / "al50_d2_replication_v2_20261107.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in cells.items():
        print(f"  {k:36s} n={v.get('n')} imp={v.get('improvement')} ci={v.get('ci')} {v.get('verdict')}")
    print("summary", payload["summary"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

