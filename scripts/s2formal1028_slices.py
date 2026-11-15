"""docs/1029 appendix (secondary-queue S1): mechanism slices for the drift bite.

All descriptive, no gates - docs/1028 s5 P5 scope.  Questions:
  1. which phase carries the meal drop (stale-belief re-discovery cost);
  2. when do the extra deaths happen (right after a switch = shock timing);
  3. does the agent still cover ground in S (exploration effort preserved) -
     coverage_end / discovered S vs T on the same seeds;
  4. re-discovery latency proxy: meals in the first 30 steps after each switch
     (S) vs the same windows of the static twin (T).

The device does not carry per-leg move attribution, so "exploration leg vs
belief drag" is cut at the resolution these fields allow; the limit is stated
in docs/1029.

output: results/s2formal1028_mechanism_slices.json
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "results", "s2formal1028_main_r2.json")
OUT = os.path.join(ROOT, "results", "s2formal1028_mechanism_slices.json")

FAMILIES = ["sparse_8", "sparse_short6"]
SEEDS = 200
PHASES, SPP = 3, 100
AGENT_CELLS = ("v015_S", "v014_S", "v015_T", "v014_T")


def mean(xs):
    return round(sum(xs) / len(xs), 4) if xs else None


def main() -> int:
    d = json.load(open(MAIN, encoding="utf-8"))
    rows = d["seed_rows"]
    idx = {(r["family"], r["seed"], r["cell"]): r for r in rows}
    out = {"registry": "docs/1029 appendix S1", "descriptive_only": True,
           "cells": AGENT_CELLS, "families": FAMILIES, "slices": {}}

    for fam in FAMILIES:
        sl = {}
        for cell in AGENT_CELLS:
            arm, proto = cell.rsplit("_", 1)
            twin = idx and f"{arm}_T"
            rs = [idx[(fam, s, cell)] for s in range(SEEDS)]
            rt = [idx[(fam, s, f"{arm}_T")] for s in range(SEEDS)]
            e = {
                "n": len(rs),
                "survival": {"S": mean([r["alive"] for r in rs]),
                             "T": mean([r["alive"] for r in rt])},
                "meals_per_phase": {
                    "S": [mean([r["meals_per_phase"][p] for r in rs]) for p in range(PHASES)],
                    "T": [mean([r["meals_per_phase"][p] for r in rt]) for p in range(PHASES)]},
                "phase_of_death_share": {
                    "S": [round(sum(1 for r in rs if r["death_step"] is not None
                                    and (r["death_step"] - 1) // SPP == p) / len(rs), 4)
                          for p in range(PHASES)],
                    "T": [round(sum(1 for r in rt if r["death_step"] is not None
                                    and (r["death_step"] - 1) // SPP == p) / len(rt), 4)
                          for p in range(PHASES)]},
                "deaths_within_30_after_switch": {
                    # window (100,130] and (200,230] of step time
                    "S": [sum(1 for r in rs if r["death_step"] is not None
                              and 100 < r["death_step"] <= 130),
                          sum(1 for r in rs if r["death_step"] is not None
                              and 200 < r["death_step"] <= 230)],
                    "T": [sum(1 for r in rt if r["death_step"] is not None
                              and 100 < r["death_step"] <= 130),
                          sum(1 for r in rt if r["death_step"] is not None
                              and 200 < r["death_step"] <= 230)]},
                "coverage_end_mean": {"S": mean([r["coverage_end"] for r in rs if r["coverage_end"] is not None]),
                                      "T": mean([r["coverage_end"] for r in rt if r["coverage_end"] is not None])},
                "discovered_mean": {"S": mean([r["discovered"] for r in rs if r["discovered"] is not None]),
                                    "T": mean([r["discovered"] for r in rt if r["discovered"] is not None])},
                "early_post_switch_meals_30": {
                    # S: meals in the first 30 steps after each switch cannot be
                    # recovered from 100-step bins; use the phase-1/2 bin means
                    # as the coarse proxy and say so in docs/1029.
                    "note": "phase bins only; 30-step windows not instrumented"},
            }
            sl[cell] = e
        out["slices"][fam] = sl

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for fam in FAMILIES:
        for cell in ("v014_S", "v015_S"):
            e = out["slices"][fam][cell]
            print(f"{fam:13s} {cell:7s} surv S/T {e['survival']['S']:.3f}/{e['survival']['T']:.3f}"
                  f" | meals/ph S {e['meals_per_phase']['S']} T {e['meals_per_phase']['T']}"
                  f" | deaths ph S {e['phase_of_death_share']['S']} T {e['phase_of_death_share']['T']}"
                  f" | cov S/T {e['coverage_end_mean']['S']}/{e['coverage_end_mean']['T']}")
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
