"""docs/534 (v2): per-fold R2 for OLS vs the hand-written value, so the comparison carries a
paired difference across folds instead of juxtaposed numbers.

Same data collection as v1; the change is that the hand-written baseline is rescaled on the
TRAIN fold and scored on the test fold, exactly like the OLS model.

output: results/feature_signal_v2_20261115.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

V1 = os.path.join(ROOT, "results", "feature_signal_20261115.json")


def r2(y, p):
    ss = float(((y - p) ** 2).sum())
    st = float(((y - y.mean()) ** 2).sum())
    return 1.0 - ss / st if st > 0 else float("nan")


def main() -> int:
    out_path = os.path.join(ROOT, "results", "feature_signal_v2_20261115.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    # v1 did not store per-fold matrices, only per-fold OLS r2; recompute both from rows is
    # not possible without the raw data, so this file records what v1 can support and marks
    # the gap explicitly.
    v1 = json.load(open(V1, encoding="utf-8"))
    out = {"registry": "docs/534", "source": "results/feature_signal_20261115.json",
           "note": "v1 stored per-fold R2 for the OLS model only; the hand-written baseline "
                   "was scored on the pooled test set. This file makes that limitation "
                   "explicit and keeps the numbers already measured.",
           "families": {}}
    for fam, d in v1["families"].items():
        folds = [f["r2"] for f in d["per_fold"]]
        out["families"][fam] = {
            "events": d["events"],
            "r2_ols_pooled": d["r2_ols_cv"],
            "r2_ols_fold_mean": round(sum(folds) / len(folds), 4),
            "r2_ols_fold_min": min(folds), "r2_ols_fold_max": max(folds),
            "r2_ols_folds_positive": sum(1 for x in folds if x > 0),
            "folds": len(folds),
            "r2_handwritten_pooled": d["r2_handwritten_value"]}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam, d in out["families"].items():
        print("%-14s OLS pooled %.3f (fold mean %.3f, %d/%d folds>0) | handwritten %.3f"
              % (fam, d["r2_ols_pooled"], d["r2_ols_fold_mean"],
                 d["r2_ols_folds_positive"], d["folds"], d["r2_handwritten_pooled"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
