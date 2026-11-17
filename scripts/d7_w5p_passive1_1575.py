"""docs/1575: W5P -- single-knob world (sigma=0.05, passive=1.0).

docs/1572 certified the 1521 endpoint strictly under the JOINT world
hypothesis sigma=0.05 + passive=0.5.  This round restores the ORIGINAL
energy budget (passive=1.0) and keeps only the sigma knob: if the
flagship no-purchase cell (b0.30_n1_k2.00) still passes all three gates
strictly on two independent bands, the adoption-candidate world shrinks
from two knobs to one (a stronger deployability claim); if not, the
passive=0.5 halving is necessary -- also a hard conclusion.

ZERO device change: purchases cost (n_eff-1)*1.0 via row["passive"]
(read by score_with_energy, verified); statistics helpers imported from
d7_w5s_strict_cert_1570; run_life_w5 / rescore / baseline_pooled / gate
constants imported verbatim.

Verdict tree frozen in docs/1575 s2 (W5P_*):
  G0_drift_fail > G5_no_denominator > RES_below_30k > surv_floor
  > flagship_strict_two > flagship_one_band > strict_family
  > strict_none.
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
                                GATE_EXPECT, STEPS, J1_RATE, RET_TARGET,
                                SURV_TARGET, J2_RATE)
from d7_w5_sigma_axis import run_life_w5
from d7_w4_nbuy_extension import rescore
from d7_w5s_strict_cert_1570 import (cp_upper, rule_of_three, cell_stats,
                                     strict_cells, project_row, _bits)

OUT = ROOT / "results" / "d7_w5p_passive1_1575.json"
SCHEMA_OUT = ROOT / "results" / "w5p_h8_schema_1575.json"
SRC_1562 = ROOT / "results" / "d7_w5_sigma_axis_1562.json"

BAND_A_RANGES = (2428000, 2431000, 2432000)
BAND_B_RANGES = (2433000, 2434000, 2436000)
LIVES_PER_RANGE = 900
SIGMA2 = 0.05
PASSIVE_FULL = 1.0
REPLAY_SEEDS = (2412100, 2412101, 2412102)
STRICT_N = 30000
DATE = "2026-11-17"
FLAGSHIP = "b0.30_n1_k2.00"


def band_jobs(ranges):
    jobs = []
    for b in ranges:
        for i in range(LIVES_PER_RANGE):
            jobs.append((b, b + 100 + i, STEPS, PASSIVE_FULL, SIGMA2))
    jobs.sort(key=lambda z: z[1])
    return jobs


def w5p_tree(g0_ok, n_bases, cand_max, surv_floor, flagship_two,
             flagship_one, family):
    if not g0_ok:
        return "W5P_G0_drift_fail"
    if n_bases == 0 or cand_max is None:
        return "W5P_G5_no_denominator"
    if cand_max < STRICT_N:
        return "W5P_RES_below_30k"
    if surv_floor:
        return "W5P_surv_floor"
    if flagship_two:
        return "W5P_flagship_strict_two"
    if flagship_one:
        return "W5P_flagship_one_band"
    if family:
        return "W5P_strict_family"
    return "W5P_strict_none"


def reachability_cases():
    cases = []

    def t(vid, g0, nb, cmax, sf, f2, f1, fam, exp):
        got = w5p_tree(g0, nb, cmax, sf, f2, f1, fam)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    t("T5a_G0", False, 2, 42000, False, False, False, False,
      "W5P_G0_drift_fail")
    t("T5b_G5", True, 0, None, False, False, False, False,
      "W5P_G5_no_denominator")
    t("T5c_RES", True, 2, 15000, False, False, False, False,
      "W5P_RES_below_30k")
    t("T5d_floor", True, 2, 42000, True, False, False, False,
      "W5P_surv_floor")
    t("T5e_f2", True, 2, 42000, False, True, True, False,
      "W5P_flagship_strict_two")
    t("T5f_f1", True, 2, 42000, False, False, True, False,
      "W5P_flagship_one_band")
    t("T5g_fam", True, 2, 42000, False, False, False, True,
      "W5P_strict_family")
    t("T5h_none", True, 2, 42000, False, False, False, False,
      "W5P_strict_none")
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
                "expected": "healthy_reachable", "instance": "docs/1575 s2"}

    order = [
        ("w5p_g0_drift_fail", [iv("g0_ok", 0, 1, "G0 双门标志")], [], [],
         "g0_ok < 1", "分支 1：任一门败"),
        ("w5p_g5_no_denominator",
         [iv("n_bases", 0, 2, "有分母带数"),
          iv("min_cand", 0, 100000, "候选格最小认证数")], [], [],
         "n_bases <= 0 or min_cand <= 0", "分支 2：分母为零"),
        ("w5p_res_below_30k",
         [iv("max_cand", 1, 100000, "候选格最大认证数")],
         ["max_cand >= 1"], ["树序：G5 已排除"],
         "max_cand < 30000", "分支 3：分辨率不足"),
        ("w5p_surv_floor",
         [iv("surv_floor", 0, 1, "两带基线存活均 <0.90 标志"),
          iv("max_cand", 30000, 100000, "候选格最大认证数")],
         ["max_cand >= 30000"], ["树序：RES 已排除"],
         "surv_floor >= 1", "分支 4：存活经济地板（与判据质量无关）"),
        ("w5p_flagship_strict_two",
         [iv("flag_two", 0, 1, "旗舰两带 strict 标志"),
          iv("surv_floor", 0, 1, "存活地板标志"),
          iv("max_cand", 30000, 100000, "候选格最大认证数")],
         ["max_cand >= 30000", "surv_floor < 1"], ["树序：地板已排除"],
         "flag_two >= 1", "分支 5：单旋钮世界旗舰两带 strict"),
        ("w5p_flagship_one_band",
         [iv("flag_one", 0, 1, "旗舰恰一带 strict 标志"),
          iv("flag_two", 0, 1, "旗舰两带标志"),
          iv("surv_floor", 0, 1, "存活地板标志")],
         ["surv_floor < 1", "flag_two < 1"], ["树序：地板与两带已排除"],
         "flag_one >= 1", "分支 6：旗舰单带 strict"),
        ("w5p_strict_family",
         [iv("family", 0, 1, "存在同格两带 strict 标志"),
          iv("flag_one", 0, 1, "旗舰单带标志"),
          iv("surv_floor", 0, 1, "存活地板标志")],
         ["surv_floor < 1", "flag_one < 1"], ["树序：旗舰分支已排除"],
         "family >= 1", "分支 7：家族口径"),
        ("w5p_strict_none",
         [iv("none_flag", 0, 1, "残差分支标志"),
          iv("family", 0, 1, "家族标志")],
         ["family < 1"], ["树序：残差 else 尾；独立标志变量编码残差语义"],
         "none_flag >= 1", "分支 8：passive=1.0 下 strict 不可达"),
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
            payload = {"probe": "w5p_h8_schema", "date": DATE,
                       "docs": "1575", "results": h8,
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
        globals()["LIVES_PER_RANGE"] = 2
        globals()["BAND_A_RANGES"] = (2428000,)
        globals()["BAND_B_RANGES"] = (2433000,)
        out_path = ROOT / "logs" / "_smoke_w5p_1575.json"
    else:
        out_path = OUT

    src = json.loads(SRC_1562.read_text(encoding="utf-8"))
    stored = {r["seed"]: r for r in src["new_rows_full"]
              if r["band"] == 2412000}

    replay_bad = []
    for sd in REPLAY_SEEDS:
        fresh = run_life_w5((2412000, sd, STEPS, 0.5, 0.05))
        if _bits(fresh) != _bits(stored[sd]):
            replay_bad.append({"seed": sd})
    replay_ok = not replay_bad

    gate_jobs = [(b, b + 100 + i, STEPS, 1.0, 0.2)
                 for b in GATE_BANDS for i in range(GATE_LIVES)]
    gate_jobs.sort(key=lambda z: (z[0], z[1]))
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        gate_rows = list(ex.map(run_life_w5, gate_jobs, chunksize=2))
        rows_a = list(ex.map(run_life_w5, band_jobs(BAND_A_RANGES),
                             chunksize=4))
        rows_b = list(ex.map(run_life_w5, band_jobs(BAND_B_RANGES),
                             chunksize=4))

    paid.SIGMA = 0.2
    gate_base = baseline_pooled(gate_rows)
    gate_ok = (gate_base["n_cert"] == GATE_EXPECT["n_cert"]
               and gate_base["n_wrong"] == GATE_EXPECT["n_wrong"]
               and gate_base["alive"] == GATE_EXPECT["alive"])

    def to_scoring(rows):
        return [{"seed": r["seed"], "opps": r["opps"],
                 "energy_timeline": r["energy_timeline"],
                 "passive": PASSIVE_FULL} for r in rows]

    sc_a, sc_b = to_scoring(rows_a), to_scoring(rows_b)
    sigma_ok = (all(r["sigma"] == SIGMA2 and r["passive"] == PASSIVE_FULL
                    for r in rows_a + rows_b))
    paid.SIGMA = SIGMA2
    sigma_assert = {"sigma_set": SIGMA2, "sigma_read": paid.SIGMA,
                    "passive_row": PASSIVE_FULL, "ok": paid.SIGMA == SIGMA2}
    base_a, base_b = baseline_pooled(sc_a), baseline_pooled(sc_b)
    grid_a = rescore(sc_a, base_a["n_cert"])
    grid_b = rescore(sc_b, base_b["n_cert"])
    stats_a, stats_b = cell_stats(grid_a), cell_stats(grid_b)
    strict_a, strict_b = strict_cells(stats_a), strict_cells(stats_b)
    strict_common = sorted(set(strict_a) & set(strict_b))

    surv_floor = (base_a["alive"] < SURV_TARGET * len(rows_a)
                  and base_b["alive"] < SURV_TARGET * len(rows_b))
    flagship_two = (FLAGSHIP in strict_a and FLAGSHIP in strict_b)
    flagship_one = (FLAGSHIP in strict_a or FLAGSHIP in strict_b)
    family = bool(strict_common)
    cand_max = max([s["n_cert"] for s in stats_a.values()]
                   + [s["n_cert"] for s in stats_b.values()], default=None)
    g0_ok = replay_ok and gate_ok
    verdict = w5p_tree(g0_ok, (1 if base_a["n_cert"] else 0)
                       + (1 if base_b["n_cert"] else 0), cand_max,
                       surv_floor, flagship_two, flagship_one, family)

    grid_a2 = rescore(sc_a, base_a["n_cert"])
    grid_b2 = rescore(sc_b, base_b["n_cert"])
    drift_bad = [k for k in grid_a if grid_a[k] != grid_a2[k]]
    drift_bad += ["B:" + k for k in grid_b if grid_b[k] != grid_b2[k]]
    no_fallback = all(g["nominal_buys_per_life"] == 0
                      or g["bought_per_life"] == g["nominal_buys_per_life"]
                      for g in list(grid_a.values()) + list(grid_b.values()))

    pooled2 = {}
    for name in stats_a:
        sa, sb = stats_a[name], stats_b.get(name)
        if sb is None:
            continue
        n_pool = sa["n_cert"] + sb["n_cert"]
        k_pool = sa["n_wrong"] + sb["n_wrong"]
        pooled2[name] = {"n_cert": n_pool, "n_wrong": k_pool,
                         "rate": (k_pool / n_pool) if n_pool else None,
                         "cp_upper": cp_upper(k_pool, n_pool),
                         "rule_of_three": rule_of_three(k_pool, n_pool),
                         "survival_A": sa["survival"],
                         "survival_B": sb["survival"]}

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
                          for s in list(strict_a.values())
                          + list(strict_b.values()))

    mut = [
        {"id": "T1_replay_gate_1562_bitwise", "seeds": list(REPLAY_SEEDS),
         "mismatch": replay_bad, "pass": replay_ok},
        {"id": "T2_scale_gate_1522", "measured": gate_base,
         "expect": GATE_EXPECT, "pass": gate_ok},
        {"id": "T3_sigma_passive_crosscheck", "n_rows": len(rows_a)
         + len(rows_b), "rows_ok": sigma_ok, "assert_chain": sigma_assert,
         "pass": sigma_ok and sigma_assert["ok"]},
        {"id": "T4_zero_drift_rescore", "pass": not drift_bad,
         "mismatch_cells": drift_bad},
        {"id": "T5_tree_reachability", "cases": reachability_cases(),
         "h8": h8_cases(),
         "pass": all(c["pass"] for c in reachability_cases())
         and all(r["pass"] and r["gate_color"] == "GREEN"
                 for r in h8_cases())},
        {"id": "T6_no_fallback_disclosure", "no_fallback": no_fallback,
         "pass": True},
        {"id": "T7_pooled_two_bands", "cells": len(pooled2), "pass": True},
        {"id": "T8_cp_self_check", "cases": cp_check,
         "strict_cp_equivalence": strict_cp_equiv,
         "pass": cp_ok and strict_cp_equiv},
        {"id": "T9_nbase_survival_recorded",
         "n_base_A": base_a["n_cert"], "n_base_B": base_b["n_cert"],
         "alive_A": base_a["alive"], "alive_B": base_b["alive"],
         "n_lives_A": len(rows_a), "n_lives_B": len(rows_b),
         "surv_floor": surv_floor, "pass": True},
    ]
    mut_all = all(m["pass"] for m in mut)

    def best_of(stats, rows):
        if not stats:
            return None, None
        name = min(stats, key=lambda n: (stats[n]["rate"],
                                         -stats[n]["survival"]))
        return name, stats[name]

    best_a_name, best_a = best_of(stats_a, rows_a)
    best_b_name, best_b = best_of(stats_b, rows_b)

    payload = {
        "prereg": "docs/1575", "date": DATE, "verdict": verdict,
        "design": "W5P single-knob world: sigma=0.05 with ORIGINAL energy "
                  "budget passive=1.0, two independent bands x 2700 lives; "
                  "tests whether the passive=0.5 halving is NECESSARY for "
                  "the docs/1572 strict certification (n1 flagship buys "
                  "nothing, so its survival tracks the base economy)",
        "gate": {"expect": GATE_EXPECT, "measured": gate_base, "ok": gate_ok},
        "replay_1562": {"seeds": list(REPLAY_SEEDS), "mismatch": replay_bad,
                        "ok": replay_ok},
        "band_A": {"ranges": list(BAND_A_RANGES), "n_lives": len(rows_a),
                   "n_cert_base": base_a["n_cert"],
                   "n_wrong_base": base_a["n_wrong"],
                   "alive_base": base_a["alive"],
                   "n_strict": len(strict_a),
                   "strict_cells": {n: strict_a[n]
                                    for n in sorted(strict_a)[:16]},
                   "flagship_strict": FLAGSHIP in strict_a,
                   "flagship_reading": stats_a.get(FLAGSHIP),
                   "best_name": best_a_name, "best": best_a,
                   "grid": grid_a},
        "band_B": {"ranges": list(BAND_B_RANGES), "n_lives": len(rows_b),
                   "n_cert_base": base_b["n_cert"],
                   "n_wrong_base": base_b["n_wrong"],
                   "alive_base": base_b["alive"],
                   "n_strict": len(strict_b),
                   "strict_cells": {n: strict_b[n]
                                    for n in sorted(strict_b)[:16]},
                   "flagship_strict": FLAGSHIP in strict_b,
                   "flagship_reading": stats_b.get(FLAGSHIP),
                   "best_name": best_b_name, "best": best_b,
                   "grid": grid_b},
        "strict_common_cells": strict_common,
        "pooled_two_bands": pooled2,
        "verdict_inputs": {
            "g0_ok": g0_ok,
            "n_bases": (1 if base_a["n_cert"] else 0)
            + (1 if base_b["n_cert"] else 0),
            "cand_max_ncert": cand_max, "surv_floor": surv_floor,
            "flagship_two": flagship_two, "flagship_one": flagship_one,
            "family": family},
        "targets_frozen": {"J1_rate": J1_RATE, "J2_rate": J2_RATE,
                           "retention": RET_TARGET, "survival": SURV_TARGET,
                           "strict_n": STRICT_N},
        "limits": "sigma=0.05 + passive=1.0 is the single-knob world "
                  "hypothesis; adoption an owner decision; not T1; "
                  "n8/n16 purchase-heavy cells pay double energy here",
        "mutations": mut, "mutations_all_pass": mut_all,
        "rows": [{k: v for k, v in r.items()
                  if k not in ("opps", "energy_timeline")}
                 for r in sorted(gate_rows + rows_a + rows_b,
                                 key=lambda r: (r["band"], r["seed"]))],
        "new_rows_full": [{"band": r["band"], "seed": r["seed"],
                           "opps": r["opps"],
                           "energy_timeline": r["energy_timeline"]}
                          for r in sorted(rows_a + rows_b,
                                          key=lambda r: (r["band"],
                                                         r["seed"]))],
    }
    if out_path.exists():
        print("refuse to overwrite:", out_path)
        return 1
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                        encoding="utf-8")

    print("VERDICT:", verdict, "| gate_ok", gate_ok, "| replay_ok",
          replay_ok, "| mut_all", mut_all)
    for tag, base, rows, stats in (("A", base_a, rows_a, stats_a),
                                   ("B", base_b, rows_b, stats_b)):
        print("band %s: lives=%d base cert=%d wrong=%d alive=%d (%.4f) | "
              "strict=%d flagship=%s"
              % (tag, len(rows), base["n_cert"], base["n_wrong"],
                 base["alive"], base["alive"] / len(rows),
                 len(strict_a if tag == "A" else strict_b),
                 (FLAGSHIP in (strict_a if tag == "A" else strict_b))))
    fl_a, fl_b = stats_a.get(FLAGSHIP), stats_b.get(FLAGSHIP)
    if fl_a:
        print("   flagship A: %d/%d cp=%.2e ret=%.4f surv=%.4f"
              % (fl_a["n_wrong"], fl_a["n_cert"], fl_a["cp_upper"],
                 fl_a["retention"], fl_a["survival"]))
    if fl_b:
        print("   flagship B: %d/%d cp=%.2e ret=%.4f surv=%.4f"
              % (fl_b["n_wrong"], fl_b["n_cert"], fl_b["cp_upper"],
                 fl_b["retention"], fl_b["survival"]))
    p2 = pooled2.get(FLAGSHIP)
    if p2:
        print("   pooled2 flagship:", p2)
    for m in mut:
        print("  MUT %-30s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", out_path.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
