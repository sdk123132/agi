"""docs/840: run the cheapest W4 design for real - two test bands, 24 blocks each - and check
whether the price table's promise (MDE <= 0.004) holds on 48 actual blocks.

Same pair, same seeds, same engine as docs/811, so the 48 block values must reproduce the
digest exactly (V1).  block_values is written out because docs/820 requires it.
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
from scripts.causal_scm_brier_run import CODE, SRC, TGT, design_arrays, run_jobs  # noqa: E402

FIT_START, TEST_START = 2710000, 2740000
FIT_BANDS = [FIT_START + 5000 * i for i in range(6)]
TEST_BANDS = [TEST_START, TEST_START + 5000]          # exactly two, written down in docs/840
Z = 2.571
TARGET = 0.004
DIGEST = os.path.join(ROOT, "results", "causal_scm_power_pw_20261120.json")
OUT = os.path.join(ROOT, "results", "cheapest_design_20261120.json")


def main() -> int:
    t0 = time.time()
    workers = int(os.environ.get("AXIS_WORKERS", "6"))
    jobs = [("sparse_8", band, b, s) for band in FIT_BANDS + TEST_BANDS
            for b in range(BLOCKS) for s in range(SEEDS)]
    rows = run_jobs(jobs, workers)

    idx = {}
    for r in rows:
        idx.setdefault((r["band"], r["block"]), []).append(r)
    d_fit = stack([r for r in rows if r["band"] in FIT_BANDS], None)

    errs = {}
    for name in ("plain", "inter"):
        scm, _ = fit_spec(d_fit, SPECS[name])
        out = {}
        for band in TEST_BANDS:
            for blk in range(BLOCKS):
                keep = [r for r in idx.get((band, blk), []) if r["arms"][SRC]["last"]]
                if not keep:
                    continue
                p = scm.counterfactual(design_arrays(keep, SRC), CODE)["Y"]
                y = np.asarray([float(r["arms"][TGT]["alive"]) for r in keep])
                out[(band, blk)] = (np.clip(p, 0.0, 1.0) - y) ** 2
        errs[name] = out

    keys = sorted(errs["plain"])
    block_values = [float(errs["plain"][k2].mean() - errs["inter"][k2].mean()) for k2 in keys]
    vals = np.asarray(block_values)

    # V1: same bands, same seeds, same engine -> must match the 811 digest bit for bit.
    digest = json.load(open(DIGEST, encoding="utf-8"))["block_digest"]["W4"]
    diffs = [abs(digest.get("%d|%d" % (b, blk), float("nan")) - errs["plain"][(b, blk)].mean()
                 + errs["inter"][(b, blk)].mean()) for (b, blk) in keys]
    max_drift = float(np.nanmax(diffs))

    n = len(vals)
    mde_emp = Z * float(np.std(vals, ddof=1)) / np.sqrt(n)
    lo, hi = float(np.mean(vals)) - mde_emp, float(np.mean(vals)) + mde_emp
    by_band = {}
    for (b, blk), v in zip(keys, block_values):
        by_band.setdefault(b, []).append(v)
    per_band_mean = {str(b): float(np.mean(v)) for b, v in by_band.items()}
    sigma_hat = float(np.sqrt(np.mean([np.var(v, ddof=1) for v in by_band.values()])))
    tau2 = max(0.0, float(np.var([np.mean(v) for v in by_band.values()], ddof=1))
               - sigma_hat ** 2 / 24)
    mde_design = Z * float(np.sqrt(tau2 / len(by_band) + sigma_hat ** 2 / (len(by_band) * 24)))

    res = {
        "registry": "docs/840", "design": {"family": "sparse_8", "fit_bands": FIT_BANDS,
                                           "test_bands": TEST_BANDS, "blocks_per_band": BLOCKS,
                                           "seeds": SEEDS, "jobs": len(jobs)},
        "gain": {"mean": round(float(vals.mean()), 6), "ci95": [round(lo, 6), round(hi, 6)],
                 "mde": round(mde_emp, 6), "blocks": n, "blocks_positive": int((vals > 0).sum()),
                 "sign_p": None},
        "block_values": [round(v, 12) for v in block_values],
        "block_keys": ["%d|%d" % k2 for k2 in keys],
        "per_band_mean": per_band_mean,
        "sigma_hat": round(sigma_hat, 6), "tau_hat": round(float(np.sqrt(tau2)), 6),
        "mde_design_formula": round(mde_design, 6),
        "v1_max_drift_vs_digest": max_drift,
        "v1_zero_drift": bool(max_drift <= 1e-12),
        "v2_mde_within_target": bool(mde_emp <= TARGET),
        "v2_margin": round(TARGET - mde_emp, 6),
        "predicted": "MDE 0.0034-0.0038, just inside 0.004",
        "seconds": round(time.time() - t0, 1),
    }
    res["verdict"] = ("cheapest_design_holds" if (res["v1_zero_drift"] and res["v2_mde_within_target"])
                      else ("cheapest_design_refuted" if res["v1_zero_drift"]
                            else "cheapest_design_broken"))
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("blocks %d | mean %+.6f | MDE_emp %.6f | MDE_design %.6f | target %.3f | margin %+.6f"
          % (n, res["gain"]["mean"], mde_emp, mde_design, TARGET, res["v2_margin"]))
    print("V1 max drift vs digest %.3e -> %s" % (max_drift, res["v1_zero_drift"]))
    print("sigma_hat %.6f tau_hat %.6f | per-band means %s" % (sigma_hat, res["tau_hat"], per_band_mean))
    print("verdict", res["verdict"], "|", res["seconds"], "s")
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
