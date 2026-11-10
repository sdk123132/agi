"""docs/755: is the sign of the Brier delta stable across folds, or is it fold noise?

docs/752 split blocks by parity and got opposite signs from the two halves (-0.00117 when the
even blocks were used to fit, +0.00577 when the odd ones were).  Two halves can always differ;
four folds say whether the disagreement is systematic.

Design, written down in docs/755 before this ran: blocks cut into four consecutive folds of
six; fit on the other eighteen (all twelve bands, both arms), score the held-out fold with the
per-life Brier of docs/751, pool block-paired and cluster on bands (G=12, t=1.96 for df=11).

output: results/causal_scm_fold_20261120.json  (refuses to overwrite)
usage : python scripts/causal_scm_fold_run.py [--smoke]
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

from scripts.causal_scm_ablate_run import BLOCKS, SEEDS, SPECS, cell, fit_spec, stack  # noqa: E402
from scripts.causal_scm_brier_run import (BANDS, CODE, SRC, TGT, census, compare,  # noqa: E402
                                          design_arrays, run_jobs)
from scripts.causal_scm_v2_run import ANCHORS  # noqa: E402

FOLDS = [(0, 5), (6, 11), (12, 17), (18, 23)]
GAP_747, ANCHORS_747 = 0.042535, {"5": 0, "10": 0, "20": 2304}
FIT_BANDS = BANDS[:6]


def fold_errors(rows, scm, blocks: set[int]) -> dict:
    out = {}
    for band in BANDS:
        for b in sorted(blocks):
            keep = [r for r in rows if r["band"] == band and r["block"] == b
                    and r["arms"][SRC]["last"]]
            if not keep:
                continue
            p = scm.counterfactual(design_arrays(keep, SRC), CODE)["Y"]
            y = np.asarray([float(r["arms"][TGT]["alive"]) for r in keep])
            out[(band, b)] = (np.clip(p, 0.0, 1.0) - y) ** 2
    return out


def main() -> int:
    smoke = "--smoke" in sys.argv
    global BLOCKS
    if smoke:
        BLOCKS = 8
        out_path = os.path.join(ROOT, "logs", "smoke_scm_fold.json")
        folds = [(0, 1), (2, 3), (4, 5), (6, 7)]
    else:
        out_path = os.path.join(ROOT, "results", "causal_scm_fold_20261120.json")
        if os.path.exists(out_path):
            print("REFUSING to overwrite", out_path)
            return 2
        folds = FOLDS
    t0 = time.time()
    workers = int(os.environ.get("AXIS_WORKERS", "6"))

    jobs = [("sparse_8", band, b, s) for band in BANDS
            for b in range(BLOCKS) for s in range(SEEDS)]
    rows = run_jobs(jobs, workers)

    d_fit = stack([r for r in rows if r["band"] in FIT_BANDS], None)
    gap = float(d_fit["Y"][d_fit["A"] == 1].mean() - d_fit["Y"][d_fit["A"] == 0].mean())
    census_fit = census([r for r in rows if r["band"] in FIT_BANDS])
    device = {"fit_band_arm_gap": round(gap, 6), "gap_747": GAP_747,
              "gap_ok": bool(abs(gap - GAP_747) <= 1e-6 and not smoke),
              "anchor_census": census_fit, "anchors_747": ANCHORS_747,
              "census_ok": bool(census_fit == ANCHORS_747 and not smoke)}

    res = {"registry": "docs/755", "bands": BANDS, "blocks": BLOCKS, "seeds": SEEDS,
           "folds": [list(f) for f in folds], "direction": "cells->cand",
           "seed_rows": {"formula": "band + 100*block + seed", "bands": BANDS,
                         "blocks": BLOCKS, "seeds": SEEDS,
                         "sha256_16": hashlib.sha256(
                             ";".join("%d,%d,%d" % (bd, b, s) for bd in BANDS
                                      for b in range(BLOCKS) for s in range(SEEDS)
                                      ).encode()).hexdigest()[:16]},
           "device": device, "per_fold": {}, "pooled": {}, "checks": {}}

    pooled_p, pooled_i = {}, {}
    problems = []
    labels = ["F%d_%d_%d" % (i + 1, lo, hi) for i, (lo, hi) in enumerate(folds)]
    for (lo, hi), label in zip(folds, labels):
        eval_blocks = set(range(lo, hi + 1))
        fit_blocks = set(range(BLOCKS)) - eval_blocks
        if eval_blocks & fit_blocks:
            problems.append(f"{label}: eval and fit blocks overlap")
        d_fit_k = stack([r for r in rows if r["block"] in fit_blocks], None)
        errs, fits = {}, {}
        for name in ("plain", "inter"):
            scm, _ = fit_spec(d_fit_k, SPECS[name])
            fits[name] = scm
            errs[name] = fold_errors(rows, scm, eval_blocks)
            if name == "plain":
                pooled_p.update(errs[name])
            else:
                pooled_i.update(errs[name])
        cmp = compare(errs["plain"], errs["inter"])
        bands_seen = len({b for b, _ in errs["plain"]})
        cmp.update({"fit_blocks": len(fit_blocks), "eval_blocks": len(eval_blocks),
                    "eval_units": len(errs["plain"]), "bands_seen": bands_seen})
        expect = (BLOCKS // 4) * len(BANDS) if not smoke else (hi - lo + 1) * len(BANDS)
        cmp["units_ok"] = len(errs["plain"]) == expect
        if not cmp["units_ok"]:
            problems.append(f"{label}: {len(errs['plain'])} units, expected {expect}")
        cmp["clears_gate"] = bool(cmp["mde"] is not None and abs(cmp["mean"]) >= cmp["mde"])
        cmp["sign"] = "positive" if cmp["mean"] > 0 else "negative"
        res["per_fold"][label] = cmp

    res["pooled"] = compare(pooled_p, pooled_i)
    res["checks"] = {"problems": problems, "device_ok": device["gap_ok"] and device["census_ok"],
                     "pooled_units": len(pooled_p), "expected_pooled": BLOCKS * len(BANDS)}

    pos = [v for v in res["per_fold"].values() if v["sign"] == "positive" and v["clears_gate"]]
    neg = [v for v in res["per_fold"].values() if v["sign"] == "negative" and v["clears_gate"]]
    if problems or not res["checks"]["device_ok"]:
        verdict = "fold_device_broken"
    elif max(len(pos), len(neg)) >= 3:
        verdict = "direction_stable_positive" if len(pos) > len(neg) else "direction_stable_negative"
    else:
        verdict = "direction_unstable"
    signs = [v["sign"] for v in res["per_fold"].values()]
    res["verdict"] = {"word": verdict, "positive_clearing": len(pos),
                      "negative_clearing": len(neg), "signs": signs,
                      "below_gate_folds": [k for k, v in res["per_fold"].items()
                                           if not v["clears_gate"]],
                      "predicted": "direction_unstable with at least one opposite fold",
                      "prediction_holds": bool(verdict == "direction_unstable"
                                               and len(set(signs)) > 1)}
    res["seconds"] = round(time.time() - t0, 1)
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("lives %d | fit-band gap %.6f (ok=%s) | anchors %s (ok=%s)"
          % (len(rows) * 2, gap, device["gap_ok"], census_fit, device["census_ok"]))
    for label, v in res["per_fold"].items():
        print("%-10s d %+.6f [%+.6f,%+.6f] mde %.6f units %d/%d %s%s"
              % (label, v["mean"], v["ci95"][0], v["ci95"][1], v["mde"], v["n"],
                 v["blocks"], "GATE" if v["clears_gate"] else "below",
                 "" if v["units_ok"] else " UNITS-BAD"))
    p = res["pooled"]
    print("pooled     d %+.6f [%+.6f,%+.6f] mde %.6f units %d | perm p %.3f"
          % (p["mean"], p["ci95"][0], p["ci95"][1], p["mde"], p["n"], p["perm_p"]))
    print("signs", signs, "| verdict", verdict, "| prediction_holds",
          res["verdict"]["prediction_holds"])
    print("json", out_path, "|", res["seconds"], "s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
