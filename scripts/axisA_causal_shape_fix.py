"""docs/696 correction: classify the margin dose from the stored run instead of from an
argmax that a floating-point tie could decide.

The first pass took argmax over all five arms; margins 0.10 and 0.20 both came out at
+0.0547 and the tie was broken by dict order, which labelled the curve "margin_irrelevant"
even though 0.20 alone is significant.  The rule here is: no significant arm means
irrelevant, otherwise take the best among the significant arms.

reads:  results/axisA_causal_decomp_20261119.json
writes: results/axisA_causal_decomp_20261119_b.json
"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "results", "axisA_causal_decomp_20261119.json")
DST = os.path.join(ROOT, "results", "axisA_causal_decomp_20261119_b.json")


def sig(s):
    return bool(s["ci95"][0] > 0 or s["ci95"][1] < 0)


def main() -> int:
    if os.path.exists(DST):
        print("REFUSING to overwrite", DST)
        return 2
    d = json.load(open(SRC, encoding="utf-8"))
    dose = d["dose"]
    sig_arms = {k: v for k, v in dose.items() if sig(v)}
    top = max(dose, key=lambda k: dose[k]["mean"])
    ties = [k for k in dose if abs(dose[k]["mean"] - dose[top]["mean"]) < 5e-5]
    if not sig_arms:
        shape = "margin_irrelevant"
        where = None
    else:
        best = max(sig_arms, key=lambda k: sig_arms[k]["mean"])
        where = float(best[1:])
        shape = ("interior_peak" if where in (0.15, 0.20, 0.25)
                 else "edge_low" if where == min(float(k[1:]) for k in dose)
                 else "edge_high")
    out = {"registry": "docs/696 (correction)", "source": os.path.basename(SRC),
           "dose": dose,
           "dose_top_by_mean": top, "dose_top_ties": ties,
           "dose_significant": sorted(sig_arms),
           "dose_shape": shape, "dose_shape_margin": where,
           "cells": d["cells"], "verdict": d["verdict"],
           "mediators": d["mediators"],
           "note": "shape recomputed from stored arms; selection is on significance first, "
                   "then magnitude, so a tie at the top cannot flip the label"}
    json.dump(out, open(DST, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("significant arms:", sorted(sig_arms) or "none")
    print("top by mean:", top, "ties:", ties)
    print("shape ->", shape, "at", where)
    print("json", DST)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
