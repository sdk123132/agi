"""docs/257: AL50 bifurcation replication on mainline bands.

Parity first (lab al50 module vs ported copy), then the D1 criterion: paired
improvement RMSE(nocap) - RMSE(selector) over [t1, min(death,300)), bootstrap
20000 / RandomState(20261107), per cell; PASS = >=1 WIN and 0 LOSS.

output: results/al50_replication_20261107.json
"""
from __future__ import annotations

import importlib.util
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
BANDS = {"registered": 973_520, "independent": 973_600}
N = 32


def _lab():
    if "lab_al50" in sys.modules:
        return sys.modules["lab_al50"]
    p = ROOT / "algo_lab" / "algorithms" / "al50_bifurcation" / "al50_agent.py"
    spec = importlib.util.spec_from_file_location("lab_al50", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["lab_al50"] = mod
    spec.loader.exec_module(mod)
    return mod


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
    j = {"arm": arm, "family": fam, "band": band, "seed": seed}
    lab_rec = _lab().run_job(j)
    from viability_agi.al48sel import al50_agent as P
    port_rec = P.run_job(j)
    key = ("steps", "survived", "traj_plan", "traj_move")
    same = all(lab_rec.get(k) == port_rec.get(k) for k in key)
    return {"band": band, "family": fam, "seed": seed, "arm": arm,
            "parity": same, "rmse": rmse_win(port_rec)}


def main() -> int:
    tasks = [(band, fam, band + i, arm)
             for band in BANDS.values() for fam in FAMS
             for i in range(N) for arm in ("selector", "rls_nocap")]
    with Pool(6) as pool:
        rows = pool.map(job, tasks, chunksize=4)

    parity_ok = sum(1 for r in rows if r["parity"])
    cells = {}
    for band in BANDS.values():
        for fam in FAMS:
            sel = {r["seed"]: r["rmse"] for r in rows if r["band"] == band
                   and r["family"] == fam and r["arm"] == "selector"}
            noc = {r["seed"]: r["rmse"] for r in rows if r["band"] == band
                   and r["family"] == fam and r["arm"] == "rls_nocap"}
            seeds = sorted(s for s in sel if s in noc and sel[s] is not None
                           and noc[s] is not None)
            if not seeds:
                cells[f"{fam}|{band}"] = {"n": 0, "verdict": "no-data"}
                continue
            d = np.array([noc[s] - sel[s] for s in seeds], float)
            rng = np.random.RandomState(20261107)
            idx = rng.randint(0, len(d), size=(20000, len(d)))
            m = d[idx].mean(axis=1)
            lo, hi = float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))
            point = float(d.mean())
            if lo > 0:
                verdict = "WIN"
            elif hi < 0:
                verdict = "LOSS"
            elif point == 0.0 and lo == 0.0 and hi == 0.0:
                verdict = "NO-VALUE"
            else:
                verdict = "INDETERMINATE"
            cells[f"{fam}|{band}"] = {"n": len(seeds), "improvement": point,
                                      "ci": [lo, hi], "verdict": verdict}

    wins = sum(1 for c in cells.values() if c.get("verdict") == "WIN")
    losses = sum(1 for c in cells.values() if c.get("verdict") == "LOSS")
    payload = {
        "registry": "docs/257",
        "design": {"bands": BANDS, "families": list(FAMS), "seeds": N,
                   "arms": ["selector", "rls_nocap"], "lives": len(tasks) * 2},
        "parity": {"identical": parity_ok, "total": len(rows),
                   "all": parity_ok == len(rows)},
        "cells": cells,
        "summary": {"wins": wins, "losses": losses,
                    "pass": wins >= 1 and losses == 0},
    }
    out = ROOT / "results" / "al50_replication_20261107.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("parity", parity_ok, "/", len(rows))
    for k, v in cells.items():
        print(f"  {k:34s} n={v.get('n')} imp={v.get('improvement')} ci={v.get('ci')} "
              f"{v.get('verdict')}")
    print("summary", payload["summary"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

