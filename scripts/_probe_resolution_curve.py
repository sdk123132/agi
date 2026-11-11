"""docs/872: the probe resolution curve - a pure re-analysis of the certified P3 pair.

The 0.195 known effect lives in 400 deterministic lives (sparse_8 @2155000, arms
cells / value).  Sweeping sample size therefore means subsampling those lives:
no new band, no new arm, no new world.  The full-sample point must reproduce the
stored 867 P3 delta and CI to the digit before anything else counts.

levels   n in {25, 50, 100, 150, 200}; at n=200 the no-replacement subsample is
         the whole sample, so that point is exact rather than sampled.
subsample B=400 per level, rng = default_rng(20261112 + n)
bootstrap 10000 resamples per subsample, rng = default_rng(20261121 + b)
power(n) = share of subsamples whose 95% CI excludes zero
n_star   = smallest n with power >= 0.95

verdicts: device_invalid (anchor mismatch) / non_monotone (P2) /
          calibration_ok (n* in [40,80]) / calibration_pessimistic (n* > 120)
output  : results/rsi_probe_resolution_curve_20261112.json
usage   : python scripts/_probe_resolution_curve.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.causal_scm_ablate_run import run_life_in  # noqa: E402

FAMILY = "sparse_8"
BAND = 2155000
SEEDS = 200
ARMS = {"cells": {"frontier_pick": "cells"}, "value": {}}
LEVELS = [25, 50, 100, 150, 200]
B_SUB = 400
BOOT = 10000
STORED_MEAN = 0.195
STORED_CI = [0.105, 0.285]


def run_arm(seed: int, arm: str) -> dict:
    r = run_life_in(FAMILY, seed, ARMS[arm])
    return {"seed": seed, "arm": arm, "alive": int(r["alive"]),
            "steps": r["steps"], "death_step": r["death_step"],
            "spawn": round(r["spawn"], 9)}


def boot_ci(diffs: np.ndarray, rng: np.random.Generator) -> list[float]:
    n = len(diffs)
    idx = rng.integers(0, n, size=(BOOT, n))
    m = diffs[idx].mean(axis=1)
    return [round(float(np.percentile(m, 2.5)), 4),
            round(float(np.percentile(m, 97.5)), 4)]


def one_subsample(job) -> dict:
    n, b, da, db = job
    # the seed must include b: seeding by n alone made every "subsample" at a level the
    # SAME subset (only the bootstrap draw varied), which showed up as a 0/1 power shape
    rng = np.random.default_rng([20261112, n, b])
    idx = rng.choice(SEEDS, size=n, replace=False)
    diffs = da[idx] - db[idx]
    brng = np.random.default_rng([20261121, n, b])
    ci = boot_ci(diffs, brng)
    excl = bool(ci[0] > 0 or ci[1] < 0)
    return {"n": n, "b": b, "mean": round(float(diffs.mean()), 4),
            "ci95": ci, "excludes_zero": excl}


def main() -> int:
    t0 = time.time()
    # first attempt ran the lives at raw seeds 0-199 (BAND never entered the seed, the
    # docs/865 _b2 defect in miniature) and the pre-registered G1 anchor caught it; that
    # void output stays on disk, this rerun writes the _b file.
    out_path = os.path.join(ROOT, "results", "rsi_probe_resolution_curve_20261112_f.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2

    with Pool(6) as pool:
        rows = pool.starmap(run_arm, [(BAND + s, "cells") for s in range(SEEDS)]
                            + [(BAND + s, "value") for s in range(SEEDS)])
    cells = {r["seed"]: r for r in rows if r["arm"] == "cells"}
    value = {r["seed"]: r for r in rows if r["arm"] == "value"}
    da = np.array([cells[BAND + s]["alive"] for s in range(SEEDS)])
    db = np.array([value[BAND + s]["alive"] for s in range(SEEDS)])

    full_mean = round(float((da - db).mean()), 4)
    full_ci = boot_ci(da - db, np.random.default_rng(20261121))
    # docs/872 §6 amendment: the mean is a deterministic quantity and must match to the
    # digit; the stored CI endpoints depend on the certify script's full draw order, so a
    # fresh-rng bootstrap is a Monte-Carlo quantity judged at the repo's +-0.005 tolerance.
    g1 = bool(full_mean == STORED_MEAN
              and all(abs(x - y) <= 0.005 + 1e-9 for x, y in zip(full_ci, STORED_CI)))
    if not g1:
        out = {"registry": "docs/872", "verdict": "device_invalid",
               "full_sample": {"mean": full_mean, "ci95": full_ci,
                               "stored_mean": STORED_MEAN, "stored_ci95": STORED_CI},
               "seconds": round(time.time() - t0, 1)}
        json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("G1 FAIL: full sample %+0.4f %s vs stored %+0.4f %s"
              % (full_mean, full_ci, STORED_MEAN, STORED_CI))
        return 0

    jobs = [(n, b, da, db) for n in LEVELS for b in range(B_SUB)]
    with Pool(6) as pool:
        sub = pool.map(one_subsample, jobs, chunksize=8)

    curve = {}
    for n in LEVELS:
        rows_n = [r for r in sub if r["n"] == n]
        power = round(sum(r["excludes_zero"] for r in rows_n) / len(rows_n), 4)
        pos = round(sum(1 for r in rows_n if r["ci95"][0] > 0) / len(rows_n), 4)
        curve[n] = {"power": power, "positive_share": pos,
                    "mean_of_means": round(float(np.mean([r["mean"] for r in rows_n])), 4)}
    n_star = min((n for n in LEVELS if curve[n]["power"] >= 0.95), default=None)

    non_monotone = False
    seq = [curve[n]["power"] for n in LEVELS]
    for i in range(len(seq) - 1):
        if seq[i + 1] < seq[i] - 0.025:
            non_monotone = True

    if n_star is None:
        verdict = "calibration_pessimistic"
    elif n_star > 120:
        verdict = "calibration_pessimistic"
    elif 40 <= n_star <= 80:
        verdict = "calibration_ok"
    else:
        verdict = "calibration_offexpectation"
    if non_monotone:
        verdict += "+non_monotone"

    out = {"registry": "docs/872", "verdict": verdict,
           "band": BAND, "family": FAMILY, "arms": list(ARMS),
           "levels": LEVELS, "b_subsamples": B_SUB, "boot": BOOT,
           "rng_subsample": "[20261112,n,b]", "rng_bootstrap": "[20261121,n,b]",
           "full_sample": {"mean": full_mean, "ci95": full_ci,
                           "stored_mean": STORED_MEAN, "stored_ci95": STORED_CI,
                           "g1_match": g1},
           "curve": {str(k): v for k, v in curve.items()},
           "n_star": n_star,
           "expected_n_star": [40, 80],
           "expected_hit": bool(n_star is not None and 40 <= n_star <= 80),
           "non_monotone": non_monotone,
           "seed_rows": rows,
           "seconds": round(time.time() - t0, 1)}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for n in LEVELS:
        print("n=%3d  power %.3f  positive %.3f" % (n, curve[n]["power"], curve[n]["positive_share"]))
    print("n* = %s | verdict %s | %.1fs" % (n_star, verdict, out["seconds"]))
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
