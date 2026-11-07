"""docs/276: mixed-direction family (alternating 1.0 / 1.6 every 40 steps).

Reuses the ported al48sel package with the arm code untouched; only `truth_of` is
overridden locally to inject the new family. Measures selector vs nocap and vs v2
on RMSE over [t1, death).

output: results/mixed_dir_selector_20261108.json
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

FAMILY = "M1_alternating"
BANDS = {"registered": 973_680, "independent": 973_760}
N = 32
PERIOD = 40
LOW, HIGH = 1.0, 1.6


def mixed_traj(horizon=300):
    traj, changes, t = [], {}, 0
    level = LOW
    while len(traj) < horizon:
        traj.extend([level] * PERIOD)
        t += PERIOD
        changes[f"t{len(changes) + 1}"] = t - 1
        level = HIGH if level == LOW else LOW
    return traj[:horizon], changes


def run(task):
    band, seed, arm = task
    from viability_agi.al48sel import al50_agent as P
    from viability_agi.environment import ViabilityEnv
    import algo_lab_harnessless as _  # noqa: F401  (placeholder, unused)

    return None


def _one(task):
    band, seed, arm = task
    from viability_agi.al48sel import al50_agent as P
    # inject the new family via a local override
    orig = P.truth_of

    def patched(family, b, s):
        if family == FAMILY:
            return mixed_traj()
        return orig(family, b, s)

    P.truth_of = patched
    try:
        rec = P.run_job({"arm": arm, "family": FAMILY, "band": band, "seed": seed})
    finally:
        P.truth_of = orig
    plan = rec.get("traj_plan") or []
    truth = rec.get("truth_traj") or []
    ch = rec.get("changes") or {}
    t1 = int(ch.get("t1") or PERIOD - 1)
    n = min(len(plan), len(truth))
    if n <= t1:
        return {"band": band, "seed": seed, "arm": arm, "rmse": None}
    seg = [(float(plan[i]) - float(truth[i])) ** 2 for i in range(t1, n)]
    return {"band": band, "seed": seed, "arm": arm,
            "rmse": math.sqrt(sum(seg) / len(seg))}


def paired(a, b, seed=20261107, n_boot=20000):
    d = np.asarray(a, float) - np.asarray(b, float)
    rng = np.random.RandomState(seed)
    idx = rng.randint(0, len(d), size=(n_boot, len(d)))
    m = d[idx].mean(axis=1)
    return {"delta": float(d.mean()),
            "ci": [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))],
            "n": int(len(d))}


def main() -> int:
    tasks = [(band, band + i, arm) for band in BANDS.values()
             for i in range(N) for arm in ("selector", "rls_nocap", "rls_restart_v2")]
    with Pool(6) as pool:
        rows = pool.map(_one, tasks, chunksize=4)

    cells = {}
    for band in BANDS.values():
        sel = {r["seed"]: r["rmse"] for r in rows if r["band"] == band and r["arm"] == "selector"}
        noc = {r["seed"]: r["rmse"] for r in rows if r["band"] == band and r["arm"] == "rls_nocap"}
        v2 = {r["seed"]: r["rmse"] for r in rows if r["band"] == band and r["arm"] == "rls_restart_v2"}
        seeds = sorted(s for s in sel if sel[s] is not None and noc.get(s) is not None
                       and v2.get(s) is not None)
        m1 = paired([noc[s] for s in seeds], [sel[s] for s in seeds])
        m2 = paired([v2[s] for s in seeds], [sel[s] for s in seeds])
        cells[str(band)] = {"n": len(seeds), "vs_nocap": m1, "vs_v2": m2,
                            "M1_pass": m1["ci"][0] > 0,
                            "M2_pass": m2["ci"][0] >= -0.05}

    payload = {"registry": "docs/276", "family": FAMILY,
               "design": {"bands": BANDS, "seeds": N, "arms": ["selector", "rls_nocap",
                                                              "rls_restart_v2"],
                          "lives": len(tasks), "period": PERIOD, "levels": [LOW, HIGH]},
               "cells": cells,
               "M1_all": all(c["M1_pass"] for c in cells.values()),
               "M2_all": all(c["M2_pass"] for c in cells.values())}
    out = ROOT / "results" / "mixed_dir_selector_20261108.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for b, c in cells.items():
        print(f"band {b}: n={c['n']} vs_nocap {c['vs_nocap']['delta']:+.4f} "
              f"CI{c['vs_nocap']['ci']} M1={c['M1_pass']} | vs_v2 {c['vs_v2']['delta']:+.4f} "
              f"CI{c['vs_v2']['ci']} M2={c['M2_pass']}")
    print("M1_all", payload["M1_all"], "M2_all", payload["M2_all"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
