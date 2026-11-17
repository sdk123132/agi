"""docs/1560: W4R third-band replication of the W4N_J2 cell (b0.30_n8_k0.75).

docs/1559 verdict W4N_J2_one_band left the mandated follow-up: the J2 cell
exists on band 2402000 only (band 2401000 same-cell-family rate 1.65e-2,
20x worse).  Hard rule 3: single-band claims do not count.  This round runs
a THIRD independent band (2411000, 80 lives) in the same passive=0.5 world
and re-scores the frozen extended grid.

ZERO device change: run_life_w4 / baseline_pooled / has_cell / wall_exists
imported verbatim from d7_w4_passive_half (docs/1556); rescore / NBUY_EXT
imported verbatim from d7_w4_nbuy_extension (docs/1558).  This script only
orchestrates: double copy-fidelity gate (1522 expectation at passive=1.0 at
scale + 1556 3-seed bitwise replay), the new band, scoring, frozen tree.

Verdict tree frozen in docs/1560 s3 (W4R_*):
  G0_drift_fail > G5_no_denominator > J1_any > J2_cell_exact
      > J2_family_other > J2_none.

Honest boundaries (docs/1560 s6): band 2401000 is already negative, so the
best possible headline is "J2 appears on two independent bands, third band
negative keeps the heterogeneity warning" -- never "J2 established on two
independent bands" in the C4 sense.  passive=0.5 is a world hypothesis;
adoption is an owner decision.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from d7_w4_passive_half import (run_life_w4, baseline_pooled, GATE_BANDS,
                                GATE_LIVES, GATE_EXPECT, STEPS, PASSIVE_HALF,
                                J1_RATE, RET_TARGET, SURV_TARGET, J2_RATE,
                                has_cell, wall_exists)
from d7_w4_nbuy_extension import rescore, NBUY_EXT

OUT = ROOT / "results" / "d7_w4r_band3_1560.json"
SRC_1556 = ROOT / "results" / "d7_w4_passive_half_1556.json"
SRC_1558 = ROOT / "results" / "d7_w4_nbuy_extension_1558_v2.json"

BAND3 = 2411000
NEW_LIVES = 80
REPLAY_SEEDS = (2401100, 2401101, 2401102)   # first 3 stored seeds of 2401000
J2_CELL = "b0.30_n8_k0.75"


def project_row(r):
    return {"band": r["band"], "seed": r["seed"],
            "opps": r["opps"], "energy_timeline": r["energy_timeline"]}


def _bits(r):
    return json.dumps(project_row(r), sort_keys=True, default=list)


def w4r_tree(g0_ok, n_base, grid, cand_all_zero):
    """Frozen tree, docs/1560 s3.  Order = mutual-exclusion order."""
    if not g0_ok:
        return "W4R_G0_drift_fail"
    if n_base == 0 or cand_all_zero:
        return "W4R_G5_no_denominator"
    if has_cell(grid, J1_RATE):
        return "W4R_J1_any"
    cell = grid.get(J2_CELL)
    if (cell is not None and cell["rate"] is not None
            and cell["rate"] <= J2_RATE
            and cell["retention"] >= RET_TARGET
            and cell["survival"] >= SURV_TARGET):
        return "W4R_J2_cell_exact"
    if has_cell(grid, J2_RATE):
        return "W4R_J2_family_other"
    return "W4R_J2_none"


def reachability_cases():
    """R4: one synthetic case per frozen label (docs/1560 s4)."""
    good = {"n_cert": 1000, "n_wrong": 0, "retention": 0.85, "rate": 5e-5,
            "alive": 76, "survival": 0.95, "bought_per_life": 5.0,
            "nominal_buys_per_life": 5.0, "triggered_per_life": 5.0,
            "b": 0.30, "n_buy": 8, "k_cons": 0.75}
    cases = []

    def t(vid, g0, n_base, grid, cAZ, exp):
        got = w4r_tree(g0, n_base, grid, cAZ)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    t("R4a_G0", False, 100, {"x": good}, False, "W4R_G0_drift_fail")
    t("R4b_G5", True, 0, {"x": good}, False, "W4R_G5_no_denominator")
    t("R4c_G5cand", True, 100, {"x": dict(good, n_cert=0)}, True,
      "W4R_G5_no_denominator")
    t("R4d_J1", True, 100, {"x": good}, False, "W4R_J1_any")
    t("R4e_cell", True, 100,
      {J2_CELL: dict(good, rate=5e-4)}, False, "W4R_J2_cell_exact")
    t("R4f_family", True, 100,
      {"b0.35_n4_k1.00": dict(good, rate=5e-4, n_buy=4, k_cons=1.0)},
      False, "W4R_J2_family_other")
    t("R4g_none", True, 100,
      {"x": dict(good, rate=5e-2)}, False, "W4R_J2_none")
    return cases


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    try:
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass

    src = json.loads(SRC_1556.read_text(encoding="utf-8"))
    stored = {r["seed"]: r for r in src["new_rows_full"]
              if r["band"] == 2401000}

    # ---- R2 replay gate: 3 stored seeds of band 2401000, bitwise ---------
    replay_bad = []
    for sd in REPLAY_SEEDS:
        fresh = run_life_w4((2401000, sd, STEPS, PASSIVE_HALF))
        if _bits(fresh) != _bits(stored[sd]):
            replay_bad.append({"seed": sd})
    replay_ok = not replay_bad

    # ---- R1 gate: passive=1.0 on the 1522 gate bands (copy fidelity) -----
    gate_jobs = [(b, b + 100 + i, STEPS, 1.0)
                 for b in GATE_BANDS for i in range(GATE_LIVES)]
    gate_jobs.sort(key=lambda z: (z[0], z[1]))
    new_jobs = [(BAND3, BAND3 + 100 + i, STEPS, PASSIVE_HALF)
                for i in range(NEW_LIVES)]
    new_jobs.sort(key=lambda z: z[1])
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        gate_rows = list(ex.map(run_life_w4, gate_jobs, chunksize=2))
        new_rows = list(ex.map(run_life_w4, new_jobs, chunksize=2))

    gate_base = baseline_pooled(gate_rows)
    gate_ok = (gate_base["n_cert"] == GATE_EXPECT["n_cert"]
               and gate_base["n_wrong"] == GATE_EXPECT["n_wrong"]
               and gate_base["alive"] == GATE_EXPECT["alive"])

    # ---- scoring on band 3 ------------------------------------------------
    band_rows = [{"seed": r["seed"], "opps": r["opps"],
                  "energy_timeline": r["energy_timeline"],
                  "passive": PASSIVE_HALF} for r in new_rows]
    passive_ok = all(r["passive"] == PASSIVE_HALF for r in new_rows)
    base = baseline_pooled(band_rows)
    grid = rescore(band_rows, base["n_cert"])
    cand = [g for g in grid.values()
            if g["retention"] >= RET_TARGET and g["rate"] is not None]
    cand_all_zero = bool(cand) and all(g["n_cert"] == 0 for g in cand)
    n_base = base["n_cert"]
    verdict = w4r_tree(gate_ok and replay_ok, n_base, grid, cand_all_zero)

    # ---- R3 zero drift: second scoring pass bitwise ------------------------
    grid2 = rescore(band_rows, base["n_cert"])
    drift_bad = [k for k in grid if grid[k] != grid2[k]]

    # ---- R6 no-fallback disclosure (W6 semantics, docs/1559 s4) ------------
    no_fallback = all(g["nominal_buys_per_life"] == 0
                      or g["bought_per_life"] == g["nominal_buys_per_life"]
                      for g in grid.values())

    # ---- R7 sampling-zero pooled accounting across the three bands --------
    src2 = json.loads(SRC_1558.read_text(encoding="utf-8"))
    old_grids = {int(b): src2["per_band"][b]["grid"] for b in src2["per_band"]}
    pooled = {}
    for k, g in grid.items():
        o1 = old_grids[2401000].get(k, {})
        o2 = old_grids[2402000].get(k, {})
        pooled[k] = {
            "b3": [g["n_wrong"], g["n_cert"]],
            "b2401000": [o1.get("n_wrong"), o1.get("n_cert")],
            "b2402000": [o2.get("n_wrong"), o2.get("n_cert")],
            "pooled": [g["n_wrong"] + (o1.get("n_wrong") or 0)
                       + (o2.get("n_wrong") or 0),
                       g["n_cert"] + (o1.get("n_cert") or 0)
                       + (o2.get("n_cert") or 0)]}

    mut = [
        {"id": "R1_G0_gate_1522", "measured": gate_base,
         "expect": GATE_EXPECT, "pass": gate_ok},
        {"id": "R2_replay_1556_bitwise", "seeds": list(REPLAY_SEEDS),
         "mismatch": replay_bad, "pass": replay_ok},
        {"id": "R3_zero_drift_rescore", "pass": not drift_bad,
         "mismatch_cells": drift_bad},
        {"id": "R4_tree_reachability", "cases": reachability_cases(),
         "pass": all(c["pass"] for c in reachability_cases())},
        {"id": "R5_passive_crosscheck", "n_rows": len(new_rows),
         "pass": passive_ok},
        {"id": "R6_no_fallback_disclosure", "no_fallback": no_fallback,
         "pass": True,
         "note": "score_with_energy docstring promises purchase refusal at "
                 "zero energy; code never refuses (frozen 1515 semantics, "
                 "disclosed docs/1559 s4; device untouched)"},
        {"id": "R7_sampling_zero_pooled", "cells": len(pooled), "pass": True},
    ]
    mut_all = all(m["pass"] for m in mut)

    best_name, best = None, None
    bc = [(nm, g) for nm, g in grid.items()
          if g["retention"] >= RET_TARGET and g["rate"] is not None]
    if bc:
        best_name, best = min(bc, key=lambda x: (x[1]["rate"],
                                                 -x[1]["survival"]))

    payload = {
        "prereg": "docs/1560", "date": "2026-11-17", "verdict": verdict,
        "design": "W4R third-band replication of the W4N_J2 cell: band "
                  "2411000 x 80 lives in the passive=0.5 world; device "
                  "functions imported verbatim from d7_w4_passive_half / "
                  "d7_w4_nbuy_extension; extended grid n{1,3,4,8,16,32} x "
                  "b{0.30,0.35,0.40} x k{0.50..3.0}; double copy-fidelity "
                  "gate (1522 expectation at passive=1.0 + 1556 3-seed "
                  "bitwise replay)",
        "gate": {"expect": GATE_EXPECT, "measured": gate_base, "ok": gate_ok},
        "replay_1556": {"seeds": list(REPLAY_SEEDS), "mismatch": replay_bad,
                        "ok": replay_ok},
        "band3": {"n_cert_base": base["n_cert"],
                  "n_wrong_base": base["n_wrong"],
                  "alive_base": base["alive"], "n_lives": len(band_rows),
                  "best_name": best_name, "best": best, "grid": grid},
        "j2_cell": {"name": J2_CELL, "reading": grid.get(J2_CELL)},
        "verdict_inputs": {
            "gate_ok": gate_ok, "replay_ok": replay_ok, "n_base": n_base,
            "j1_any": has_cell(grid, J1_RATE),
            "j2_any": has_cell(grid, J2_RATE),
            "j2_cell_exact": bool(
                grid.get(J2_CELL) and grid[J2_CELL]["rate"] is not None
                and grid[J2_CELL]["rate"] <= J2_RATE
                and grid[J2_CELL]["retention"] >= RET_TARGET
                and grid[J2_CELL]["survival"] >= SURV_TARGET),
            "wall": wall_exists(grid),
            "three_band_j2_count": int(has_cell(grid, J2_RATE))
            + int(bool(any(has_cell(old_grids[b], J2_RATE)
                           for b in (2401000, 2402000))))},
        "targets_frozen": {"J1_rate": J1_RATE, "J2_rate": J2_RATE,
                           "retention": RET_TARGET, "survival": SURV_TARGET},
        "pooled_three_band": pooled,
        "sampling_zero_caveat": "J2 needs <=1 wrong on ~1400-1500 certs; "
                                "any rate<=1e-3 claim carries the docs/1523 "
                                "finite-sample lesson; pooled cross-band "
                                "wrong/cert stored in pooled_three_band",
        "limits": "band 2401000 already negative: best headline is 'J2 on "
                  "two of three bands, heterogeneity warning stands' (docs/"
                  "1560 s3 pre-declared reading); passive=0.5 is a world "
                  "hypothesis (1527 G4 untouched in the original-budget "
                  "world); adoption is an owner decision; no src change; "
                  "device functions imported verbatim",
        "mutations": mut, "mutations_all_pass": mut_all,
        "rows": [{k: v for k, v in r.items()
                  if k not in ("opps", "energy_timeline")}
                 for r in sorted(gate_rows + new_rows,
                                 key=lambda r: (r["band"], r["seed"]))],
        "new_rows_full": [{"band": r["band"], "seed": r["seed"],
                           "opps": r["opps"],
                           "energy_timeline": r["energy_timeline"]}
                          for r in sorted(new_rows,
                                          key=lambda r: r["seed"])],
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| gate_ok", gate_ok, "| replay_ok",
          replay_ok, "| mut_all", mut_all)
    print("gate base (passive=1.0):", gate_base, "expect", GATE_EXPECT)
    print("band %d passive=0.5: base cert=%d wrong=%d alive=%d/%d"
          % (BAND3, base["n_cert"], base["n_wrong"], base["alive"],
             len(band_rows)))
    if best:
        print("   best@ret80: %s rate=%s ret=%.4f surv=%.4f bought=%.1f/%.1f"
              % (best_name, ("%.2e" % best["rate"])
                 if best["rate"] is not None else "NA",
                 best["retention"], best["survival"],
                 best["bought_per_life"], best["nominal_buys_per_life"]))
    for nb in NBUY_EXT:
        row = grid["b0.30_n%d_k0.50" % nb]
        print("   b0.30 k0.50 n=%2d: rate=%s ret=%.4f surv=%.4f"
              % (nb, ("%.2e" % row["rate"]) if row["rate"] is not None
                 else "NA", row["retention"], row["survival"]))
    j2c = [k for k, g in grid.items()
           if g["rate"] is not None and g["rate"] <= J2_RATE
           and g["retention"] >= RET_TARGET and g["survival"] >= SURV_TARGET]
    print("   J2 cells:", j2c or "none")
    print("   J2 cell %s:" % J2_CELL,
          {k: grid[J2_CELL][k] for k in ("n_cert", "n_wrong", "rate",
                                         "retention", "survival")})
    for m in mut:
        print("  MUT %-28s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
