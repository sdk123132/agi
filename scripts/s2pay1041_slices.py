"""docs/1042 appendix (secondary-queue S1): descriptive mechanism slices for
the power-payment band, cross-band readouts for the short6 oracle anomaly.

All descriptive, no gates (docs/1041 s5.5).  Sources: this round's main
product (seed_rows + l6_shadow_rows) plus the three prior mains (1028/1033
r2, 1037).  Questions:
  1. does the fourth band reproduce the phase-wise meal collapse (S vs shadow
     T, same seeds);
  2. when do the deaths happen (post-switch windows);
  3. the short6 oracle-v015 anomaly: fourth-band point estimate vs the three
     published bands (no gate, hard rule 10 wording untouched);
  4. coverage/discovered S vs shadow T (exploration effort preserved).

output: results/s2pay1041_slices.json
"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "results", "s2pay1041_main.json")
M_1031 = os.path.join(ROOT, "results", "s2formal1028_main_r2.json")
M_1034 = os.path.join(ROOT, "results", "s2hp1033_main_r2.json")
M_1037 = os.path.join(ROOT, "results", "s2arb1037_main.json")
OUT = os.path.join(ROOT, "results", "s2pay1041_slices.json")

FAMILIES = ["sparse_8", "sparse_short6"]
SEEDS = 1933
PHASES, SPP = 3, 100


def mean(xs):
    return round(sum(xs) / len(xs), 4) if xs else None


def main() -> int:
    d = json.load(open(MAIN, encoding="utf-8"))
    rows = d["seed_rows"]
    shadows = d["l6_shadow_rows"]
    idx = {(r["family"], r["seed"], r["cell"]): r for r in rows}
    sidx = {(r["family"], r["seed"], r["cell"]): r for r in shadows}
    out = {"registry": "docs/1042 appendix S1", "descriptive_only": True,
           "families": FAMILIES, "slices": {}}

    for fam in FAMILIES:
        sl = {}
        for cell in ("v015_S", "v014_S", "oracle_S"):
            arm = cell.rsplit("_", 1)[0]
            rs = [idx[(fam, s, cell)] for s in range(SEEDS)]
            rt = [sidx[(fam, s, arm + "_T")] for s in range(SEEDS)]
            sl[cell] = {
                "n": len(rs),
                "survival": {"S": mean([r["alive"] for r in rs]),
                             "T_shadow": mean([r["alive"] for r in rt])},
                "meals_per_phase": {
                    "S": [mean([r["meals_per_phase"][p] for r in rs]) for p in range(PHASES)],
                    "T_shadow": [mean([r["meals_per_phase"][p] for r in rt]) for p in range(PHASES)]},
                "phase_of_death_share": {
                    "S": [round(sum(1 for r in rs if r["death_step"] is not None
                                    and (r["death_step"] - 1) // SPP == p) / len(rs), 4)
                          for p in range(PHASES)],
                    "T_shadow": [round(sum(1 for r in rt if r["death_step"] is not None
                                           and (r["death_step"] - 1) // SPP == p) / len(rt), 4)
                                 for p in range(PHASES)]},
                "deaths_within_30_after_switch": {
                    "S": [sum(1 for r in rs if r["death_step"] is not None
                              and 100 < r["death_step"] <= 130),
                          sum(1 for r in rs if r["death_step"] is not None
                              and 200 < r["death_step"] <= 230)],
                    "T_shadow": [sum(1 for r in rt if r["death_step"] is not None
                                     and 100 < r["death_step"] <= 130),
                                 sum(1 for r in rt if r["death_step"] is not None
                                     and 200 < r["death_step"] <= 230)]},
                "coverage_end_mean": {
                    "S": mean([r["coverage_end"] for r in rs if r["coverage_end"] is not None]),
                    "T_shadow": mean([r["coverage_end"] for r in rt if r["coverage_end"] is not None])},
                "discovered_mean": {
                    "S": mean([r["discovered"] for r in rs if r["discovered"] is not None]),
                    "T_shadow": mean([r["discovered"] for r in rt if r["discovered"] is not None])},
            }
        out["slices"][fam] = sl

    # cross-band oracle anomaly readout (short6 focus; no gate)
    def oracle_diff(path: str, fam: str, cell: str) -> float:
        dd = json.load(open(path, encoding="utf-8"))
        m = {}
        for r in dd["seed_rows"]:
            if r["family"] == fam and r["cell"] in ("oracle_S", cell):
                m.setdefault(r["seed"], {})[r["cell"]] = int(bool(r["alive"]))
        seeds = sorted(m)
        return round(sum(m[s]["oracle_S"] - m[s][cell] for s in seeds) / len(seeds), 4)

    cross = {}
    for fam in FAMILIES:
        cross[fam] = {
            "oracle_minus_v015": {"1031": oracle_diff(M_1031, fam, "v015_S"),
                                  "1034": oracle_diff(M_1034, fam, "v015_S"),
                                  "1037": oracle_diff(M_1037, fam, "v015_S"),
                                  "1041": oracle_diff(MAIN, fam, "v015_S")},
            "oracle_minus_v014": {"1031": oracle_diff(M_1031, fam, "v014_S"),
                                  "1034": oracle_diff(M_1034, fam, "v014_S"),
                                  "1037": oracle_diff(M_1037, fam, "v014_S"),
                                  "1041": oracle_diff(MAIN, fam, "v014_S")},
        }
    out["cross_band_oracle_readout_no_gate"] = cross

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for fam in FAMILIES:
        for cell in ("v015_S", "v014_S", "oracle_S"):
            e = out["slices"][fam][cell]
            print(fam, cell, "S", e["survival"]["S"], "T_shadow", e["survival"]["T_shadow"],
                  "meals/S", e["meals_per_phase"]["S"])
    print("cross-band oracle readout:", json.dumps(cross["sparse_short6"]["oracle_minus_v015"]))
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
