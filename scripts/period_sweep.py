"""docs/279: does the change period gate the selector's trigger?

Three alternating families (period 20 / 80 / 160, |delta|=0.6 fixed), two bands,
16 seeds. Counts det_log triggers per life and measures RMSE vs rls_nocap.

output: results/period_sweep_20261108.json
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

PERIODS = {"P20": 20, "P80": 80, "P160": 160}
BANDS = (973_680, 973_760)
N = 16
LOW, HIGH = 1.0, 1.6


def traj_for(period, horizon=300):
    traj, changes, level = [], {}, LOW
    while len(traj) < horizon:
        traj.extend([level] * period)
        changes[f"t{len(changes) + 1}"] = len(traj) - 1
        level = HIGH if level == LOW else LOW
    return traj[:horizon], changes


def one(task):
    fam, band, seed, arm = task
    from viability_agi.al48sel import al50_agent as P

    period = PERIODS[fam]
    orig = P.truth_of

    def patched(family, b, s):
        return traj_for(period) if family == fam else orig(family, b, s)

    P.truth_of = patched
    try:
        rec = P.run_job({"arm": arm, "family": fam, "band": band, "seed": seed})
    finally:
        P.truth_of = orig

    plan, truth = rec.get("traj_plan") or [], rec.get("truth_traj") or []
    ch = rec.get("changes") or {}
    t1 = int(ch.get("t1") or period - 1)
    n = min(len(plan), len(truth))
    rmse = None
    if n > t1:
        seg = [(float(plan[i]) - float(truth[i])) ** 2 for i in range(t1, n)]
        rmse = math.sqrt(sum(seg) / len(seg))
    det = rec.get("det_log") or []
    trig = sum(1 for d in det if isinstance(d, dict) and d.get("trigger"))
    return {"fam": fam, "band": band, "seed": seed, "arm": arm,
            "rmse": rmse, "triggers": trig}


def boot(a):
    d = np.asarray(a, float)
    rng = np.random.RandomState(20261107)
    idx = rng.randint(0, len(d), size=(20000, len(d)))
    m = d[idx].mean(axis=1)
    return {"delta": float(d.mean()),
            "ci": [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]}


def main() -> int:
    tasks = [(fam, band, band + i, arm) for fam in PERIODS for band in BANDS
             for i in range(N) for arm in ("selector", "rls_nocap")]
    with Pool(6) as pool:
        rows = pool.map(one, tasks, chunksize=4)

    cells = {}
    for fam in PERIODS:
        for band in BANDS:
            sel = [r for r in rows if r["fam"] == fam and r["band"] == band and r["arm"] == "selector"]
            noc = [r for r in rows if r["fam"] == fam and r["band"] == band and r["arm"] == "rls_nocap"]
            trg = sum(r["triggers"] for r in sel)
            pairs = [(a, b) for a, b in zip(sorted(sel, key=lambda x: x["seed"]),
                                            sorted(noc, key=lambda x: x["seed"]))
                     if a["rmse"] is not None and b["rmse"] is not None]
            imp = boot([b["rmse"] - a["rmse"] for a, b in pairs]) if pairs else None
            cells[f"{fam}|{band}"] = {"lives": len(sel), "triggers_total": trg,
                                      "triggers_per_life": trg / max(1, len(sel)),
                                      "improvement_vs_nocap": imp}

    t1_ok = True
    for band in BANDS:
        seq = [cells[f"{fam}|{band}"]["triggers_per_life"] for fam in ("P20", "P80", "P160")]
        if not (seq[0] <= seq[1] <= seq[2]):
            t1_ok = False
    t2_ok = any(c["triggers_per_life"] > 0 for c in cells.values())
    best = max(cells.items(), key=lambda kv: kv[1]["triggers_per_life"])
    t3_ok = bool(best[1]["improvement_vs_nocap"] and
                 best[1]["improvement_vs_nocap"]["ci"][0] > 0)

    payload = {"registry": "docs/279", "periods": PERIODS, "bands": list(BANDS),
               "seeds": N, "lives": len(tasks), "cells": cells,
               "T1_monotone": t1_ok, "T2_threshold_exists": t2_ok,
               "best_cell": best[0], "T3_trigger_pays": t3_ok}
    out = ROOT / "results" / "period_sweep_20261108.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in cells.items():
        imp = v["improvement_vs_nocap"]
        s = f"{imp['delta']:+.4f} {imp['ci']}" if imp else "n/a"
        print(f"{k:14s} trig/life={v['triggers_per_life']:.2f} imp={s}")
    print("T1", t1_ok, "T2", t2_ok, "T3", t3_ok, "best", best[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
