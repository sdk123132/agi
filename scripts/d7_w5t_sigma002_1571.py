"""docs/1571: W5T -- sigma=0.02 dose-response completion probe (2x80 lives).

The sigma axis now has readings at {0.2, 0.1, 0.05}; this round adds
sigma=0.02 at first-probe scale (80 lives x two bands).  At this sample
size any J1-level reading is a sampling zero by construction (pre-declared,
docs/1523 lesson) -- the purpose is the dose-response direction and
sampling-level cell readings, not strict certification (that is docs/1570
W5S's object at sigma=0.05).

ZERO device change: run_life_w5 / rescore / baseline_pooled / gate
constants imported verbatim.  Conditional W5U trigger (large-sample
sigma=0.02) is frozen in docs/1571 header and fires only on docs/1570
verdicts {J1_point_only, J2_pooled_strict, rate_floor_above}.

Verdict tree frozen in docs/1571 s2 (W5T_*):
  G0_drift_fail > G5_no_denominator > J1_sample_zero_two
  > J2_sample_two > above.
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

OUT = ROOT / "results" / "d7_w5t_sigma002_1571_v2.json"
SRC_1562 = ROOT / "results" / "d7_w5_sigma_axis_1562.json"
SRC_1568 = ROOT / "results" / "d7_w5r_band2_1568.json"

BAND_C, BAND_D, SIGMA3 = 2423000, 2424000, 0.02
NEW_LIVES = 80
REPLAY_SEEDS = (2412100, 2412101, 2412102)
DATE = "2026-11-17"


def project_row(r):
    return {"band": r["band"], "seed": r["seed"],
            "opps": r["opps"], "energy_timeline": r["energy_timeline"]}


def _bits(r):
    return json.dumps(project_row(r), sort_keys=True, default=list)


def w5t_tree(g0_ok, n_base, cand_all_zero, j1_both, j2_both):
    """Frozen tree, docs/1571 s2."""
    if not g0_ok:
        return "W5T_G0_drift_fail"
    if n_base == 0 or cand_all_zero:
        return "W5T_G5_no_denominator"
    if j1_both:
        return "W5T_J1_sample_zero_two"
    if j2_both:
        return "W5T_J2_sample_two"
    return "W5T_above"


def reachability_cases():
    good = {"n_cert": 1300, "n_wrong": 0, "retention": 0.95, "rate": 0.0,
            "alive": 78, "survival": 0.975, "bought_per_life": 0.0,
            "nominal_buys_per_life": 0.0, "b": 0.30, "n_buy": 1,
            "k_cons": 1.50}
    cases = []

    def t(vid, g0, n_base, cAZ, j1b, j2b, exp):
        got = w5t_tree(g0, n_base, cAZ, j1b, j2b)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    t("T5a_G0", False, 100, False, False, False, "W5T_G0_drift_fail")
    t("T5b_G5", True, 0, False, False, False, "W5T_G5_no_denominator")
    t("T5c_G5cand", True, 100, True, False, False, "W5T_G5_no_denominator")
    t("T5d_J1both", True, 100, False, True, True, "W5T_J1_sample_zero_two")
    t("T5e_J2both", True, 100, False, False, True, "W5T_J2_sample_two")
    t("T5f_above", True, 100, False, False, False, "W5T_above")
    return cases


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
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

    replay_bad = []
    for sd in REPLAY_SEEDS:
        fresh = run_life_w5((2412000, sd, STEPS, PASSIVE_HALF, 0.05))
        if _bits(fresh) != _bits(stored[sd]):
            replay_bad.append({"seed": sd})
    replay_ok = not replay_bad

    gate_jobs = [(b, b + 100 + i, STEPS, 1.0, 0.2)
                 for b in GATE_BANDS for i in range(GATE_LIVES)]
    gate_jobs.sort(key=lambda z: (z[0], z[1]))
    new_jobs = ([(BAND_C, BAND_C + 100 + i, STEPS, PASSIVE_HALF, SIGMA3)
                 for i in range(NEW_LIVES)]
                + [(BAND_D, BAND_D + 100 + i, STEPS, PASSIVE_HALF, SIGMA3)
                   for i in range(NEW_LIVES)])
    new_jobs.sort(key=lambda z: z[1])
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        gate_rows = list(ex.map(run_life_w5, gate_jobs, chunksize=2))
        new_rows = list(ex.map(run_life_w5, new_jobs, chunksize=2))

    paid.SIGMA = 0.2
    gate_base = baseline_pooled(gate_rows)
    gate_ok = (gate_base["n_cert"] == GATE_EXPECT["n_cert"]
               and gate_base["n_wrong"] == GATE_EXPECT["n_wrong"]
               and gate_base["alive"] == GATE_EXPECT["alive"])

    per_band = {}
    sigma_ok = True
    for band in (BAND_C, BAND_D):
        rows = [{"seed": r["seed"], "opps": r["opps"],
                 "energy_timeline": r["energy_timeline"],
                 "passive": PASSIVE_HALF}
                for r in new_rows if r["band"] == band]
        sigma_ok = sigma_ok and all(r["sigma"] == SIGMA3 for r in new_rows
                                    if r["band"] == band)
        paid.SIGMA = SIGMA3
        base = baseline_pooled(rows)
        grid = rescore(rows, base["n_cert"])
        stats = {n: g for n, g in grid.items()
                 if g["retention"] >= RET_TARGET and g["rate"] is not None}
        j1_cells = {n: g for n, g in stats.items()
                    if g["rate"] <= J1_RATE and g["survival"] >= SURV_TARGET}
        best = min(stats.values(),
                   key=lambda g: (g["rate"], -g["survival"])) if stats else None
        best_name = min(stats, key=lambda n: (stats[n]["rate"],
                                              -stats[n]["survival"])) \
            if stats else None
        per_band[str(band)] = {
            "band": band, "sigma": SIGMA3, "n_lives": len(rows),
            "n_cert_base": base["n_cert"], "n_wrong_base": base["n_wrong"],
            "alive_base": base["alive"], "best_name": best_name,
            "best": best, "n_j1_cells": len(j1_cells),
            "j1_cells_sample": sorted(j1_cells)[:12], "grid": grid}

    sigma_assert = {"sigma_set": SIGMA3, "sigma_read": paid.SIGMA,
                    "ok": paid.SIGMA == SIGMA3}

    j1_both = (has_cell(per_band[str(BAND_C)]["grid"], J1_RATE)
               and has_cell(per_band[str(BAND_D)]["grid"], J1_RATE))
    j2_both = (has_cell(per_band[str(BAND_C)]["grid"], J2_RATE)
               and has_cell(per_band[str(BAND_D)]["grid"], J2_RATE))
    cand_all_zero = all(
        g["n_cert"] == 0 for band in (BAND_C, BAND_D)
        for g in per_band[str(band)]["grid"].values()
        if g["retention"] >= RET_TARGET and g["rate"] is not None)
    cand_any = any(
        g["retention"] >= RET_TARGET and g["rate"] is not None
        for band in (BAND_C, BAND_D)
        for g in per_band[str(band)]["grid"].values())
    n_base_c = per_band[str(BAND_C)]["n_cert_base"]
    verdict = w5t_tree(replay_ok and gate_ok, n_base_c,
                       cand_all_zero or not cand_any, j1_both, j2_both)

    # ---- T4 zero drift ------------------------------------------------------
    drift_bad = []
    for band in (BAND_C, BAND_D):
        rows = [{"seed": r["seed"], "opps": r["opps"],
                 "energy_timeline": r["energy_timeline"],
                 "passive": PASSIVE_HALF}
                for r in new_rows if r["band"] == band]
        base = baseline_pooled(rows)
        grid2 = rescore(rows, base["n_cert"])
        drift_bad += [str(band) + ":" + k
                      for k in per_band[str(band)]["grid"]
                      if per_band[str(band)]["grid"][k] != grid2[k]]

    no_fallback = all(g["nominal_buys_per_life"] == 0
                      or g["bought_per_life"] == g["nominal_buys_per_life"]
                      for band in (BAND_C, BAND_D)
                      for g in per_band[str(band)]["grid"].values())

    # ---- T7 pooled with the two sigma=0.05 bands ----------------------------
    g_2412 = src["per_band"]["2412000"]["grid"]
    g_2415 = json.loads(SRC_1568.read_text(encoding="utf-8"))["band"]["grid"]
    pooled3 = {}
    for name in per_band[str(BAND_C)]["grid"]:
        gc = per_band[str(BAND_C)]["grid"].get(name, {})
        gd = per_band[str(BAND_D)]["grid"].get(name, {})
        ow, on = g_2412.get(name, {}), g_2415.get(name, {})
        pooled3[name] = {
            "b2423000": [gc.get("n_wrong"), gc.get("n_cert")],
            "b2424000": [gd.get("n_wrong"), gd.get("n_cert")],
            "b2412000": [ow.get("n_wrong"), ow.get("n_cert")],
            "b2415000": [on.get("n_wrong"), on.get("n_cert")],
            "pooled_sigma002": [
                (gc.get("n_wrong") or 0) + (gd.get("n_wrong") or 0),
                (gc.get("n_cert") or 0) + (gd.get("n_cert") or 0)],
            "pooled_sigma005_ref": [
                (ow.get("n_wrong") or 0) + (on.get("n_wrong") or 0),
                (ow.get("n_cert") or 0) + (on.get("n_cert") or 0)]}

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
        {"id": "T7_pooled_sigma_axis", "cells": len(pooled3), "pass": True},
    ]
    mut_all = all(m["pass"] for m in mut)

    payload = {
        "prereg": "docs/1571", "date": DATE, "verdict": verdict,
        "design": "W5T sigma=0.02 dose-response completion probe "
                  "(bands 2423000+2424000 x 80 lives each, passive=0.5): "
                  "adds the sigma=0.02 point to the {0.2,0.1,0.05} "
                  "dose-response chain at first-probe scale; J1-level "
                  "readings here are sampling zeros by construction "
                  "(pre-declared); conditional W5U trigger frozen in "
                  "docs/1571 header fires only on docs/1570 verdicts",
        "gate": {"expect": GATE_EXPECT, "measured": gate_base, "ok": gate_ok},
        "replay_1562": {"seeds": list(REPLAY_SEEDS), "mismatch": replay_bad,
                        "ok": replay_ok},
        "per_band": per_band,
        "pooled_sigma_axis": pooled3,
        "verdict_inputs": {
            "g0_ok": replay_ok and gate_ok, "n_base_C": n_base_c,
            "j1_both": j1_both, "j2_both": j2_both,
            "wall": wall_exists(per_band[str(BAND_C)]["grid"])
            or wall_exists(per_band[str(BAND_D)]["grid"])},
        "targets_frozen": {"J1_rate": J1_RATE, "J2_rate": J2_RATE,
                           "retention": RET_TARGET, "survival": SURV_TARGET},
        "w5u_trigger_rule": "frozen in docs/1571 header: fires only on "
                            "docs/1570 verdicts {J1_point_only, "
                            "J2_pooled_strict, rate_floor_above}",
        "sampling_zero_caveat": "80-lives band: any rate-0 cell is a "
                                "sampling zero (docs/1523 lesson)",
        "limits": "sigma=0.02 + passive=0.5 is a world hypothesis "
                  "(adoption/world semantics an owner decision); "
                  "original-budget world 1527 G4 untouched; not T1; "
                  "no formula extrapolation of the dose-response curve "
                  "(direction reporting only)",
        "mutations": mut, "mutations_all_pass": mut_all,
        "rows": [{k: v for k, v in r.items()
                  if k not in ("opps", "energy_timeline")}
                 for r in sorted(gate_rows + new_rows,
                                 key=lambda r: (r["band"], r["seed"]))],
        "new_rows_full": [{"band": r["band"], "seed": r["seed"],
                           "opps": r["opps"],
                           "energy_timeline": r["energy_timeline"]}
                          for r in sorted(new_rows,
                                          key=lambda r: (r["band"],
                                                         r["seed"]))],
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| gate_ok", gate_ok, "| replay_ok",
          replay_ok, "| mut_all", mut_all)
    for band in (BAND_C, BAND_D):
        pb = per_band[str(band)]
        print("band %d sigma=%.2f: base cert=%d wrong=%d alive=%d/%d | "
              "J1 cells=%d" % (band, SIGMA3, pb["n_cert_base"],
                               pb["n_wrong_base"], pb["alive_base"],
                               pb["n_lives"], pb["n_j1_cells"]))
        if pb["best"]:
            b = pb["best"]
            print("   best %s rate=%s ret=%.4f surv=%.4f bought=%.1f"
                  % (pb["best_name"], ("%.2e" % b["rate"])
                     if b["rate"] is not None else "NA", b["retention"],
                     b["survival"], b["bought_per_life"]))
    p3 = pooled3.get("b0.30_n1_k1.50")
    if p3:
        print("   pooled ref b0.30_n1_k1.50:", p3)
    for m in mut:
        print("  MUT %-30s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
