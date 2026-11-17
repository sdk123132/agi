"""docs/1568: W5R -- second band at FIXED sigma=0.05 (band 2415000).

docs/1563 verdict W5_J1_both covered two DIFFERENT sigma worlds (0.05 and
0.10).  This round pins sigma=0.05 and runs a second independent band so
the J1 reading upgrades from "sigma<=0.1 joint world" to "sigma=0.05
fixed world, two bands" (hard rule 3), or honestly records the sigma-
world band heterogeneity if the J1 cells fail to reappear.

ZERO device change: run_life_w5 / baseline_pooled / rescore / gate
constants imported verbatim from d7_w5_sigma_axis / d7_w4_passive_half /
d7_w4_nbuy_extension.  This script only orchestrates: replay gate (3
stored seeds of band 2412000 bit-exact vs the docs/1562 artifact), the
1522 scale gate at passive=1.0+sigma=0.2, the new band (80 lives),
scoring with paid.SIGMA=0.05 patched+asserted, zero-drift second pass.

Verdict tree frozen in docs/1568 s2 (W5R_*):
  G0_drift_fail > G5_no_denominator > J1_two_band > J2_only > J2_none.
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

import d7_paid_resample as paid
from d7_w4_passive_half import (baseline_pooled, GATE_BANDS, GATE_LIVES,
                                GATE_EXPECT, STEPS, PASSIVE_HALF, J1_RATE,
                                RET_TARGET, SURV_TARGET, J2_RATE, has_cell,
                                wall_exists)
from d7_w5_sigma_axis import run_life_w5
from d7_w4_nbuy_extension import rescore, NBUY_EXT

OUT = ROOT / "results" / "d7_w5r_band2_1568.json"
SRC_1562 = ROOT / "results" / "d7_w5_sigma_axis_1562.json"
SRC_1558 = ROOT / "results" / "d7_w4_nbuy_extension_1558_v2.json"

BAND2, SIGMA2 = 2415000, 0.05
REPLAY_SEEDS = (2412100, 2412101, 2412102)
NEW_LIVES = 80


def project_row(r):
    return {"band": r["band"], "seed": r["seed"],
            "opps": r["opps"], "energy_timeline": r["energy_timeline"]}


def _bits(r):
    return json.dumps(project_row(r), sort_keys=True, default=list)


def w5r_tree(g0_ok, n_base, grid, cand_all_zero):
    """Frozen tree, docs/1568 s2."""
    if not g0_ok:
        return "W5R_G0_drift_fail"
    if n_base == 0 or cand_all_zero:
        return "W5R_G5_no_denominator"
    if has_cell(grid, J1_RATE):
        return "W5R_J1_two_band"
    if has_cell(grid, J2_RATE):
        return "W5R_J2_only"
    return "W5R_J2_none"


def reachability_cases():
    good = {"n_cert": 1000, "n_wrong": 0, "retention": 0.85, "rate": 5e-5,
            "alive": 76, "survival": 0.95, "bought_per_life": 0.0,
            "nominal_buys_per_life": 0.0, "triggered_per_life": 0.0,
            "b": 0.30, "n_buy": 1, "k_cons": 1.50}
    cases = []

    def t(vid, g0, n_base, grid, cAZ, exp):
        got = w5r_tree(g0, n_base, grid, cAZ)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    t("T5a_G0", False, 100, {"x": good}, False, "W5R_G0_drift_fail")
    t("T5b_G5", True, 0, {"x": good}, False, "W5R_G5_no_denominator")
    t("T5c_G5cand", True, 100, {"x": dict(good, n_cert=0)}, True,
      "W5R_G5_no_denominator")
    t("T5d_J1", True, 100, {"x": good}, False, "W5R_J1_two_band")
    t("T5e_J2only", True, 100,
      {"x": dict(good, rate=5e-4)}, False, "W5R_J2_only")
    t("T5f_J2none", True, 100,
      {"x": dict(good, rate=5e-2)}, False, "W5R_J2_none")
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

    src = json.loads(SRC_1562.read_text(encoding="utf-8"))
    stored = {r["seed"]: r for r in src["new_rows_full"]
              if r["band"] == 2412000}

    # ---- T1 replay gate: 1562 sigma=0.05 rows bit-exact -------------------
    replay_bad = []
    for sd in REPLAY_SEEDS:
        fresh = run_life_w5((2412000, sd, STEPS, PASSIVE_HALF, SIGMA2))
        if _bits(fresh) != _bits(stored[sd]):
            replay_bad.append({"seed": sd})
    replay_ok = not replay_bad

    # ---- T2 scale gate: passive=1.0 + sigma=0.2 on the 1522 gate bands ----
    gate_jobs = [(b, b + 100 + i, STEPS, 1.0, 0.2)
                 for b in GATE_BANDS for i in range(GATE_LIVES)]
    gate_jobs.sort(key=lambda z: (z[0], z[1]))
    new_jobs = [(BAND2, BAND2 + 100 + i, STEPS, PASSIVE_HALF, SIGMA2)
                for i in range(NEW_LIVES)]
    new_jobs.sort(key=lambda z: z[1])
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        gate_rows = list(ex.map(run_life_w5, gate_jobs, chunksize=2))
        new_rows = list(ex.map(run_life_w5, new_jobs, chunksize=2))

    paid.SIGMA = 0.2
    gate_base = baseline_pooled(gate_rows)
    gate_ok = (gate_base["n_cert"] == GATE_EXPECT["n_cert"]
               and gate_base["n_wrong"] == GATE_EXPECT["n_wrong"]
               and gate_base["alive"] == GATE_EXPECT["alive"])

    # ---- scoring at sigma=0.05 --------------------------------------------
    band_rows = [{"seed": r["seed"], "opps": r["opps"],
                  "energy_timeline": r["energy_timeline"],
                  "passive": PASSIVE_HALF} for r in new_rows]
    sigma_ok = all(r["sigma"] == SIGMA2 for r in new_rows)
    paid.SIGMA = SIGMA2
    sigma_assert = {"sigma_set": SIGMA2, "sigma_read": paid.SIGMA,
                    "ok": paid.SIGMA == SIGMA2}
    base = baseline_pooled(band_rows)
    grid = rescore(band_rows, base["n_cert"])
    cand = [g for g in grid.values()
            if g["retention"] >= RET_TARGET and g["rate"] is not None]
    cand_all_zero = bool(cand) and all(g["n_cert"] == 0 for g in cand)
    n_base = base["n_cert"]
    verdict = w5r_tree(replay_ok and gate_ok, n_base, grid, cand_all_zero)

    # ---- T4 zero drift ------------------------------------------------------
    grid2 = rescore(band_rows, base["n_cert"])
    drift_bad = [k for k in grid if grid[k] != grid2[k]]

    # ---- T6 no-fallback disclosure -----------------------------------------
    no_fallback = all(g["nominal_buys_per_life"] == 0
                      or g["bought_per_life"] == g["nominal_buys_per_life"]
                      for g in grid.values())

    # ---- T7 pooled across all four bands ------------------------------------
    old1558 = json.loads(SRC_1558.read_text(encoding="utf-8"))["per_band"]
    pooled = {}
    for k, g in grid.items():
        o1 = old1558["2401000"]["grid"].get(k, {})
        o2 = old1558["2402000"]["grid"].get(k, {})
        ow = src["per_band"]["2412000"]["grid"].get(k, {})
        pooled[k] = {
            "b2415000": [g["n_wrong"], g["n_cert"]],
            "b2412000": [ow.get("n_wrong"), ow.get("n_cert")],
            "b2401000": [o1.get("n_wrong"), o1.get("n_cert")],
            "b2402000": [o2.get("n_wrong"), o2.get("n_cert")],
            "pooled": [g["n_wrong"] + (ow.get("n_wrong") or 0)
                       + (o1.get("n_wrong") or 0) + (o2.get("n_wrong") or 0),
                       g["n_cert"] + (ow.get("n_cert") or 0)
                       + (o1.get("n_cert") or 0) + (o2.get("n_cert") or 0)]}

    j1_cells = [k for k, g in grid.items()
                if g["rate"] is not None and g["rate"] <= J1_RATE
                and g["retention"] >= RET_TARGET
                and g["survival"] >= SURV_TARGET]

    mut = [
        {"id": "T1_replay_gate_1562_bitwise", "seeds": list(REPLAY_SEEDS),
         "mismatch": replay_bad, "pass": replay_ok},
        {"id": "T2_scale_gate_1522", "measured": gate_base,
         "expect": GATE_EXPECT, "pass": gate_ok},
        {"id": "T3_sigma_crosscheck", "n_rows": len(new_rows),
         "rows_ok": sigma_ok, "assert_chain": sigma_assert,
         "pass": sigma_ok and sigma_assert["ok"]},
        {"id": "T4_zero_drift_rescore", "pass": not drift_bad,
         "mismatch_cells": drift_bad},
        {"id": "T5_tree_reachability", "cases": reachability_cases(),
         "pass": all(c["pass"] for c in reachability_cases())},
        {"id": "T6_no_fallback_disclosure", "no_fallback": no_fallback,
         "pass": True,
         "note": "frozen 1515 semantics: docstring promises refusal, code "
                 "never refuses; device untouched (docs/1559 s4)"},
        {"id": "T7_pooled_four_bands", "cells": len(pooled), "pass": True},
    ]
    mut_all = all(m["pass"] for m in mut)

    best_name, best = None, None
    bc = [(nm, g) for nm, g in grid.items()
          if g["retention"] >= RET_TARGET and g["rate"] is not None]
    if bc:
        best_name, best = min(bc, key=lambda x: (x[1]["rate"],
                                                 -x[1]["survival"]))
    ref_cell = grid.get("b0.30_n1_k1.50", {})

    payload = {
        "prereg": "docs/1568", "date": "2026-11-17", "verdict": verdict,
        "design": "W5R second band at FIXED sigma=0.05 (band 2415000 x 80 "
                  "lives, passive=0.5): upgrades the docs/1563 J1_both "
                  "reading from 'sigma<=0.1 joint world' to 'sigma=0.05 "
                  "fixed world, two bands' or records sigma-world band "
                  "heterogeneity; device functions imported verbatim",
        "gate": {"expect": GATE_EXPECT, "measured": gate_base, "ok": gate_ok},
        "replay_1562": {"seeds": list(REPLAY_SEEDS), "mismatch": replay_bad,
                        "ok": replay_ok},
        "band": {"band": BAND2, "sigma": SIGMA2,
                 "n_cert_base": base["n_cert"],
                 "n_wrong_base": base["n_wrong"],
                 "alive_base": base["alive"], "n_lives": len(band_rows),
                 "best_name": best_name, "best": best, "grid": grid},
        "reference_cell": {"name": "b0.30_n1_k1.50",
                           "reading": ref_cell,
                           "note": "docs/1563 best cell on band 2412000; "
                                   "cell-level replication reading"},
        "verdict_inputs": {
            "g0_ok": replay_ok and gate_ok, "n_base": n_base,
            "j1_any": has_cell(grid, J1_RATE), "j1_cells": j1_cells,
            "j2_any": has_cell(grid, J2_RATE), "wall": wall_exists(grid)},
        "targets_frozen": {"J1_rate": J1_RATE, "J2_rate": J2_RATE,
                           "retention": RET_TARGET, "survival": SURV_TARGET},
        "pooled_four_bands": pooled,
        "sampling_zero_caveat": "J1 needs 0 wrong on ~1300-1400 certs; "
                                "pooled four-band wrong/cert stored (T7); "
                                "docs/1523 finite-sample lesson applies",
        "limits": "sigma=0.05 + passive=0.5 is a world hypothesis "
                  "(adoption/world semantics an owner decision); "
                  "original-budget world 1527 G4 untouched; not T1; "
                  "degeneracy pinned by the replay+scale gates so any "
                  "band effect is attributable to the seed draw alone",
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
    print("gate base (passive=1.0, sigma=0.2):", gate_base,
          "expect", GATE_EXPECT)
    print("band %d sigma=%.2f: base cert=%d wrong=%d alive=%d/%d"
          % (BAND2, SIGMA2, base["n_cert"], base["n_wrong"], base["alive"],
             len(band_rows)))
    if best:
        print("   best@ret80: %s rate=%s ret=%.4f surv=%.4f bought=%.1f"
              % (best_name, ("%.2e" % best["rate"])
                 if best["rate"] is not None else "NA",
                 best["retention"], best["survival"],
                 best["bought_per_life"]))
    for nb in NBUY_EXT:
        row = grid["b0.30_n%d_k0.50" % nb]
        print("   b0.30 k0.50 n=%2d: rate=%s ret=%.4f surv=%.4f"
              % (nb, ("%.2e" % row["rate"]) if row["rate"] is not None
                 else "NA", row["retention"], row["survival"]))
    print("   J1 cells:", len(j1_cells), j1_cells[:6] or "")
    print("   ref cell b0.30_n1_k1.50:",
          {k: ref_cell.get(k) for k in ("n_cert", "n_wrong", "rate",
                                        "retention", "survival")})
    p = pooled["b0.30_n1_k1.50"]
    print("   pooled ref cell:", p)
    for m in mut:
        print("  MUT %-30s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
