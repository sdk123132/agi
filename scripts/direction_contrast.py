"""docs/281: direction contrast - same alternating family, only the first step differs.

U_first starts at 1.0 and steps up; D_first starts at 1.6 and steps down. Everything
else (period 40, |delta| 0.6, bands, seeds, arms) is identical.

output: results/direction_contrast_20261108.json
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

FAMS = {"U_first": 1.0, "D_first": 1.6}
PERIOD = 40
BANDS = (973_680, 973_760)
N = 16
OTHER = {1.0: 1.6, 1.6: 1.0}


def traj_from(start, horizon=300):
    traj, changes, level = [], {}, start
    while len(traj) < horizon:
        traj.extend([level] * PERIOD)
        changes[f"t{len(changes) + 1}"] = len(traj) - 1
        level = OTHER[level]
    return traj[:horizon], changes


def one(task):
    fam, band, seed, arm = task
    from viability_agi.al48sel import al50_agent as P

    start = FAMS[fam]
    orig = P.truth_of

    def patched(f, b, s):
        return traj_from(start) if f == fam else orig(f, b, s)

    P.truth_of = patched
    try:
        rec = P.run_job({"arm": arm, "family": fam, "band": band, "seed": seed})
    finally:
        P.truth_of = orig

    plan, truth = rec.get("traj_plan") or [], rec.get("truth_traj") or []
    ch = rec.get("changes") or {}
    t1 = int(ch.get("t1") or PERIOD - 1)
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
    tasks = [(fam, band, band + i, arm) for fam in FAMS for band in BANDS
             for i in range(N) for arm in ("selector", "rls_nocap")]
    with Pool(6) as pool:
        rows = pool.map(one, tasks, chunksize=4)

    cells = {}
    for fam in FAMS:
        for band in BANDS:
            sel = sorted([r for r in rows if r["fam"] == fam and r["band"] == band
                          and r["arm"] == "selector"], key=lambda x: x["seed"])
            noc = sorted([r for r in rows if r["fam"] == fam and r["band"] == band
                          and r["arm"] == "rls_nocap"], key=lambda x: x["seed"])
            trg = sum(r["triggers"] for r in sel)
            pairs = [(a, b) for a, b in zip(sel, noc)
                     if a["rmse"] is not None and b["rmse"] is not None]
            imp = boot([b["rmse"] - a["rmse"] for a, b in pairs]) if pairs else None
            cells[f"{fam}|{band}"] = {"triggers_total": trg,
                                      "triggers_per_life": trg / max(1, len(sel)),
                                      "improvement_vs_nocap": imp}

    d1 = all(cells[f"D_first|{b}"]["triggers_per_life"]
             > cells[f"U_first|{b}"]["triggers_per_life"] for b in BANDS)
    d2 = any(cells[f"D_first|{b}"]["improvement_vs_nocap"] and
             cells[f"D_first|{b}"]["improvement_vs_nocap"]["ci"][0] > 0 for b in BANDS)
    payload = {"registry": "docs/281", "families": FAMS, "period": PERIOD,
               "bands": list(BANDS), "seeds": N, "lives": len(tasks),
               "cells": cells, "D1_direction_effect": d1, "D2_trigger_pays": d2,
               "H1_direction": bool(d1 and d2), "H2_start_locks_detector": bool(not d1)}
    out = ROOT / "results" / "direction_contrast_20261108.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in cells.items():
        imp = v["improvement_vs_nocap"]
        s = f"{imp['delta']:+.4f} {imp['ci']}" if imp else "n/a"
        print(f"{k:16s} trig/life={v['triggers_per_life']:.2f} imp={s}")
    print("D1", d1, "D2", d2, "H1", payload["H1_direction"], "H2", payload["H2_start_locks_detector"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
