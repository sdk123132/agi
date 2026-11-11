"""docs/783: is there decision information in one observable, or is the headroom luck?

docs/780 showed that the SCM's arm choice does not beat always playing the candidate arm, and
left 0.134 of oracle headroom unexplained.  Two readings survive: the information is absent, or
the model cannot see it.  This script separates them with a rule that owes nothing to the SCM:

    pick the candidate arm iff E20 > tau, with tau chosen on the fitting bands

and then ask the only question that matters: does that beat "always candidate", block-paired,
CR1 over bands?  The baseline is the constant, not the control arm, because docs/780 already
established that the constant captures the arm gap.

output: results/causal_scm_threshold_20261120.json  (refuses to overwrite)
usage : python scripts/causal_scm_threshold_run.py [--smoke]
"""
from __future__ import annotations

import json
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.causal_scm_ablate_run import BLOCKS, SEEDS  # noqa: E402
from scripts.causal_scm_brier_run import run_jobs, sign_p  # noqa: E402
from viability_agi.causal.gates import cluster_robust_mean  # noqa: E402

FIT = [2160000 + 5000 * i for i in range(6)]
TEST = [2190000 + 5000 * i for i in range(6)]
GRID = [q / 100.0 for q in range(10, 95, 5)]
PERM_ITERS = 1000


def lives(rows, bands) -> list[dict]:
    out = []
    for r in rows:
        if r["band"] not in bands:
            continue
        c, k = r["arms"]["cells"], r["arms"]["cand"]
        if not c["last"] or not k["last"]:
            continue
        out.append({"band": r["band"], "block": r["block"],
                    "E20": float(c["last"]["E20"]),
                    "y0": float(c["alive"]), "y1": float(k["alive"])})
    return out


def gain(record: list[dict], tau: float) -> float:
    """Realised survival of the rule minus always-candidate (the constant)."""
    return float(np.mean([(d["y1"] if d["E20"] > tau else d["y0"]) - d["y1"]
                          for d in record]))


def gain_vs_cells(record: list[dict], tau: float) -> float:
    return float(np.mean([(d["y1"] if d["E20"] > tau else d["y0"]) - d["y0"]
                          for d in record]))


def per_block(record: list[dict], tau: float, key: str) -> dict:
    """Block-mean of (rule - key), clustered on bands."""
    blocks: dict[tuple, list[float]] = {}
    for d in record:
        chosen = d["y1"] if d["E20"] > tau else d["y0"]
        blocks.setdefault((d["band"], d["block"]), []).append(chosen - d[key])
    clusters: dict[int, list[float]] = {}
    for (band, _blk), vals in blocks.items():
        clusters.setdefault(band, []).append(float(np.mean(vals)))
    return clusters


def summarise(clusters: dict) -> dict:
    flat = [v for vs in clusters.values() for v in vs]
    cr = cluster_robust_mean(clusters)
    pos = sum(1 for x in flat if x > 0)
    return {"mean": cr["mean"], "ci95": cr["ci95"], "mde": cr["mde"], "g": cr["g"],
            "n": cr["n"], "blocks_positive": pos, "blocks": len(flat),
            "sign_p": round(sign_p(pos, len(flat)), 4)}


def main() -> int:
    smoke = "--smoke" in sys.argv
    global BLOCKS
    if smoke:
        BLOCKS = 4
        out_path = os.path.join(ROOT, "logs", "smoke_scm_threshold.json")
    else:
        out_path = os.path.join(ROOT, "results", "causal_scm_threshold_20261120.json")
        if os.path.exists(out_path):
            print("REFUSING to overwrite", out_path)
            return 2
    workers = int(os.environ.get("AXIS_WORKERS", "6"))
    t0 = time.time()

    jobs = [("sparse_8", band, b, s) for band in FIT + TEST
            for b in range(BLOCKS) for s in range(SEEDS)]
    rows = run_jobs(jobs, workers)
    fit, test = lives(rows, FIT), lives(rows, TEST)

    grid = []
    for q in GRID:
        tau = float(np.quantile([d["E20"] for d in fit], q))
        grid.append({"q": q, "tau": round(tau, 6), "gain_fit_vs_cells": round(gain_vs_cells(fit, tau), 6)})
    best = max(grid, key=lambda g: (g["gain_fit_vs_cells"], -g["tau"]))
    tau = best["tau"]

    vs_const = summarise(per_block(test, tau, "y1"))
    vs_cells = summarise(per_block(test, tau, "y0"))
    switch_rate = float(np.mean([d["E20"] > tau for d in test]))

    rng = np.random.default_rng(0)
    null = []
    e20 = [d["E20"] for d in test]
    for _ in range(PERM_ITERS):
        shuffled = rng.permutation(e20)
        null.append(float(np.mean([(d["y1"] if e > tau else d["y0"]) - d["y1"]
                                   for d, e in zip(test, shuffled)])))
    null = np.asarray(null)

    mde, mean, lo = vs_const["mde"], vs_const["mean"], vs_const["ci95"][0]
    clean = bool(mean is not None and mde is not None and mean >= mde and lo is not None
                 and lo > 0 and vs_const["sign_p"] < 0.05
                 and vs_const["blocks_positive"] * 2 > vs_const["blocks"])
    if mean is None or mde is None:
        word = "threshold_undecidable"
    elif clean:
        word = "threshold_beats_constant"
    elif abs(mean) < mde:
        word = "threshold_no_better_than_constant"
    elif mean <= -mde and vs_const["ci95"][1] is not None and vs_const["ci95"][1] < 0:
        word = "threshold_hurts"
    else:
        word = "threshold_undecidable"

    res = {"registry": "docs/783", "fit_bands": FIT, "test_bands": TEST,
           "lives_fit": len(fit), "lives_test": len(test), "blocks": BLOCKS,
           "grid": grid, "chosen": best, "switch_rate": round(switch_rate, 4),
           "vs_constant": vs_const, "vs_cells": vs_cells,
           "oracle_vs_constant": round(float(np.mean([max(d["y0"], d["y1"]) - d["y1"]
                                                      for d in test])), 6),
           "perm": {"p": round(float((np.abs(null) >= abs(mean)).mean()), 4)
                    if mean is not None else None,
                    "p95_abs": round(float(np.percentile(np.abs(null), 95)), 6)},
           "verdict": {"word": word, "delta_vs_constant": mean,
                       "predicted": "threshold_no_better_than_constant with |delta| < MDE",
                       "prediction_holds": bool(word == "threshold_no_better_than_constant")},
           "seconds": round(time.time() - t0, 1)}
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("lives fit %d test %d | tau %.4f (q=%.2f) | switch rate %.3f"
          % (len(fit), len(test), tau, best["q"], switch_rate))
    print("vs constant d %+.6f [%+.6f,%+.6f] mde %.6f | blocks +%d/%d sign p %.4f | perm p %.3f"
          % (mean, vs_const["ci95"][0], vs_const["ci95"][1], mde,
             vs_const["blocks_positive"], vs_const["blocks"], vs_const["sign_p"],
             res["perm"]["p"]))
    print("vs cells   d %+.6f | oracle over constant %+.6f"
          % (vs_cells["mean"], res["oracle_vs_constant"]))
    print("verdict", word)
    print("json", out_path, "|", res["seconds"], "s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
