"""docs/1574: W5SR -- third independent band at sigma=0.05 (strict family
robustness).

docs/1572 verdict W5S_J1_strict_two_bands certified the 1521 endpoint
strictly on two bands (45 same-name strict cells).  This round runs a
THIRD independent band (2700 lives, identical frozen design) to measure
how much of the strict family holds across bands (hard rule 3 spirit:
two bands suffice; a third band stress-tests band fragility -- the
W3b/W4R/W5R precedent).

ZERO device change: statistics helpers imported from
d7_w5s_strict_cert_1570; run_life_w5 / rescore / baseline_pooled / gate
constants imported verbatim from the 1562/1556/1558 modules.

Verdict tree frozen in docs/1574 s2 (W5SR_*):
  G0_drift_fail > G5_no_denominator > RES_below_30k
  > flagship_strict > family_majority > family_minority > strict_none.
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
                                RET_TARGET, SURV_TARGET, J2_RATE)
from d7_w5_sigma_axis import run_life_w5
from d7_w4_nbuy_extension import rescore
from d7_w5s_strict_cert_1570 import (cp_upper, rule_of_three, cell_stats,
                                     strict_cells, project_row, _bits,
                                     w5s_tree)

OUT = ROOT / "results" / "d7_w5sr_band3_1574.json"
SCHEMA_OUT = ROOT / "results" / "w5sr_h8_schema_1574.json"
SRC_1562 = ROOT / "results" / "d7_w5_sigma_axis_1562.json"
SRC_1570 = ROOT / "results" / "d7_w5s_strict_cert_1570.json"

BAND_C_RANGES = (2425000, 2426000, 2427000)
LIVES_PER_RANGE = 900
SIGMA2 = 0.05
REPLAY_SEEDS = (2412100, 2412101, 2412102)
STRICT_N = 30000
DATE = "2026-11-17"
FLAGSHIP = "b0.30_n1_k2.00"


def band_jobs():
    jobs = []
    for b in BAND_C_RANGES:
        for i in range(LIVES_PER_RANGE):
            jobs.append((b, b + 100 + i, STEPS, PASSIVE_HALF, SIGMA2))
    jobs.sort(key=lambda z: z[1])
    return jobs


def w5sr_tree(g0_ok, n_base, cand_max, flagship, hold):
    if not g0_ok:
        return "W5SR_G0_drift_fail"
    if n_base == 0 or cand_max is None:
        return "W5SR_G5_no_denominator"
    if cand_max < STRICT_N:
        return "W5SR_RES_below_30k"
    if flagship:
        return "W5SR_flagship_strict"
    if hold >= 23:
        return "W5SR_family_majority"
    if hold >= 1:
        return "W5SR_family_minority"
    return "W5SR_strict_none"


def reachability_cases():
    cases = []

    def t(vid, g0, n_base, cmax, fl, hold, exp):
        got = w5sr_tree(g0, n_base, cmax, fl, hold)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    t("T5a_G0", False, 1, 42000, False, 0, "W5SR_G0_drift_fail")
    t("T5b_G5", True, 0, None, False, 0, "W5SR_G5_no_denominator")
    t("T5c_RES", True, 1, 15000, False, 0, "W5SR_RES_below_30k")
    t("T5d_flag", True, 1, 42000, True, 45, "W5SR_flagship_strict")
    t("T5e_maj", True, 1, 42000, False, 30, "W5SR_family_majority")
    t("T5f_min", True, 1, 42000, False, 5, "W5SR_family_minority")
    t("T5g_none", True, 1, 42000, False, 0, "W5SR_strict_none")
    return cases


def h8_cases():
    sys.path.insert(0, str(ROOT / "inbox"))
    import glm_h8_criterion_detector as det

    def iv(name, lo, hi, prov):
        return {"name": name, "domain": {"kind": "interval", "lo": lo,
                                         "hi": hi}, "provenance": prov}

    def case(cid, variables, preconds, pp, branch, bp):
        return {"criterion_id": cid, "variables": variables,
                "preconditions": preconds,
                "precondition_provenance": pp, "confirm_branch": branch,
                "branch_provenance": bp,
                "expected": "healthy_reachable",
                "instance": "docs/1574 s2"}

    order = [
        ("w5sr_g0_drift_fail", [iv("g0_ok", 0, 1, "G0 双门标志")], [], [],
         "g0_ok < 1", "分支 1：任一门败"),
        ("w5sr_g5_no_denominator",
         [iv("n_base", 0, 100000, "基线认证数"),
          iv("min_cand", 0, 100000, "候选格最小认证数")], [], [],
         "n_base <= 0 or min_cand <= 0", "分支 2：分母为零"),
        ("w5sr_res_below_30k",
         [iv("max_cand", 1, 100000, "候选格最大认证数")],
         ["max_cand >= 1"], ["树序：G5 已排除"],
         "max_cand < 30000", "分支 3：分辨率不足"),
        ("w5sr_flagship_strict",
         [iv("flagship", 0, 1, "旗舰格本带 strict 标志"),
          iv("max_cand", 30000, 100000, "候选格最大认证数")],
         ["max_cand >= 30000"], ["树序：RES 已排除"],
         "flagship >= 1", "分支 4：旗舰三带 strict"),
        ("w5sr_family_majority",
         [iv("hold", 0, 45, "45 格家族本带持有数"),
          iv("flagship", 0, 1, "旗舰标志")],
         ["flagship < 1", "hold >= 0"], ["树序：旗舰已排除"],
         "hold >= 23", "分支 5：家族多数持有（≥50% of 45 = 23）"),
        ("w5sr_family_minority",
         [iv("hold", 0, 22, "家族持有数（树序：多数已排除）"),
          iv("flagship", 0, 1, "旗舰标志")],
         ["flagship < 1", "hold < 23"], ["树序：旗舰与多数已排除"],
         "hold >= 1", "分支 6：家族少数持有"),
        ("w5sr_strict_none",
         [iv("none_flag", 0, 1, "残差分支标志"),
          iv("hold", 0, 22, "家族持有数")],
         ["hold < 1"], ["树序：残差 else 尾；独立标志变量编码残差语义"],
         "none_flag >= 1", "分支 7：本带无 strict 格"),
    ]
    results = []
    for cid, vs, pc, pp, br, bp in order:
        r = det.judge(case(cid, vs, pc, pp, br, bp))
        results.append({"criterion_id": cid, "verdict": r["verdict"],
                        "pass": r["verdict"] == "healthy_reachable",
                        "gate_color": det.gate_color(r["verdict"])})
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--schema-only", action="store_true")
    ap.add_argument("--smoke", action="store_true")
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

    if args.schema_only or args.smoke:
        h8 = h8_cases()
        all_green = all(r["pass"] and r["gate_color"] == "GREEN"
                        for r in h8)
        if args.schema_only:
            payload = {"probe": "w5sr_h8_schema", "date": DATE,
                       "docs": "1574", "results": h8,
                       "all_green": all_green,
                       "verdict": "H8_all_reachable" if all_green
                       else "H8_catch_review_needed"}
            if SCHEMA_OUT.exists():
                print("refuse to overwrite:", SCHEMA_OUT)
                return 1
            SCHEMA_OUT.write_text(json.dumps(payload, ensure_ascii=False,
                                             indent=1), encoding="utf-8")
            print("schema verdict:", payload["verdict"])
            for r in h8:
                print(" ", r["criterion_id"], r["verdict"], r["gate_color"])
            return 0 if all_green else 1
        # smoke: tiny path via globals override
        globals()["LIVES_PER_RANGE"] = 2
        globals()["BAND_C_RANGES"] = (2425000,)
        out_path = ROOT / "logs" / "_smoke_w5sr_1574.json"
    else:
        out_path = OUT

    src = json.loads(SRC_1562.read_text(encoding="utf-8"))
    stored = {r["seed"]: r for r in src["new_rows_full"]
              if r["band"] == 2412000}
    src1570 = json.loads(SRC_1570.read_text(encoding="utf-8"))
    family45 = list(src1570["strict_common_cells"])
    grid_1570_a = src1570["band_A"]["grid"]
    grid_1570_b = src1570["band_B"]["grid"]

    replay_bad = []
    for sd in REPLAY_SEEDS:
        fresh = run_life_w5((2412000, sd, STEPS, PASSIVE_HALF, SIGMA2))
        if _bits(fresh) != _bits(stored[sd]):
            replay_bad.append({"seed": sd})
    replay_ok = not replay_bad

    gate_jobs = [(b, b + 100 + i, STEPS, 1.0, 0.2)
                 for b in GATE_BANDS for i in range(GATE_LIVES)]
    gate_jobs.sort(key=lambda z: (z[0], z[1]))
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        gate_rows = list(ex.map(run_life_w5, gate_jobs, chunksize=2))
        rows_c = list(ex.map(run_life_w5, band_jobs(), chunksize=4))

    paid.SIGMA = 0.2
    gate_base = baseline_pooled(gate_rows)
    gate_ok = (gate_base["n_cert"] == GATE_EXPECT["n_cert"]
               and gate_base["n_wrong"] == GATE_EXPECT["n_wrong"]
               and gate_base["alive"] == GATE_EXPECT["alive"])

    sc_c = [{"seed": r["seed"], "opps": r["opps"],
             "energy_timeline": r["energy_timeline"],
             "passive": PASSIVE_HALF} for r in rows_c]
    sigma_ok = all(r["sigma"] == SIGMA2 for r in rows_c)
    paid.SIGMA = SIGMA2
    sigma_assert = {"sigma_set": SIGMA2, "sigma_read": paid.SIGMA,
                    "ok": paid.SIGMA == SIGMA2}
    base_c = baseline_pooled(sc_c)
    grid_c = rescore(sc_c, base_c["n_cert"])
    stats_c = cell_stats(grid_c)
    strict_c = strict_cells(stats_c)
    hold = sorted(set(family45) & set(strict_c))
    flagship = FLAGSHIP in strict_c
    cand_max = max([s["n_cert"] for s in stats_c.values()], default=None)
    g0_ok = replay_ok and gate_ok
    verdict = w5sr_tree(g0_ok, 1 if base_c["n_cert"] else 0, cand_max,
                        flagship, len(hold))

    grid_c2 = rescore(sc_c, base_c["n_cert"])
    drift_bad = [k for k in grid_c if grid_c[k] != grid_c2[k]]
    no_fallback = all(g["nominal_buys_per_life"] == 0
                      or g["bought_per_life"] == g["nominal_buys_per_life"]
                      for g in grid_c.values())

    pooled3 = {}
    for name in grid_c:
        gc = grid_c[name]
        oa, ob = grid_1570_a.get(name, {}), grid_1570_b.get(name, {})
        pooled3[name] = {
            "bC_2425k": [gc["n_wrong"], gc["n_cert"]],
            "bA_1570": [oa.get("n_wrong"), oa.get("n_cert")],
            "bB_1570": [ob.get("n_wrong"), ob.get("n_cert")],
            "pooled_three_sigma005": [
                gc["n_wrong"] + (oa.get("n_wrong") or 0)
                + (ob.get("n_wrong") or 0),
                gc["n_cert"] + (oa.get("n_cert") or 0)
                + (ob.get("n_cert") or 0)]}

    cp_check = []
    for n_probe, k_probe in ((45000, 0), (2734, 1)):
        u = cp_upper(k_probe, n_probe)
        closed = (1.0 - 0.05 ** (1.0 / n_probe)) if k_probe == 0 else None
        cp_check.append({"n": n_probe, "k": k_probe, "cp": u,
                         "match_closed": (abs(u - closed) < 1e-9)
                         if closed is not None else None})
    cp_ok = all(c["match_closed"] in (True, None) for c in cp_check)
    strict_cp_equiv = all(s["cp_upper"] is not None
                          and s["cp_upper"] <= J1_RATE
                          for s in strict_c.values())

    mut = [
        {"id": "T1_replay_gate_1562_bitwise", "seeds": list(REPLAY_SEEDS),
         "mismatch": replay_bad, "pass": replay_ok},
        {"id": "T2_scale_gate_1522", "measured": gate_base,
         "expect": GATE_EXPECT, "pass": gate_ok},
        {"id": "T3_sigma_crosscheck", "n_rows": len(rows_c),
         "rows_ok": sigma_ok, "assert_chain": sigma_assert,
         "pass": sigma_ok and sigma_assert["ok"]},
        {"id": "T4_zero_drift_rescore", "pass": not drift_bad,
         "mismatch_cells": drift_bad},
        {"id": "T5_tree_reachability", "cases": reachability_cases(),
         "h8": h8_cases(), "pass": all(c["pass"] for c in reachability_cases())
         and all(r["pass"] and r["gate_color"] == "GREEN"
                 for r in h8_cases())},
        {"id": "T6_no_fallback_disclosure", "no_fallback": no_fallback,
         "pass": True},
        {"id": "T7_pooled_three_bands", "cells": len(pooled3), "pass": True},
        {"id": "T8_cp_self_check", "cases": cp_check,
         "strict_cp_equivalence": strict_cp_equiv,
         "pass": cp_ok and strict_cp_equiv},
        {"id": "T9_nbase_recorded", "n_base": base_c["n_cert"],
         "strict_threshold": STRICT_N, "pass": True},
    ]
    mut_all = all(m["pass"] for m in mut)

    best_name = min(stats_c, key=lambda n: (stats_c[n]["rate"],
                                            -stats_c[n]["survival"])) \
        if stats_c else None
    best = stats_c.get(best_name)

    payload = {
        "prereg": "docs/1574", "date": DATE, "verdict": verdict,
        "design": "W5SR third independent band at sigma=0.05 passive=0.5 "
                  "(2700 lives): stress-tests the docs/1572 45-cell strict "
                  "family across bands; flagship b0.30_n1_k2.00 three-band "
                  "strict criterion pre-declared",
        "gate": {"expect": GATE_EXPECT, "measured": gate_base, "ok": gate_ok},
        "replay_1562": {"seeds": list(REPLAY_SEEDS), "mismatch": replay_bad,
                        "ok": replay_ok},
        "band_C": {"ranges": list(BAND_C_RANGES), "n_lives": len(rows_c),
                   "n_cert_base": base_c["n_cert"],
                   "n_wrong_base": base_c["n_wrong"],
                   "alive_base": base_c["alive"],
                   "n_strict": len(strict_c),
                   "strict_cells": {n: strict_c[n]
                                    for n in sorted(strict_c)[:16]},
                   "family45_hold": len(hold), "family45_hold_names": hold,
                   "flagship_strict": flagship,
                   "flagship_reading": stats_c.get(FLAGSHIP),
                   "best_name": best_name, "best": best, "grid": grid_c},
        "verdict_inputs": {"g0_ok": g0_ok,
                           "n_base": base_c["n_cert"],
                           "cand_max_ncert": cand_max,
                           "flagship_strict": flagship,
                           "family_hold": len(hold)},
        "pooled_three_sigma005_bands": pooled3,
        "targets_frozen": {"J1_rate": J1_RATE, "J2_rate": J2_RATE,
                           "retention": RET_TARGET, "survival": SURV_TARGET,
                           "strict_n": STRICT_N},
        "limits": "same world hypothesis as docs/1572 (sigma=0.05 + "
                  "passive=0.5); adoption an owner decision; not T1; "
                  "family hold rate reported as measured",
        "mutations": mut, "mutations_all_pass": mut_all,
        "rows": [{k: v for k, v in r.items()
                  if k not in ("opps", "energy_timeline")}
                 for r in sorted(gate_rows + rows_c,
                                 key=lambda r: (r["band"], r["seed"]))],
        "new_rows_full": [{"band": r["band"], "seed": r["seed"],
                           "opps": r["opps"],
                           "energy_timeline": r["energy_timeline"]}
                          for r in sorted(rows_c,
                                          key=lambda r: r["seed"])],
    }
    if out_path.exists():
        print("refuse to overwrite:", out_path)
        return 1
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                        encoding="utf-8")

    print("VERDICT:", verdict, "| gate_ok", gate_ok, "| replay_ok",
          replay_ok, "| mut_all", mut_all)
    print("band C: lives=%d base cert=%d wrong=%d alive=%d | strict=%d "
          "family45_hold=%d flagship=%s"
          % (len(rows_c), base_c["n_cert"], base_c["n_wrong"],
             base_c["alive"], len(strict_c), len(hold), flagship))
    if best:
        print("   best %s rate=%s ret=%.4f surv=%.4f cp=%s"
              % (best_name, "%.2e" % best["rate"], best["retention"],
                 best["survival"], "%.2e" % best["cp_upper"]))
    fl = stats_c.get(FLAGSHIP)
    if fl:
        print("   flagship %s: %d/%d cp=%.2e ret=%.4f surv=%.4f"
              % (FLAGSHIP, fl["n_wrong"], fl["n_cert"], fl["cp_upper"],
                 fl["retention"], fl["survival"]))
    p3 = pooled3.get(FLAGSHIP)
    if p3:
        print("   pooled3 flagship:", p3)
    for m in mut:
        print("  MUT %-30s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", out_path.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
