"""docs/802: how much does the power table move when tau is allowed to be uncertain?

docs/800 plugged a single tau, estimated from six band means, into the power formula and read
"two bands for 0.004" off it.  Six points do not pin a variance.  This script re-runs the same
seed window (a reproduction, zero new lives), then bootstraps the six band means, and reports the
table at the 2.5, 50 and 97.5 percentiles of tau - under both readings, the module's formula and
the module's guarded api, because docs/801 left that choice open.

output: results/causal_scm_tau_20261120.json  (refuses to overwrite)
usage : python scripts/causal_scm_tau_sensitivity.py [--smoke]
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

FIT = [2710000 + 5000 * i for i in range(6)]
TEST = [2740000 + 5000 * i for i in range(6)]
OBS_DELTA = 0.003731
Z = 2.571
TARGETS = (0.004, 0.003, 0.002, 0.001)
BOOT = 2000


def bands_for(target: float, m: int, sigma: float, tau: float) -> int | str:
    """Smallest k with z*sqrt(tau^2/k + sigma^2/(k*m)) <= target; 'never' beyond 1e6."""
    if target <= 0:
        raise ValueError("target must be positive")
    for k in range(1, 1_000_001):
        if Z * (tau ** 2 / k + sigma ** 2 / (k * m)) ** 0.5 <= target:
            return k
    return "never"


def main() -> int:
    smoke = "--smoke" in sys.argv
    global BLOCKS
    if smoke:
        BLOCKS = 4
    out_path = (os.path.join(ROOT, "logs", "smoke_scm_tau.json") if smoke else
                os.path.join(ROOT, "results", "causal_scm_tau_20261120.json"))
    if not smoke and os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    workers = int(os.environ.get("AXIS_WORKERS", "6"))
    t0 = time.time()

    jobs = [("sparse_8", band, b, s) for band in FIT + TEST
            for b in range(BLOCKS) for s in range(SEEDS)]
    rows = run_jobs(jobs, workers)
    idx = {}
    for r in rows:
        idx.setdefault((r["band"], r["block"]), []).append(r)
    d_fit = stack([r for r in rows if r["band"] in FIT], None)
    errs = {}
    for name in ("plain", "inter"):
        scm, _ = fit_spec(d_fit, SPECS[name])
        out = {}
        for band in TEST:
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
    delta = float(np.mean(list(per_block.values())))

    by_band = {}
    for (band, _blk), v in per_block.items():
        by_band.setdefault(band, []).append(v)
    band_means = np.asarray([float(np.mean(v)) for v in by_band.values()])
    m = int(np.mean([len(v) for v in by_band.values()]))
    sigma2 = float(np.mean([np.var(v, ddof=1) for v in by_band.values()]))
    tau2 = max(0.0, float(np.var(band_means, ddof=1)) - sigma2 / m)
    sigma, tau = sigma2 ** 0.5, tau2 ** 0.5
    drift_ok = abs(delta - OBS_DELTA) <= 1e-6

    rng = np.random.default_rng(0)
    boots = []
    for _ in range(BOOT):
        rs = rng.choice(band_means, size=len(band_means), replace=True)
        t2 = max(0.0, float(np.var(rs, ddof=1)) - sigma2 / m)
        boots.append(t2 ** 0.5)
    boots = np.asarray(boots)
    qs = {q: float(np.percentile(boots, q)) for q in (2.5, 50, 97.5)}

    grid = []
    for q, tq in qs.items():
        for target in TARGETS:
            grid.append({"tau_q": q, "tau": round(tq, 6), "target": target,
                         "formula_k": bands_for(target, m, sigma, tq),
                         "api": "floor" if Z * tq >= target else bands_for(target, m, sigma, tq),
                         "z_tau": round(Z * tq, 6)})

    complete = all(any(g["tau_q"] == q and g["target"] == t for g in grid)
                   for q in qs for t in TARGETS)
    res = {"registry": "docs/802", "fit_bands": FIT, "test_bands": TEST,
           "blocks": BLOCKS, "seeds": SEEDS, "delta": round(delta, 6),
           "zero_drift": drift_ok, "sigma": round(sigma, 6), "tau": round(tau, 6),
           "tau_boot": {str(k): round(v, 6) for k, v in qs.items()},
           "grid": grid, "grid_complete": complete,
           "verdict": ("tau_device_broken" if not drift_ok else
                       "tau_table_incomplete" if not complete else
                       "tau_sensitivity_reported"),
           "predicted": "tau 95% roughly [0.0004, 0.0026]; at the upper bound 0.004 also hits "
                        "the api floor; at the lower bound 0.001 needs fewer than 15 bands",
           "seconds": round(time.time() - t0, 1)}
    hi = qs[97.5]
    res["prediction_holds"] = bool(0.0004 <= qs[2.5] <= 0.0026 and hi <= 0.0026
                                   and Z * hi >= 0.004
                                   and isinstance([g for g in grid if g["tau_q"] == 2.5
                                                   and g["target"] == 0.001][0]["formula_k"], int)
                                   and [g for g in grid if g["tau_q"] == 2.5
                                        and g["target"] == 0.001][0]["formula_k"] < 15)
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("delta %+.6f drift_ok %s | sigma %.6f tau %.6f" % (delta, drift_ok, sigma, tau))
    print("tau boot", res["tau_boot"], "| z*tau_hi %.6f" % (Z * hi))
    for g in grid:
        print("  tau %s%%=%.6f target %.3f -> formula k=%s | api %s"
              % (g["tau_q"], g["tau"], g["target"], g["formula_k"], g["api"]))
    print("verdict", res["verdict"], "| prediction_holds", res["prediction_holds"])
    print("json", out_path, "|", res["seconds"], "s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
