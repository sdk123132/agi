"""docs/791: one confirmation run for the arm-choice policy, at three times the block units.

docs/788 found the four-observable logistic predictable (0.7139 out of sample) and a gain over
the constant of +0.0365, but only 59 of 144 blocks were positive, so the word was undecidable.
This is the single confirmation the preregistration allows: three fresh band pairs, the same
model, the same hyper-parameters, the same rule, no tuning - only the sample changes.

    pairs   A 2530000-2555000 -> 2560000-2585000
            B 2590000-2615000 -> 2620000-2645000
            C 2650000-2675000 -> 2680000-2705000
    units   18 test bands x 24 blocks = 432 block units, CR1 on 18 bands

output: results/causal_scm_logistic_confirm_20261120.json  (refuses to overwrite)
usage : python scripts/causal_scm_logistic_confirm.py [--smoke]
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
from scripts.causal_scm_logistic_run import (design, fit_logistic, predict,  # noqa: E402
                                             records)
from viability_agi.causal.gates import cluster_robust_mean  # noqa: E402

PAIRS = [(2530000, 2560000), (2590000, 2620000), (2650000, 2680000)]
PERM_ITERS = 1000


def bands(start: int, n: int = 6) -> list[int]:
    return [start + 5000 * i for i in range(n)]


def main() -> int:
    smoke = "--smoke" in sys.argv
    global BLOCKS
    pairs = PAIRS
    n_bands = 6
    if smoke:
        BLOCKS, n_bands = 2, 2
        pairs = PAIRS[:1]
        out_path = os.path.join(ROOT, "logs", "smoke_scm_confirm.json")
    else:
        out_path = os.path.join(ROOT, "results",
                                "causal_scm_logistic_confirm_20261120.json")
        if os.path.exists(out_path):
            print("REFUSING to overwrite", out_path)
            return 2
    fit_bands = [b for f, _t in pairs for b in bands(f, n_bands)]
    test_bands = [b for _f, t in pairs for b in bands(t, n_bands)]
    workers = int(os.environ.get("AXIS_WORKERS", "6"))
    t0 = time.time()

    jobs = [("sparse_8", band, blk, s) for band in fit_bands + test_bands
            for blk in range(BLOCKS) for s in range(SEEDS)]
    rows = run_jobs(jobs, workers)
    fit, test = records(rows, fit_bands), records(rows, test_bands)

    Xf, Xt = design(fit), design(test)
    mu, sd = Xf.mean(0), Xf.std(0) + 1e-9
    Xf_s, Xt_s = (Xf - mu) / sd, (Xt - mu) / sd
    yf = np.asarray([1.0 if d["y1"] > d["y0"] else 0.0 for d in fit])
    keep = np.asarray([d["y1"] != d["y0"] for d in fit])
    beta = fit_logistic(Xf_s[keep], yf[keep])
    p_fit, p_test = predict(Xf_s, beta), predict(Xt_s, beta)

    acc_fit = float(np.mean((p_fit[keep] > 0.5) == (yf[keep] == 1)))
    yt = np.asarray([1.0 if d["y1"] > d["y0"] else 0.0 for d in test])
    keep_t = np.asarray([d["y1"] != d["y0"] for d in test])
    acc_test = float(np.mean((p_test[keep_t] > 0.5) == (yt[keep_t] == 1))) if keep_t.any() else None

    by_block: dict[tuple, list] = {}
    for d, p in zip(test, p_test):
        by_block.setdefault((d["band"], d["block"]), []).append((d, float(p)))
    clusters: dict[int, list[float]] = {}
    for (band, _blk), items in by_block.items():
        gains = [(d["y1"] if p > 0.5 else d["y0"]) - d["y1"] for d, p in items]
        clusters.setdefault(band, []).append(float(np.mean(gains)))
    cr = cluster_robust_mean(clusters)
    flat = [v for vs in clusters.values() for v in vs]
    pos = sum(1 for x in flat if x > 0)

    rng = np.random.default_rng(0)
    null = []
    for _ in range(PERM_ITERS):
        acc = []
        for _key, items in by_block.items():
            ys = rng.permutation([d["y1"] for d, _ in items])
            acc.append(float(np.mean([(a if p > 0.5 else d["y0"]) - a
                                      for (d, p), a in zip(items, ys)])))
        null.append(float(np.mean(acc)))
    null = np.asarray(null)

    mean, mde, lo, hi = cr["mean"], cr["mde"], cr["ci95"][0], cr["ci95"][1]
    sp = sign_p(pos, len(flat))
    clean = bool(mean is not None and mde is not None and mean >= mde and lo is not None
                 and lo > 0 and sp < 0.05 and pos * 2 > len(flat))
    if mean is None or mde is None:
        word = "decision_value_undecidable"
    elif clean:
        word = "decision_value_confirmed"
    elif abs(mean) < mde:
        word = "decision_value_absent"
    elif mean <= -mde and hi is not None and hi < 0:
        word = "decision_value_negative"
    else:
        word = "decision_value_undecidable"

    res = {"registry": "docs/791", "pairs": pairs, "fit_bands": fit_bands,
           "test_bands": test_bands, "blocks": BLOCKS, "seeds": SEEDS,
           "lives_fit": len(fit), "lives_test": len(test),
           "coef": {k: round(float(b), 6) for k, b in
                    zip(["intercept", "E20", "M20", "C20", "spawn"], beta)},
           "accuracy_fit": round(acc_fit, 4),
           "accuracy_test": round(acc_test, 4) if acc_test is not None else None,
           "switch_rate": round(float(np.mean(p_test > 0.5)), 4),
           "gain": {"mean": mean, "ci95": cr["ci95"], "mde": mde, "g": cr["g"],
                    "blocks_positive": pos, "blocks": len(flat),
                    "sign_p": round(sp, 4)},
           "perm": {"p": round(float((np.abs(null) >= abs(mean)).mean()), 4)
                    if mean is not None else None},
           "verdict": {"word": word,
                       "predicted": "decision_value_undecidable with delta in [0.01, 0.04]",
                       "prediction_holds": bool(word == "decision_value_undecidable"
                                                and mean is not None
                                                and 0.01 <= mean <= 0.04)},
           "seconds": round(time.time() - t0, 1)}
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("lives fit %d test %d | blocks %d | accuracy fit %.4f test %s | switch %.3f"
          % (len(fit), len(test), len(flat), acc_fit, res["accuracy_test"],
             res["switch_rate"]))
    print("gain %+.6f [%+.6f,%+.6f] mde %.6f | blocks +%d/%d sign p %.4f | perm p %.3f"
          % (mean, lo, hi, mde, pos, len(flat), sp, res["perm"]["p"]))
    print("verdict", word, "| prediction_holds", res["verdict"]["prediction_holds"])
    print("json", out_path, "|", res["seconds"], "s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
