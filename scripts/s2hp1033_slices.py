"""docs/1034 appendix: descriptive mechanism slices for the high-power retest.

All descriptive, no gates - docs/1033 s5 scope.  Questions:
  1. does the reset arm erase the post-switch meal collapse that the carry arm
     shows (meals_per_phase, S protocol, same seeds);
  2. when do the deaths happen (phase shares, 30-step post-switch windows);
  3. does the reset agent cover ground / discover like the carry agent
     (coverage_end / discovered of the FINAL agent only for v015r_S - semantics
     documented in docs/1033 s2.2);
  4. R0 replenishment fingerprint at the slice level (meals_per_phase of *_R).

output: results/s2hp1033_slices.json
"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "results", "s2hp1033_main_r2.json")
OUT = os.path.join(ROOT, "results", "s2hp1033_slices.json")

FAMILIES = ["sparse_8", "sparse_short6"]
SEEDS = 1600
PHASES, SPP = 3, 100
CELLS = ("v015_S", "v014_S", "v015r_S", "oracle_S", "v015_R", "v014_R")


def mean(xs):
    return round(sum(xs) / len(xs), 4) if xs else None


def main() -> int:
    d = json.load(open(MAIN, encoding="utf-8"))
    rows = d["seed_rows"]
    idx = {(r["family"], r["seed"], r["cell"]): r for r in rows}
    out = {"registry": "docs/1034 appendix", "descriptive_only": True,
           "cells": CELLS, "families": FAMILIES, "slices": {}}

    for fam in FAMILIES:
        sl = {}
        for cell in CELLS:
            rs = [idx[(fam, s, cell)] for s in range(SEEDS)]
            e = {
                "n": len(rs),
                "survival": mean([r["alive"] for r in rs]),
                "meals_per_phase": [mean([r["meals_per_phase"][p] for r in rs])
                                    for p in range(PHASES)],
                "phase_of_death_share": [
                    round(sum(1 for r in rs if r["death_step"] is not None
                              and (r["death_step"] - 1) // SPP == p) / len(rs), 4)
                    for p in range(PHASES)],
                "deaths_within_30_after_switch": [
                    sum(1 for r in rs if r["death_step"] is not None
                        and 100 < r["death_step"] <= 130),
                    sum(1 for r in rs if r["death_step"] is not None
                        and 200 < r["death_step"] <= 230)],
                "coverage_end_mean": (None if cell == "oracle_S" else
                                      mean([r["coverage_end"] for r in rs])),
                "discovered_mean": (None if cell == "oracle_S" else
                                    mean([r["discovered"] for r in rs])),
                "blocks_all_mean": (None if cell == "oracle_S" else
                                    mean([r["blocks_all"] or 0 for r in rs])),
                "reset_discovered_before_mean": (
                    None if cell != "v015r_S" else
                    mean([m["discovered_before"] for r in rs for m in r["resets"]])),
                "reset_cells_before_mean": (
                    None if cell != "v015r_S" else
                    mean([m["cells_before"] for r in rs for m in r["resets"]])),
                "note": ("v015r_S coverage/discovered/blocks describe the FINAL "
                         "(phase-2) agent only - docs/1033 s2.2"),
            }
            sl[cell] = e
        out["slices"][fam] = sl

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for fam in FAMILIES:
        for cell in ("v015_S", "v015r_S", "v015_R"):
            e = out["slices"][fam][cell]
            print(f"{fam:13s} {cell:7s} surv {e['survival']:.3f}"
                  f" | meals/ph {e['meals_per_phase']}"
                  f" | deaths ph {e['phase_of_death_share']}")
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
