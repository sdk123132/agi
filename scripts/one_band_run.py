"""docs/844: what is one band's MDE?  Fit on six bands, evaluate on a single test band.

This reports the sigma-side MDE only.  With k=1 there is no between-band degree of freedom,
so tau cannot be estimated at all and the number here is a floor, not an estimate.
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

FIT_START, TEST_BAND = 2710000, 2740000
FIT_BANDS = [FIT_START + 5000 * i for i in range(6)]
TEST_BANDS = [TEST_BAND]        # exactly one, written down in docs/844
Z = 2.571
DIGEST = os.path.join(ROOT, "results", "causal_scm_power_pw_20261120.json")
OUT = os.path.join(ROOT, "results", "one_band_20261120.json")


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

    digest = json.load(open(DIGEST, encoding="utf-8"))["block_digest"]["W4"]
    drift = [abs(digest.get("%d|%d" % (b, blk), float("nan")) - errs["plain"][(b, blk)].mean()
                 + errs["inter"][(b, blk)].mean()) for (b, blk) in keys]
    max_drift = float(np.nanmax(drift))

    n = len(vals)
    sd = float(np.std(vals, ddof=1))
    mde = Z * sd / np.sqrt(n)
    mu = float(np.mean(vals))

    res = {
        "registry": "docs/844",
        "design": {"family": "sparse_8", "fit_bands": FIT_BANDS, "test_bands": TEST_BANDS,
                   "blocks_per_band": BLOCKS, "seeds": SEEDS, "jobs": len(jobs),
                   "test_side_lives": len(TEST_BANDS) * BLOCKS * SEEDS * 2},
        "gain": {"mean": round(mu, 6), "ci95": [round(mu - mde, 6), round(mu + mde, 6)],
                 "mde": round(mde, 6), "blocks": n,
                 "blocks_positive": int((vals > 0).sum()), "sign_p": None},
        "block_values": [round(v, 12) for v in block_values],
        "block_keys": ["%d|%d" % k2 for k2 in keys],
        "sd_blocks": round(sd, 6),
        "tau_note": "k=1：τ 不可估（无带间自由度），本 MDE 只含 σ 一侧，故为下界而非估计值",
        "v1_max_drift_vs_digest": max_drift,
        "v1_zero_drift": bool(max_drift <= 1e-12),
        "predicted": "MDE 0.0034-0.0040, mean near +0.002964",
        "seconds": round(time.time() - t0, 1),
    }
    res["verdict"] = "one_band_mde_reported" if res["v1_zero_drift"] else "one_band_no_drift_failed"
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("blocks %d | mean %+.6f | sd %.6f | MDE %.6f | ci [%.6f, %.6f]"
          % (n, mu, sd, mde, mu - mde, mu + mde))
    print("V1 max drift vs digest %.3e -> %s" % (max_drift, res["v1_zero_drift"]))
    print("verdict", res["verdict"], "|", res["seconds"], "s")
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
