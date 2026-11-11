"""docs/810: per-window power, and one persistent block digest so nobody re-runs for this again.

docs/807 showed that pooling windows is wrong: the between-window spread dwarfs the within-window
tau.  So the honest question is per window - given this window's sigma, how many of its bands are
needed to resolve 0.004?  And since docs/800, 802 and 806 each re-ran the same seeds for a power
question, this script writes the 576 block values out once as a digest, then proves the digest
reproduces the four deltas, so later power work reads a file instead of burning four windows again.

output: results/causal_scm_power_pw_20261120.json  (refuses to overwrite)
usage : python scripts/causal_scm_power_per_window.py [--smoke]
"""
from __future__ import annotations

import hashlib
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

WINDOWS = [(2090000, 2120000, 0.001489, "W1", "docs/760"),
           (2160000, 2190000, 0.009696, "W2", "docs/764"),
           (2225000, 2255000, 0.006848, "W3", "docs/768"),
           (2710000, 2740000, 0.003731, "W4", "docs/795")]
Z = 2.571
TARGETS = (0.004, 0.003, 0.002, 0.001)


def bands(start, n=6):
    return [start + 5000 * i for i in range(n)]


def bands_for(target, m, sigma, tau):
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
        out_path = os.path.join(ROOT, "logs", "smoke_scm_power_pw.json")
    else:
        out_path = os.path.join(ROOT, "results", "causal_scm_power_pw_20261120.json")
        if os.path.exists(out_path):
            print("REFUSING to overwrite", out_path)
            return 2
    workers = int(os.environ.get("AXIS_WORKERS", "6"))
    t0 = time.time()

    digest, drift, params = {}, [], []
    for fit_start, test_start, stored, tag, src in wins:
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
        per_block = {f"{b}|{blk}": float(errs["plain"][(b, blk)].mean()
                                         - errs["inter"][(b, blk)].mean())
                     for (b, blk) in sorted(errs["plain"])}
        digest[tag] = per_block
        vals = list(per_block.values())
        mean = float(np.mean(vals))
        drift.append(abs(mean - stored) <= 1e-6)

        by_band = {}
        for key, v in per_block.items():
            by_band.setdefault(int(key.split("|")[0]), []).append(v)
        m = int(np.mean([len(v) for v in by_band.values()]))
        sigma2 = float(np.mean([np.var(v, ddof=1) for v in by_band.values()]))
        bm = np.asarray([float(np.mean(v)) for v in by_band.values()])
        tau2 = max(0.0, float(np.var(bm, ddof=1)) - sigma2 / m)
        params.append({"window": tag, "source": src, "delta": round(mean, 6),
                       "stored": stored, "sigma": round(sigma2 ** 0.5, 6),
                       "tau": round(tau2 ** 0.5, 6), "bands": len(by_band),
                       "blocks_per_band": m})
        print("%s %-9s delta %+.6f ok %s | sigma %.6f tau %.6f"
              % (tag, src, mean, drift[-1], sigma2 ** 0.5, tau2 ** 0.5))

    table = []
    for p in params:
        for target in TARGETS:
            kf = bands_for(target, p["blocks_per_band"], p["sigma"], p["tau"])
            table.append({"window": p["window"], "target": target, "sigma": p["sigma"],
                          "tau": p["tau"], "formula_k": kf,
                          "api": "floor" if Z * p["tau"] >= target else kf})

    blob = json.dumps(digest, sort_keys=True, separators=(",", ":")).encode()
    digest_sha = hashlib.sha256(blob).hexdigest()[:16]
    reproduced = {tag: round(float(np.mean(list(v.values()))), 6) for tag, v in digest.items()}
    digest_ok = all(abs(reproduced[p["window"]] - p["stored"]) <= 1e-9 for p in params)
    total_keys = sum(len(v) for v in digest.values())

    drift_ok = all(drift)
    complete = len(table) == len(params) * len(TARGETS)
    res = {"registry": "docs/810", "windows": params, "table": table,
           "digest_sha256_16": digest_sha, "digest_blocks": total_keys,
           "digest_reproduces": digest_ok, "zero_drift": drift_ok,
           "block_digest": digest,
           "verdict": ("power_pw_device_broken" if not drift_ok else
                       "power_pw_digest_broken" if not (digest_ok and total_keys == len(params) * 6 * BLOCKS) else
                       "power_pw_table_incomplete" if not complete else
                       "per_window_power_reported"),
           "predicted": "tau_w mostly 0; 0.004 needs k<=3 in every window; k rises with sigma",
           "seconds": round(time.time() - t0, 1)}
    small = [t for t in table if t["target"] == 0.004]
    res["prediction_holds"] = bool(drift_ok and all(
        isinstance(t["formula_k"], int) and t["formula_k"] <= 3 for t in small))
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("digest %d blocks sha %s | reproduces %s" % (total_keys, digest_sha, digest_ok))
    for t in table:
        print("  %s target %.3f sigma %.6f tau %.6f -> k=%s | api %s"
              % (t["window"], t["target"], t["sigma"], t["tau"], t["formula_k"], t["api"]))
    print("verdict", res["verdict"], "| prediction_holds", res["prediction_holds"])
    print("json", out_path, "|", res["seconds"], "s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
