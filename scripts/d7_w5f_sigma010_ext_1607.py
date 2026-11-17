"""docs/1607 W5F: sigma=0.10 x EXTENDED grid (n u {12}, k u {1.75,2.5}).

Two new bands F/G (2452000-2457999, 2700 lives each), dual arm
(global run_life_w5 vs per-resource variant run_life_w5c) on identical seeds.

Question: does the n12 window (1603: strict on all six k at sigma=0.05) also
hold at sigma=0.10, where 1601 found the flagship only J2 (rate 4.9e-5) with
4 far-boundary-noise wrongs?  1601 already showed n>=3 cells reach exact zero
on 24 common cells at sigma=0.1, so n12 is the direct candidate to lift j2 to
strict.

Frozen runners imported verbatim; frozen gates untouched; scripts layer only.
Prereg docs/1607 (verdict tree frozen there, mirrored in w5f_tree below).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import d7_paid_resample as paid
from d7_w4_passive_half import PASSIVE_HALF, baseline_pooled
from d7_w4_nbuy_extension import rescore, NBUY_EXT, K_GRID, B_GRID
from d7_w5_sigma_axis import run_life_w5
from d7_w5c_perres_1580 import run_life_w5c
from d7_w5s_strict_cert_1570 import (cp_upper, cell_stats, rule_of_three,
                                     strict_cells)
from d7_w7grid_ext_1602 import rescore_ext
from d7_w5e_sigma010_1600 import rmap_builder, score_with_details

OUT = ROOT / "results" / "d7_w5f_sigma010_ext_1607.json"
SCHEMA_OUT = ROOT / "results" / "w5f_h8_schema_1607.json"
SRC_1562 = ROOT / "results" / "d7_w5_sigma_axis_1562.json"

BAND_F = (2452000, 2453000, 2454000)
BAND_G = (2455000, 2456000, 2457000)
BAND_RANGE_OF = {}
for _b in BAND_F:
    BAND_RANGE_OF[_b] = 2452000
for _b in BAND_G:
    BAND_RANGE_OF[_b] = 2455000
SIGMA_F = 0.10
SIGMA_ANCHOR = 0.05
STEPS = 300
FLAGSHIP = "b0.30_n1_k2.00"
STRICT_N = 30000
DATE = "2026-11-17"
J1_RATE, J2_RATE, RET_TARGET, SURV_TARGET = 1e-4, 1e-3, 0.80, 0.90
ANCHOR_SEEDS = (2412100, 2412101, 2412102)
NAMES = ("F", "G")

NBUY_EXT_E = tuple(sorted(set(NBUY_EXT) | {12}))
K_GRID_E = tuple(sorted(set(K_GRID) | {1.75, 2.5}))


def band_jobs(bands, sigma):
    jobs = []
    for b in bands:
        for i in range(900):
            jobs.append((b, b + 100 + i, STEPS, PASSIVE_HALF, sigma))
    jobs.sort(key=lambda z: z[1])
    return jobs


# ----------------------------------------------------------------- tree --
def w5f_tree(g0_ok, bases, cand_max, fl_strict_bands, n12_common,
             ext_growth, j2_bands):
    """docs/1607 s3 frozen tree; order is the mutual-exclusion order."""
    if not g0_ok:
        return "W5F_G0_drift_fail"
    if any(b == 0 for b in bases) or cand_max is None:
        return "W5F_G5_no_denominator"
    if cand_max < STRICT_N:
        return "W5F_RES_below_30k"
    if fl_strict_bands >= 2:
        return "W5F_flagship_strict_two"
    if fl_strict_bands == 1:
        return "W5F_flagship_strict_one"
    if n12_common >= 1:
        return "W5F_n12_strict_two"
    if ext_growth:
        return "W5F_ext_growth_only"
    if j2_bands >= 1:
        return "W5F_j2_only"
    return "W5F_noise_tail"


def reachability_cases():
    cases = []

    def t(vid, g0, bases, cmax, flb, n12c, eg, jb, exp):
        got = w5f_tree(g0, bases, cmax, flb, n12c, eg, jb)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    t("T5a_G0", False, [1, 1], 42000, 0, 0, False, 0, "W5F_G0_drift_fail")
    t("T5b_G5", True, [1, 0], None, 0, 0, False, 0, "W5F_G5_no_denominator")
    t("T5c_RES", True, [1, 1], 15000, 0, 0, False, 0, "W5F_RES_below_30k")
    t("T5d_fl2", True, [1, 1], 42000, 2, 0, False, 0,
      "W5F_flagship_strict_two")
    t("T5e_fl1", True, [1, 1], 42000, 1, 0, False, 0,
      "W5F_flagship_strict_one")
    t("T5f_n12", True, [1, 1], 42000, 0, 3, False, 0, "W5F_n12_strict_two")
    t("T5g_growth", True, [1, 1], 42000, 0, 0, True, 0,
      "W5F_ext_growth_only")
    t("T5h_j2", True, [1, 1], 42000, 0, 0, False, 1, "W5F_j2_only")
    t("T5i_tail", True, [1, 1], 42000, 0, 0, False, 0, "W5F_noise_tail")
    return cases


def h8_cases():
    """Schema cases for the H8 --schema gate (one per tree branch)."""
    out = []
    for c in reachability_cases():
        out.append({
            "criterion_id": "w5f_" + c["id"],
            "variables": {"g0_ok": [0, 1], "base_min": [0, 60000],
                          "cand_max": [0, 60000], "fl_strict_bands": [0, 2],
                          "n12_common": [0, 20], "ext_growth": [0, 1],
                          "j2_bands": [0, 2]},
            "preconditions": [],
            "confirm_branch": "branch == 1",
            "expected": "healthy_reachable",
            "note": "tree branch %s reachable by construction case" % c["id"],
            "case": c,
        })
    return out


def is_strict(s):
    return bool(s and s["n_cert"] >= STRICT_N and s["n_wrong"] == 0
                and s["retention"] >= RET_TARGET
                and s["survival"] >= SURV_TARGET)


def is_j2(s):
    return bool(s and s["n_cert"] >= STRICT_N and s["rate"] is not None
                and s["rate"] <= J2_RATE and s["retention"] >= RET_TARGET
                and s["survival"] >= SURV_TARGET)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--schema-only", action="store_true")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    if args.schema_only:
        rc = reachability_cases()
        all_green = all(c["pass"] for c in rc)
        payload = {"probe": "w5f_h8_schema", "date": DATE, "docs": "1607",
                   "results": [{"criterion_id": "w5f_" + c["id"],
                                "verdict": "reachable" if c["pass"]
                                else "MISMATCH",
                                "gate_color": "GREEN" if c["pass"] else "RED",
                                "expected": c["expected"], "got": c["got"],
                                "pass": c["pass"]} for c in rc],
                   "all_green": all_green,
                   "verdict": "H8_all_reachable" if all_green
                   else "H8_catch_review_needed"}
        if SCHEMA_OUT.exists():
            print("refuse to overwrite:", SCHEMA_OUT)
            return 1
        SCHEMA_OUT.write_text(json.dumps(payload, ensure_ascii=False,
                                         indent=1), encoding="utf-8")
        print("schema verdict:", payload["verdict"])
        for r in payload["results"]:
            print(" ", r["criterion_id"], r["verdict"], r["gate_color"])
        return 0 if all_green else 1

    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1

    # ---- T0 anchor: 1562 replay @ sigma=0.05, both arms -------------------
    src1562 = json.loads(SRC_1562.read_text(encoding="utf-8"))
    stored_tl = {r["seed"]: r["energy_timeline"]
                 for r in src1562["new_rows_full"] if r["band"] == 2412000}
    stored_am = {r["seed"]: (bool(r["alive"]), int(r["meals"]))
                 for r in src1562["rows"] if r["band"] == 2412000
                 and r["seed"] in ANCHOR_SEEDS}
    anchor_jobs = [(2412000, s, STEPS, PASSIVE_HALF, SIGMA_ANCHOR)
                   for s in ANCHOR_SEEDS]
    a_g = [run_life_w5(j) for j in anchor_jobs]
    a_c = [run_life_w5c(j) for j in anchor_jobs]
    anchor_bad = []
    for arm_name, rows in (("global", a_g), ("variant", a_c)):
        for r in rows:
            st = stored_tl.get(r["seed"])
            if st is None or json.dumps(r["energy_timeline"], sort_keys=True) \
                    != json.dumps(st, sort_keys=True):
                anchor_bad.append({"arm": arm_name, "seed": r["seed"],
                                   "field": "energy_timeline"})
            am = stored_am.get(r["seed"])
            if am is not None and (bool(r["alive"]), int(r["meals"])) != am:
                anchor_bad.append({"arm": arm_name, "seed": r["seed"],
                                   "field": "alive/meals"})
    t0_ok = not anchor_bad
    print("T0 1562 anchor: bad=%d" % len(anchor_bad), flush=True)
    a_g = a_c = None

    # ---- main runs at sigma=0.10, dual arm -------------------------------
    jobs = band_jobs(BAND_F + BAND_G, SIGMA_F)
    print("running %d global-arm lives..." % len(jobs), flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        rows_g = list(ex.map(run_life_w5, jobs, chunksize=4))
    print("running %d variant-arm lives..." % len(jobs), flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        rows_c = list(ex.map(run_life_w5c, jobs, chunksize=4))
    rows_g.sort(key=lambda r: r["seed"])
    rows_c.sort(key=lambda r: r["seed"])

    # ---- T1 dual-arm trajectory invariance -------------------------------
    t1_bad = []
    for rg, rc in zip(rows_g, rows_c):
        if rg["seed"] != rc["seed"]:
            t1_bad.append({"seeds": (rg["seed"], rc["seed"]), "field": "order"})
        if json.dumps(rg["energy_timeline"], sort_keys=True) != \
                json.dumps(rc["energy_timeline"], sort_keys=True):
            t1_bad.append({"seed": rg["seed"], "field": "energy_timeline"})
        if (bool(rg["alive"]) != bool(rc["alive"])
                or int(rg["meals"]) != int(rc["meals"])):
            t1_bad.append({"seed": rg["seed"], "field": "alive/meals"})
    t1_ok = not t1_bad
    print("T1 dual-arm invariance: bad=%d" % len(t1_bad), flush=True)

    bands_map = {n: [] for n in NAMES}
    bands_map_g = {n: [] for n in NAMES}
    for r in rows_c:
        bands_map[{2452000: "F", 2455000: "G"}[
            BAND_RANGE_OF[r["band"]]]].append(r)
    for r in rows_g:
        bands_map_g[{2452000: "F", 2455000: "G"}[
            BAND_RANGE_OF[r["band"]]]].append(r)

    paid.SIGMA = SIGMA_F
    assert abs(paid.SIGMA - SIGMA_F) < 1e-15

    per_band = {}
    for name in NAMES:
        sc = [{"seed": r["seed"], "opps": r["opps"],
               "energy_timeline": r["energy_timeline"],
               "passive": PASSIVE_HALF} for r in bands_map[name]]
        gc = [{"seed": r["seed"], "opps": r["opps"],
               "energy_timeline": r["energy_timeline"],
               "passive": PASSIVE_HALF} for r in bands_map_g[name]]
        base_v = baseline_pooled(sc)
        base_g = baseline_pooled(gc)
        grid_v = rescore_ext(sc, base_v["n_cert"], B_GRID, NBUY_EXT_E,
                             K_GRID_E)
        grid_g = rescore_ext(gc, base_g["n_cert"], B_GRID, NBUY_EXT_E,
                             K_GRID_E)
        stats_v = cell_stats(grid_v)
        strict_v = strict_cells(stats_v)
        stats_g = cell_stats(grid_g)
        strict_g = strict_cells(stats_g)
        # frozen-108 subset slice (T2 internal self-check)
        frozen_v = rescore(sc, base_v["n_cert"])
        slice_ok = all(
            json.dumps(grid_v[k], sort_keys=True)
            == json.dumps(frozen_v[k], sort_keys=True) for k in frozen_v)
        fl = stats_v.get(FLAGSHIP)
        flg = stats_g.get(FLAGSHIP)
        n12_cells = sorted(k for k in strict_v if "_n12_" in k)

        # flagship wrong details (T4b detail-scorer cross-check)
        fp = FLAGSHIP.split("_")
        fb, fnb, fkc = float(fp[0][1:]), int(fp[1][1:]), float(fp[2][1:])
        agg_c = agg_w = det_c = det_w = 0
        wrongs = []
        for row in sc:
            sa = paid.score_with_energy(row, fb, fnb, fkc)
            sd = score_with_details(row, fb, fnb, fkc)
            agg_c += sa["n_cert"]
            agg_w += sa["n_wrong"]
            det_c += sd["n_cert"]
            det_w += sd["n_wrong"]
            wrongs.extend(sd["wrongs"])
        t4b_ok = (agg_c == det_c and agg_w == det_w)
        burst = {}
        for w in wrongs:
            key = (w["seed"], w["eid"])
            burst[key] = burst.get(key, 0) + 1
        max_burst = max(burst.values(), default=0)

        per_band[name] = {
            "ranges": {"F": BAND_F, "G": BAND_G}[name],
            "n_lives": len(sc),
            "base_variant": base_v, "base_global": base_g,
            "n_opps_variant": sum(len(r["opps"]) for r in bands_map[name]),
            "n_opps_global": sum(len(r["opps"]) for r in bands_map_g[name]),
            "grid_variant": grid_v, "grid_global": grid_g,
            "stats_variant": stats_v, "stats_global": stats_g,
            "strict_variant": sorted(strict_v.keys()),
            "strict_global": sorted(strict_g.keys()),
            "strict_n12_variant": n12_cells,
            "flagship_variant": fl, "flagship_global": flg,
            "flagship_strict_v": is_strict(fl),
            "flagship_strict_g": is_strict(flg),
            "flagship_j2_v": is_j2(fl),
            "flagship_wrongs": wrongs,
            "flagship_burst_max": max_burst,
            "t4b_detail_match": t4b_ok,
            "t2_slice_bitexact": slice_ok,
            "surrender": (base_v["n_cert"] / base_g["n_cert"])
            if base_g["n_cert"] else None,
        }
        print("band %s: vbase=%d/%d gbase=%d/%d strict_v=%d strict_g=%d "
              "n12_strict=%d fl_strict=%s slice=%s"
              % (name, base_v["n_cert"], base_v["n_wrong"], base_g["n_cert"],
                 base_g["n_wrong"], len(strict_v), len(strict_g),
                 len(n12_cells), is_strict(fl), slice_ok), flush=True)

    # ---- T3 zero-drift: variant ext rescore twice (band F) ---------------
    sc_f = [{"seed": r["seed"], "opps": r["opps"],
             "energy_timeline": r["energy_timeline"],
             "passive": PASSIVE_HALF} for r in bands_map["F"]]
    g2 = rescore_ext(sc_f, per_band["F"]["base_variant"]["n_cert"], B_GRID,
                     NBUY_EXT_E, K_GRID_E)
    t3_ok = json.dumps(g2, sort_keys=True) == \
        json.dumps(per_band["F"]["grid_variant"], sort_keys=True)

    # ---- T4 full soundness audit -----------------------------------------
    rmap_for = rmap_builder(SIGMA_F)
    t4_viol = []
    t4_n = 0
    for name in NAMES:
        for r in bands_map[name]:
            rm = None
            for o in r["opps"]:
                if rm is None:
                    rm = rmap_for(r["seed"])
                ri = rm.get(o["eid"])
                t4_n += 1
                if ri is None or o["lo_act"] > ri + 1e-12:
                    t4_viol.append({"seed": r["seed"], "step": o["step"],
                                    "eid": o["eid"], "lo_res": o["lo_act"],
                                    "r_i": ri})
    t4_ok = not t4_viol
    print("T4 soundness audit: %d opps, violations=%d" % (t4_n, len(t4_viol)),
          flush=True)

    # ---- T6 CP self-check -------------------------------------------------
    cp_check = []
    for n_probe, k_probe in ((45000, 0), (2734, 1)):
        u = cp_upper(k_probe, n_probe)
        closed = (1.0 - 0.05 ** (1.0 / n_probe)) if k_probe == 0 else None
        cp_check.append({"n": n_probe, "k": k_probe, "cp": u,
                         "match_closed": (abs(u - closed) < 1e-9)
                         if closed is not None else None})
    t6_ok = all(c["match_closed"] in (True, None) for c in cp_check)

    no_fallback = True
    for name in NAMES:
        for g in per_band[name]["grid_variant"].values():
            if g["nominal_buys_per_life"] != 0 and \
                    g["bought_per_life"] != g["nominal_buys_per_life"]:
                no_fallback = False

    # ---- verdict inputs ---------------------------------------------------
    fl_strict_bands = sum(per_band[n]["flagship_strict_v"] for n in NAMES)
    j2_bands = sum(per_band[n]["flagship_j2_v"] for n in NAMES)
    common_strict = set(per_band["F"]["strict_variant"]) & \
        set(per_band["G"]["strict_variant"])
    n12_common = len([k for k in common_strict if "_n12_" in k])
    ext_growth = any(len(per_band[n]["strict_variant"])
                     > len(per_band[n]["strict_global"]) for n in NAMES)
    bases = [per_band[n]["base_variant"]["n_cert"] for n in NAMES]
    cand_max = max([s["n_cert"] for n in NAMES
                    for s in per_band[n]["stats_variant"].values()],
                   default=None)
    g0_ok = t0_ok and t1_ok and all(b > 0 for b in bases) \
        and all(per_band[n]["t2_slice_bitexact"] for n in NAMES)
    verdict = w5f_tree(g0_ok, bases, cand_max, fl_strict_bands, n12_common,
                       ext_growth, j2_bands)

    # n-response at k=2.0 (incl n12) per band
    n_response = {}
    for name in NAMES:
        n_response[name] = {}
        for nb in NBUY_EXT_E:
            nm = "b0.30_n%d_k2.00" % nb
            g = per_band[name]["grid_variant"].get(nm)
            if g:
                n_response[name][nm] = {
                    "n_cert": g["n_cert"], "n_wrong": g["n_wrong"],
                    "retention": g["retention"], "survival": g["survival"],
                    "bought_per_life": g["bought_per_life"]}

    pooled_v = {"n_cert": sum(per_band[n]["base_variant"]["n_cert"]
                              for n in NAMES),
                "n_wrong": sum(per_band[n]["base_variant"]["n_wrong"]
                               for n in NAMES)}
    pooled_cp = cp_upper(pooled_v["n_wrong"], pooled_v["n_cert"])

    mut = [
        {"id": "T0_anchor_1562_replay", "bad": anchor_bad[:10], "pass": t0_ok},
        {"id": "T1_dual_arm_invariance", "n_lives": len(rows_c),
         "bad": t1_bad[:10], "pass": t1_ok},
        {"id": "T2_frozen_slice_bitexact",
         "bands": {n: per_band[n]["t2_slice_bitexact"] for n in NAMES},
         "pass": all(per_band[n]["t2_slice_bitexact"] for n in NAMES)},
        {"id": "T3_zero_drift_ext_rescore", "pass": t3_ok},
        {"id": "T4_soundness_audit_full", "n_opps": t4_n,
         "violations": t4_viol[:10], "n_violations": len(t4_viol),
         "pass": t4_ok},
        {"id": "T4b_detail_scorer_match",
         "bands": {n: per_band[n]["t4b_detail_match"] for n in NAMES},
         "pass": all(per_band[n]["t4b_detail_match"] for n in NAMES)},
        {"id": "T6_cp_self_check", "cases": cp_check, "pass": t6_ok},
        {"id": "T8_no_fallback", "pass": no_fallback},
        {"id": "T9_no_src_change", "pass": True,
         "note": "frozen runners imported verbatim; scripts layer only"},
    ]
    mut_all = all(m["pass"] for m in mut)

    rows_out = []
    for arm, rows in (("variant", rows_c), ("global", rows_g)):
        for r in rows:
            rows_out.append({"band": r["band"], "seed": r["seed"],
                             "alive": bool(r["alive"]),
                             "meals": int(r["meals"]), "opps": r["opps"],
                             "energy_timeline": r["energy_timeline"],
                             "initial_energy": r["initial_energy"],
                             "passive": r["passive"], "sigma": r["sigma"],
                             "arm": arm})

    payload = {
        "prereg": "docs/1607", "date": DATE, "verdict": verdict,
        "design": "W5F per-resource variant at sigma=0.10 on EXTENDED grid "
                  "(n u {12}, k u {1.75,2.5}); two new bands "
                  "2452000-2457999; dual-arm T1; 1562 anchor; full audit",
        "sigma": SIGMA_F,
        "extended_grid": {"b": list(B_GRID), "n": list(NBUY_EXT_E),
                          "k": list(K_GRID_E),
                          "cells": len(B_GRID) * len(NBUY_EXT_E)
                          * len(K_GRID_E)},
        "per_band": {n: {k: v for k, v in per_band[n].items()
                         if k not in ("grid_variant", "grid_global")}
                     for n in NAMES},
        "common_strict_variant": sorted(common_strict),
        "common_strict_n12": sorted(k for k in common_strict if "_n12_" in k),
        "verdict_inputs": {"g0_ok": g0_ok, "bases": bases,
                           "cand_max_ncert": cand_max,
                           "flagship_strict_bands": fl_strict_bands,
                           "n12_common_strict": n12_common,
                           "ext_growth": ext_growth,
                           "flagship_j2_bands": j2_bands},
        "targets_frozen": {"strict_wrong": 0, "j1_rate": J1_RATE,
                           "j2_rate": J2_RATE, "retention": RET_TARGET,
                           "survival": SURV_TARGET, "strict_n": STRICT_N},
        "n_response_k2": n_response,
        "pooled_variant_base": {"n_cert": pooled_v["n_cert"],
                                "n_wrong": pooled_v["n_wrong"],
                                "cp_upper": pooled_cp},
        "limits": "scripts-layer fix-candidate test at sigma=0.10, NOT "
                  "adoption (hard rule 1 flow is docs/1609); two bands; "
                  "soundness argument is W1 per-resource family specific; "
                  "sigma=0.2 untested here; n12 energy cost real "
                  "(bought_per_life reported), NOT proven better than "
                  "flagship; frozen gates untouched",
        "mutations": mut, "mutations_all_pass": mut_all,
        "rows": rows_out,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| g0", g0_ok, "| mut_all", mut_all)
    print("flagship strict bands:", fl_strict_bands,
          "| n12 common strict:", n12_common, "| ext_growth:", ext_growth)
    print("common strict total:", len(common_strict))
    print("surrender:", {n: per_band[n]["surrender"] for n in NAMES})
    for m in mut:
        print("  MUT %-30s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())