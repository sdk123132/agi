"""docs/248: sweep the target budget. Transfer can only pay off when target data
is scarce, so k in {1,2,5,10} lives for the head, fixed 10-life eval set per cell.

Reuses the docs/240 feature/label definitions. Ridge lambda fixed at 1.0.

output: results/transfer_budget_sweep_20261107.json
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "scripts", "src"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

from _scratch_240_entity_signal import collect          # noqa: E402
from _scratch_242_stage1 import collect_family, pca_fit, pca_apply, ridge_fit, ridge_pred, r2  # noqa: E402

SRC_SEEDS = [950_100 + i for i in range(40)]
TARGETS = [("A", "sense_long", 949_100), ("A", "sparse_short6", 949_100),
           ("B", "sense_long", 949_600), ("B", "sparse_short6", 949_600)]
BUDGETS = [1, 2, 5, 10]
N_TGT = 20
DIM, LAM = 8, 1.0


def main() -> int:
    Xs, ys = [], []
    for s in SRC_SEEDS:
        X, y, _ = collect(s)
        if len(y):
            Xs.append(X); ys.append(y)
    Xsrc, ysrc = np.vstack(Xs), np.concatenate(ys)
    mu_s, W_s = pca_fit(Xsrc, DIM)
    rng = np.random.default_rng(20261107)
    W_rand, _ = np.linalg.qr(rng.normal(size=(10, DIM)))

    per_cell = {}
    for band, fam, base in TARGETS:
        seeds = [base + i for i in range(N_TGT)]
        eval_seeds = seeds[N_TGT // 2:]
        Xe, ye = [], []
        for s in eval_seeds:
            X, y, _ = collect_family(fam, s)
            if len(y):
                Xe.append(X); ye.append(y)
        Xe, ye = np.vstack(Xe), np.concatenate(ye)

        curve = {}
        for k in BUDGETS:
            Xf, yf = [], []
            for s in seeds[:k]:
                X, y, _ = collect_family(fam, s)
                if len(y):
                    Xf.append(X); yf.append(y)
            Xf, yf = np.vstack(Xf), np.concatenate(yf)
            if len(yf) < 5:
                continue
            arms = {}
            arms["transfer"] = r2(ye, ridge_pred(
                ridge_fit(pca_apply(mu_s, W_s, Xf), yf, LAM), pca_apply(mu_s, W_s, Xe)))
            mu_t, W_t = pca_fit(Xf, DIM)
            arms["scratch"] = r2(ye, ridge_pred(
                ridge_fit(pca_apply(mu_t, W_t, Xf), yf, LAM), pca_apply(mu_t, W_t, Xe)))
            arms["random"] = r2(ye, ridge_pred(
                ridge_fit(Xf @ W_rand, yf, LAM), Xe @ W_rand))
            arms["margin"] = arms["transfer"] - max(arms["scratch"], arms["random"])
            arms["fit_samples"] = int(len(yf))
            curve[str(k)] = arms
        per_cell[f"{band}|{fam}"] = curve

    small = [0, 2]
    cells_pass = 0
    for cell, curve in per_cell.items():
        ok = all(curve.get(str(k), {}).get("margin", -9) >= 0.05 for k in (1, 2))
        curve["_T2_cell_pass"] = bool(ok)
        cells_pass += int(ok)

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "registry": "docs/248",
        "design": {"source_lives": len(SRC_SEEDS), "dim": DIM, "lambda": LAM,
                   "budgets": BUDGETS, "eval_lives_per_cell": N_TGT // 2,
                   "cells": [f"{b}|{f}" for b, f, _ in TARGETS]},
        "per_cell": per_cell,
        "T2": {"criterion": "margin>=0.05 at k=1 and k=2 in at least 3 of 4 cells",
               "cells_passing": cells_pass, "cells_total": len(per_cell),
               "pass": cells_pass >= 3},
    }
    payload["verdict"] = ("sample-efficiency transfer present" if payload["T2"]["pass"]
                          else "no sample-efficiency transfer")
    out = ROOT / "results" / "transfer_budget_sweep_20261107.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    for cell, curve in per_cell.items():
        row = " ".join(f"k{k}:{curve[str(k)]['margin']:+.3f}" for k in BUDGETS if str(k) in curve)
        print(f"{cell:22s} {row}  T2cell={curve['_T2_cell_pass']}")
    print("T2", payload["T2"], "->", payload["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
