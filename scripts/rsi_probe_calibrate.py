"""docs/862: define the S4 probe, verify its three independence conditions, calibrate it.

Reads the same life loop that every axis-A round uses (causal_scm_ablate_run.run_life_in), so
the probe cannot quietly disagree with the engine that produced the numbers it will later
judge.

Three readings, all pre-registered in docs/862:
  R1  split the 200 probe lives of one policy in half 20 times; the 95% interval should cover
      zero at least 18 times (the interval is not decoration)
  R2  a known positive (cells vs value on sparse_short6, adopted at +0.2865 in docs/582) must
      be read as positive and above MDE
  R3  a known null (frontier_horizon_mult=2.0, measured at -0.026 across zero in docs/675)
      must be read as zero

output: results/rsi_probe_calibration_20261121.json
usage : python scripts/rsi_probe_calibrate.py [--one FAMILY SEED ARM]
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.causal_scm_ablate_run import run_life_in  # noqa: E402

PROBE_BAND = 1855000
FAMILY = "sparse_short6"
SEEDS = 200
ARMS = {"cells": {"frontier_pick": "cells"},
        "value": {},
        "horizon2": {"frontier_horizon_mult": 2.0}}
CONTROL = "value"
MDE = 0.05
BLOCK = 8
BOOT = 10000
SPLITS = 20
STATE = os.path.join(ROOT, "auto-state-agi.md")
PREREG = os.path.join(ROOT, "docs", "862_预注册_RSI_S4独立探针定义与三读数标定.md")


def run_one(seed: int, arm: str) -> dict:
    r = run_life_in(FAMILY, PROBE_BAND + seed, ARMS[arm])
    return {"seed": seed, "arm": arm, "alive": int(r["alive"]), "steps": r["steps"],
            "death_step": r["death_step"], "spawn": round(r["spawn"], 6)}


def cell(seed: int) -> dict:
    return {"seed": seed, "arms": {a: run_one(seed, a) for a in ARMS}}


def boot_ci(diffs: np.ndarray, rng: np.random.Generator, reps: int = BOOT) -> list[float]:
    n = len(diffs)
    idx = rng.integers(0, n, size=(reps, n))
    m = diffs[idx].mean(axis=1)
    return [round(float(np.percentile(m, 2.5)), 4), round(float(np.percentile(m, 97.5)), 4)]


def band_ranges(text: str) -> list[tuple[int, int]]:
    """Every band claim in the state file, as inclusive (lo, hi) pairs."""
    out: list[tuple[int, int]] = []
    for line in text.splitlines():
        if not (line.startswith("band_axisA:") or line.startswith("band_rsi:")):
            continue
        # docs/866: the line also announces the NEXT free window ("下一空窗 NNNNNNN 起").
        # That number is not a spent band; counting it made the I1 text check fail on its own
        # bookkeeping annotation.  Cut the annotation, keep the rule.
        line = line.split("下一空窗")[0]
        for chunk in re.findall(r"\d{6,7}(?:\s*[–-]\s*\d{6,7})?", line):
            parts = re.split(r"\s*[–-]\s*", chunk)
            lo = int(parts[0])
            hi = int(parts[1]) if len(parts) > 1 else lo
            out.append((min(lo, hi), max(lo, hi)))
    return out


def main() -> int:
    if "--one" in sys.argv:
        i = sys.argv.index("--one")
        fam, seed, arm = sys.argv[i + 1], int(sys.argv[i + 2]), sys.argv[i + 3]
        print(json.dumps(run_one(seed, arm) if fam == FAMILY else
                         {"error": "family mismatch", "family": fam}))
        return 0

    out_path = os.path.join(ROOT, "results", "rsi_probe_calibration_20261121.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, range(SEEDS), chunksize=4)

    # ---- I1: seeds disjoint from every band the project has already spent
    probe = (PROBE_BAND, PROBE_BAND + SEEDS - 1)
    used = band_ranges(open(STATE, encoding="utf-8").read())
    overlap = [(lo, hi) for lo, hi in used if not (hi < probe[0] or lo > probe[1])]

    # ---- I2: same life twice, second time in a fresh process
    det = {"pairs": [], "identical": True}
    for seed in (0, 7):
        for arm in ("cells", "value"):
            in_pool = next(r["arms"][arm] for r in rows if r["seed"] == seed)
            r = subprocess.run([sys.executable, os.path.abspath(__file__),
                                "--one", FAMILY, str(seed), arm],
                               capture_output=True, text=True, encoding="utf-8", timeout=300)
            fresh = json.loads(r.stdout.strip().splitlines()[-1])
            same = all(fresh[k] == in_pool[k] for k in ("alive", "steps", "death_step"))
            det["pairs"].append({"seed": seed, "arm": arm, "identical": bool(same)})
            det["identical"] = det["identical"] and same

    # ---- I3: the pre-registration must be committed before the result exists
    try:
        ct = int(subprocess.run(["git", "log", "-1", "--format=%ct", "--", PREREG],
                                capture_output=True, text=True, cwd=ROOT).stdout.strip() or 0)
    except Exception:  # noqa: BLE001
        ct = 0
    i3 = {"prereg_commit_epoch": ct or None,
          "result_mtime": int(time.time()),
          "ok": bool(ct and ct <= time.time())}

    rng = np.random.default_rng(20261121)
    cells_alive = np.array([r["arms"]["cells"]["alive"] for r in rows], dtype=float)

    # ---- R1: does the interval cover zero when there is nothing to find?
    cover, worst = 0, 0.0
    for _ in range(SPLITS):
        perm = rng.permutation(SEEDS)
        a, b = cells_alive[perm[:SEEDS // 2]], cells_alive[perm[SEEDS // 2:]]
        d = float(a.mean() - b.mean())
        worst = max(worst, abs(d))
        idx_a = rng.integers(0, len(a), size=(2000, len(a)))
        idx_b = rng.integers(0, len(b), size=(2000, len(b)))
        lo, hi = np.percentile(a[idx_a].mean(1) - b[idx_b].mean(1), [2.5, 97.5])
        cover += int(lo <= 0.0 <= hi)

    # ---- R2 / R3: paired against the same control
    def paired(arm):
        d = np.array([r["arms"][arm]["alive"] - r["arms"][CONTROL]["alive"] for r in rows],
                     dtype=float)
        blocks = [float(d[i:i + BLOCK].mean()) for i in range(0, SEEDS, BLOCK)]
        return {"mean": round(float(d.mean()), 4), "ci95": boot_ci(d, rng),
                "blocks": len(blocks), "block_values": [round(x, 4) for x in blocks],
                "pos": int((d > 0).sum()), "neg": int((d < 0).sum()),
                "survival": {a: round(float(np.mean([r["arms"][a]["alive"] for r in rows])), 4)
                             for a in (arm, CONTROL)}}

    r2, r3 = paired("cells"), paired("horizon2")
    r1_ok = cover >= 18
    r2_ok = r2["ci95"][0] > 0 and r2["mean"] >= MDE
    r3_ok = abs(r3["mean"]) < MDE and r3["ci95"][0] <= 0 <= r3["ci95"][1]
    indep = (not overlap) and det["identical"] and i3["ok"]

    if not indep:
        verdict = "evaluator_not_independent"
    elif r2_ok and r3_ok and r1_ok:
        verdict = "probe_calibrated"
    elif not r2_ok:
        verdict = "probe_blind"
    elif not r3_ok:
        verdict = "probe_invents"
    else:
        verdict = "probe_ci_broken"

    out = {"registry": "docs/862", "probe": {"band": PROBE_BAND, "family": FAMILY,
                                             "seeds": SEEDS, "cutoff": "alive at HORIZON",
                                             "mde": MDE, "control": CONTROL},
           "independence": {"I1": {"probe_range": list(probe), "overlap": overlap,
                                   "ok": not overlap},
                            "I2": det, "I3": i3},
           "R1": {"splits": SPLITS, "covered": cover, "max_abs_delta": round(worst, 4),
                  "pass": r1_ok},
           "R2": {**r2, "pass": r2_ok}, "R3": {**r3, "pass": r3_ok},
           "verdict": verdict, "seconds": round(time.time() - t0, 1),
           "comparison": {"arm": "cells", "control": CONTROL, "anchor": 20,
                          "question_id": "death_race_at_cutoff"},
           "seed_rows": [{"seed": r["seed"],
                          **{"alive_" + a: r["arms"][a]["alive"] for a in ARMS},
                          **{"spawn_" + a: r["arms"][a]["spawn"] for a in ARMS}} for r in rows]}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("I1 overlap %s | I2 identical %s | I3 %s"
          % (overlap, det["identical"], i3["ok"]))
    print("R1 coverage %d/%d (max |d| %.3f) -> %s" % (cover, SPLITS, worst, r1_ok))
    print("R2 cells-value %+.4f [%+.4f,%+.4f] surv %s -> %s"
          % (r2["mean"], r2["ci95"][0], r2["ci95"][1], r2["survival"], r2_ok))
    print("R3 horizon2-value %+.4f [%+.4f,%+.4f] surv %s -> %s"
          % (r3["mean"], r3["ci95"][0], r3["ci95"][1], r3["survival"], r3_ok))
    print("verdict", verdict, "| %.1fs" % out["seconds"])
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
