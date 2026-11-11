"""docs/806: estimate tau from all twenty-four stored sparse_8 bands instead of six.

Six bands left tau indistinguishable from zero (docs/803: 0 to 0.0021).  Four windows exist in
the record, each with six test bands.  Pooling them narrows the interval by about a factor of two
- but the windows are different worlds, and their effects differ (0.0015, 0.0097, 0.0068, 0.0037),
so a pooled tau carries between-window differences too.  This script reports the pooled tau, the
within-window taus, and the window-level spread side by side, so the contamination is visible
rather than buried.

output: results/causal_scm_tau_pooled_20261120.json  (refuses to overwrite)
usage : python scripts/causal_scm_tau_pooled.py [--smoke]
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

from scripts.causal_scm_ablate_run import BLOCKS, SEEDS, SPECS, fit_spec, stack  # noqa: E402
from scripts.causal_scm_brier_run import (CODE, SRC, TGT, design_arrays, run_jobs)  # noqa: E402

# (fit_start, test_start, stored delta, source doc)
WINDOWS = [(2090000, 2120000, 0.001489, "docs/760"),
           (2160000, 2190000, 0.009696, "docs/764"),
           (2225000, 2255000, 0.006848, "docs/768"),
           (2710000, 2740000, 0.003731, "docs/795")]
Z = 2.571
TARGETS = (0.004, 0.003, 0.002, 0.001)
BOOT = 2000


def bands(start: int, n: int = 6) -> list[int]:
    return [start + 5000 * i for i in range(n)]


def bands_for(target: float, m: int, sigma: float, tau: float) -> int | str:
    for k in range(1, 1_000_001):
        if Z * (tau ** 2 / k + sigma ** 2 / (k * m)) ** 0.5 <= target:
            return k
    return "never"


def main() -> int:
    smoke = "--smoke" in sys.argv
    global BLOCKS
    wins = WINDOWS
    if smoke:
        BLOCKS = 4
        wins = WINDOWS[:2]
        out_path = os.path.join(ROOT, "logs", "smoke_scm_tau_pooled.json")
    else:
        out_path = os.path.join(ROOT, "results", "causal_scm_tau_pooled_20261120.json")
        if os.path.exists(out_path):
            print("REFUSING to overwrite", out_path)
            return 2
    workers = int(os.environ.get("AXIS_WORKERS", "6"))
    t0 = time.time()

    per_window, drift = [], []
    for fit_start, test_start, stored, src in wins:
        fit_b, test_b = bands(fit_start), bands(test_start)
        jobs = [("sparse_8", band, b, s) for band in fit_b + test_b
                for b in range(BLOCKS) for s in range(SEEDS)]
        rows = run_jobs(jobs, workers)
        idx = {}
        for r in rows:
            idx.setdefault((r["band"], r["block"]), []).append(r)
        d_fit = stack([r for r in rows if r["band"] in fit_b], None)
        errs = {}
        for name in ("plain", "inter"):
            scm, _ = fit_spec(d_fit, SPECS[name])
            out = {}
            for band in test_b:
                for blk in range(BLOCKS):
                    keep = [r for r in idx.get((band, blk), []) if r["arms"][SRC]["last"]]
                    if not keep:
                        continue
                    p = scm.counterfactual(design_arrays(keep, SRC), CODE)["Y"]
                    y = np.asarray([float(r["arms"][TGT]["alive"]) for r in keep])
                    out[(band, blk)] = (np.clip(p, 0.0, 1.0) - y) ** 2
            errs[name] = out
        keys = sorted(set(errs["plain"]) & set(errs["inter"]))
        per_block = {k: float(errs["plain"][k].mean() - errs["inter"][k].mean()) for k in keys}
        mean = float(np.mean(list(per_block.values())))
        per_window.append({"source": src, "fit_bands": fit_b, "test_bands": test_b,
                           "delta": round(mean, 6), "stored": stored,
                           "blocks": per_block})
        drift.append(abs(mean - stored) <= 1e-6)
        print("window %-9s delta %+.6f stored %+.6f ok %s"
              % (src, mean, stored, drift[-1]))

    all_blocks, band_means = {}, {}
    for w in per_window:
        for (band, blk), v in w["blocks"].items():
            all_blocks[(band, blk)] = v
            band_means.setdefault(band, []).append(v)
    band_means = {b: np.asarray(v) for b, v in band_means.items()}
    m = int(np.mean([len(v) for v in band_means.values()]))
    sigma2 = float(np.mean([np.var(v, ddof=1) for v in band_means.values()]))
    means = np.asarray([float(v.mean()) for v in band_means.values()])
    tau2 = max(0.0, float(np.var(means, ddof=1)) - sigma2 / m)
    sigma, tau = sigma2 ** 0.5, tau2 ** 0.5

    win_taus = []
    for w in per_window:
        bm = np.asarray([float(np.mean(v)) for b, v in band_means.items()
                         if b in w["test_bands"]])
        win_taus.append(max(0.0, float(np.var(bm, ddof=1)) - sigma2 / m) ** 0.5)
    win_means = np.asarray([w["delta"] for w in per_window])
    win_sd = float(np.std(win_means, ddof=1)) if len(win_means) > 1 else 0.0
    contaminated = bool(win_sd > float(np.median(win_taus)))

    rng = np.random.default_rng(0)
    boots = []
    for _ in range(BOOT):
        rs = rng.choice(means, size=len(means), replace=True)
        boots.append(max(0.0, float(np.var(rs, ddof=1)) - sigma2 / m) ** 0.5)
    boots = np.asarray(boots)
    qs = {q: float(np.percentile(boots, q)) for q in (2.5, 50, 97.5)}

    grid = []
    for q, tq in qs.items():
        for target in TARGETS:
            grid.append({"tau_q": q, "tau": round(tq, 6), "target": target,
                         "formula_k": bands_for(target, m, sigma, tq),
                         "api": "floor" if Z * tq >= target else bands_for(target, m, sigma, tq)})

    drift_ok = all(drift)
    width = qs[97.5] - qs[2.5]
    res = {"registry": "docs/806", "windows": [w["source"] for w in per_window],
           "bands": len(band_means), "blocks_per_band": m,
           "delta_reproduced": [w["delta"] for w in per_window],
           "delta_stored": [w["stored"] for w in per_window], "zero_drift": drift_ok,
           "sigma": round(sigma, 6), "tau_pooled": round(tau, 6),
           "tau_within_windows": [round(t, 6) for t in win_taus],
           "tau_within_median": round(float(np.median(win_taus)), 6),
           "window_mean_sd": round(win_sd, 6), "contaminated": contaminated,
           "tau_boot": {str(k): round(v, 6) for k, v in qs.items()},
           "ci_width": round(width, 6), "grid": grid,
           "verdict": ("tau_device_broken" if not drift_ok else "tau_pooled_reported"),
           "predicted": "pooled tau in [0.0015, 0.0035]; CI width < 0.0015; lower bound > 0; "
                        "window sd exceeds within-window tau",
           "seconds": round(time.time() - t0, 1)}
    res["prediction_holds"] = bool(drift_ok and 0.0015 <= tau <= 0.0035 and width < 0.0015
                                   and qs[2.5] > 0 and contaminated)
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("sigma %.6f | tau pooled %.6f | within %s (median %.6f) | window sd %.6f"
          % (sigma, tau, res["tau_within_windows"], res["tau_within_median"], win_sd))
    print("tau boot", res["tau_boot"], "| width %.6f | contaminated %s"
          % (width, contaminated))
    for g in grid:
        print("  tau %s%%=%.6f target %.3f -> k=%s | api %s"
              % (g["tau_q"], g["tau"], g["target"], g["formula_k"], g["api"]))
    print("verdict", res["verdict"], "| prediction_holds", res["prediction_holds"])
    print("json", out_path, "|", res["seconds"], "s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
