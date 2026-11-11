"""docs/787: can four observables learn which arm to pick?

docs/780 showed the SCM's counterfactual choice equals a constant; docs/784 showed a single
threshold on E20 is actively harmful out of sample.  This is the last simple form: learn the
decision directly from four observables, with the label being which arm actually did better on
that life - observable only because both arms were run with the same block and seed.

    features  E20, M20, C20, spawn   (measured on the control arm at anchor 20)
    label     y1 > y0 -> 1, y1 < y0 -> 0, ties dropped
    model     L2 logistic, lambda = 1.0 on standardised features, IRLS 25 iterations
    decision  candidate iff p > 0.5, ties fall to the control
    statistic mean(y[chosen] - y1), block-paired, CR1 on bands (G=6)

output: results/causal_scm_logistic_20261120.json  (refuses to overwrite)
usage : python scripts/causal_scm_logistic_run.py [--smoke]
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
LAM, ITERS = 1.0, 25
PERM_ITERS = 1000


def records(rows, bands) -> list[dict]:
    out = []
    for r in rows:
        if r["band"] not in bands:
            continue
        c, k = r["arms"]["cells"], r["arms"]["cand"]
        if not c["last"] or not k["last"]:
            continue
        out.append({"band": r["band"], "block": r["block"], "spawn": float(c["spawn"]),
                    "E20": float(c["last"]["E20"]), "M20": float(c["last"]["M20"]),
                    "C20": float(c["last"]["C20"]),
                    "y0": float(c["alive"]), "y1": float(k["alive"])})
    return out


def design(recs: list[dict]) -> np.ndarray:
    return np.asarray([[d["E20"], d["M20"], d["C20"], d["spawn"]] for d in recs], float)


def fit_logistic(X: np.ndarray, y: np.ndarray, lam: float = LAM, iters: int = ITERS):
    n, d = X.shape
    Xb = np.column_stack([np.ones(n), X])
    beta = np.zeros(d + 1)
    pen = lam * np.diag(np.r_[0.0, np.ones(d)])
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-np.clip(Xb @ beta, -30, 30)))
        w = p * (1.0 - p) + 1e-9
        grad = Xb.T @ (y - p) - lam * np.r_[0.0, beta[1:]]
        hess = Xb.T @ (Xb * w[:, None]) + pen
        beta = beta + np.linalg.solve(hess, grad)
    return beta


def predict(X: np.ndarray, beta: np.ndarray) -> np.ndarray:
    Xb = np.column_stack([np.ones(len(X)), X])
    return 1.0 / (1.0 + np.exp(-np.clip(Xb @ beta, -30, 30)))


def main() -> int:
    smoke = "--smoke" in sys.argv
    global BLOCKS
    if smoke:
        BLOCKS = 4
        out_path = os.path.join(ROOT, "logs", "smoke_scm_logistic.json")
    else:
        out_path = os.path.join(ROOT, "results", "causal_scm_logistic_20261120.json")
        if os.path.exists(out_path):
            print("REFUSING to overwrite", out_path)
            return 2
    workers = int(os.environ.get("AXIS_WORKERS", "6"))
    t0 = time.time()

    jobs = [("sparse_8", band, b, s) for band in FIT + TEST
            for b in range(BLOCKS) for s in range(SEEDS)]
    rows = run_jobs(jobs, workers)
    fit, test = records(rows, FIT), records(rows, TEST)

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

    blocks: dict[tuple, list[float]] = {}
    for d, p in zip(test, p_test):
        chosen = d["y1"] if p > 0.5 else d["y0"]
        blocks.setdefault((d["band"], d["block"]), []).append(chosen - d["y1"])
    clusters: dict[int, list[float]] = {}
    for (band, _blk), vals in blocks.items():
        clusters.setdefault(band, []).append(float(np.mean(vals)))
    cr = cluster_robust_mean(clusters)
    flat = [v for vs in clusters.values() for v in vs]
    pos = sum(1 for x in flat if x > 0)

    rng = np.random.default_rng(0)
    by_block: dict[tuple, list] = {}
    for d, p in zip(test, p_test):
        by_block.setdefault((d["band"], d["block"]), []).append((d, float(p)))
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
    clean = bool(mean is not None and mde is not None and mean >= mde and lo is not None
                 and lo > 0 and sign_p(pos, len(flat)) < 0.05 and pos * 2 > len(flat))
    if mean is None or mde is None:
        word = "logistic_undecidable"
    elif clean:
        word = "logistic_beats_constant"
    elif abs(mean) < mde:
        word = "logistic_no_better_than_constant"
    elif mean <= -mde and hi is not None and hi < 0:
        word = "logistic_hurts"
    else:
        word = "logistic_undecidable"

    res = {"registry": "docs/787", "fit_bands": FIT, "test_bands": TEST,
           "blocks": BLOCKS, "features": ["E20", "M20", "C20", "spawn"],
           "lambda": LAM, "iters": ITERS, "beta": [round(float(b), 6) for b in beta],
           "coef_standardised": {k: round(float(b), 6) for k, b in
                                 zip(["intercept"] + ["E20", "M20", "C20", "spawn"], beta)},
           "accuracy_fit": round(acc_fit, 4), "accuracy_test": (round(acc_test, 4)
                                                                if acc_test is not None else None),
           "switch_rate": round(float(np.mean(p_test > 0.5)), 4),
           "gain": {"mean": mean, "ci95": cr["ci95"], "mde": mde, "g": cr["g"],
                    "blocks_positive": pos, "blocks": len(flat),
                    "sign_p": round(sign_p(pos, len(flat)), 4)},
           "perm": {"p": round(float((np.abs(null) >= abs(mean)).mean()), 4)
                    if mean is not None else None},
           "verdict": {"word": word,
                       "predicted": "logistic_no_better_than_constant with |delta| < MDE",
                       "prediction_holds": bool(word == "logistic_no_better_than_constant")},
           "seconds": round(time.time() - t0, 1)}
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("lives fit %d test %d | coef %s" % (len(fit), len(test), res["coef_standardised"]))
    print("accuracy fit %.4f test %s | switch rate %.3f"
          % (acc_fit, res["accuracy_test"], res["switch_rate"]))
    print("gain vs constant %+.6f [%+.6f,%+.6f] mde %.6f | blocks +%d/%d sign p %.4f | perm p %.3f"
          % (mean, lo, hi, mde, pos, len(flat), res["gain"]["sign_p"], res["perm"]["p"]))
    print("verdict", word)
    print("json", out_path, "|", res["seconds"], "s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
