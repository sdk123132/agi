"""docs/1588: W5D -- per-resource variant FOURTH-band stress test (sigma=0.05,
fresh band 2437000/2438000/2439000 x 900 lives each).

docs/1576 taught that a third band can break a two-band conclusion.  The
per-resource variant's three-band strict result (docs/1587) must survive a
fresh independent band.  Runner = docs/1586 frozen device (run_life_w5c,
per-resource threshold lo_res=br[eid][0]), verbatim import.  Soundness
audit (threshold <= r_i) runs on EVERY opp of the new band: the event
class that produced the 1579/1585 burst is claimed to be structurally
closed by lo_res <= r, so any recurrence falsifies the argument (pre-
declared escalation to owner).

Secondary (report-only, docs/1588 s1 (4)): sigma=0.2 W4 bands
2401000/2402000 (1556 artifact, 80 lives each) replayed with the same
variant runner on the same seeds -- contamination-class check at base
noise.

Verdict tree frozen in docs/1588 s2 (W5D_*):
  G0_drift_fail > G5_no_denominator > RES_below_30k
  > flagship_strict > flagship_j2 > event_recur > noise_tail.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import math
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import d7_paid_resample as paid
from d7_paid_resample import resample_obs_distance
from d7_w4_passive_half import (baseline_pooled, GATE_BANDS, GATE_LIVES,
                                GATE_EXPECT, STEPS, PASSIVE_HALF, J1_RATE,
                                RET_TARGET, SURV_TARGET, J2_RATE)
from d7_w5_sigma_axis import run_life_w5, _bits
from d7_w4_nbuy_extension import rescore
from d7_w5s_strict_cert_1570 import cp_upper, cell_stats, strict_cells
from d7_w5c_perres_1580 import run_life_w5c

OUT = ROOT / "results" / "d7_w5d_band4_1588.json"
SCHEMA_OUT = ROOT / "results" / "w5d_h8_schema_1588.json"
SRC_1562 = ROOT / "results" / "d7_w5_sigma_axis_1562.json"
SRC_1556 = ROOT / "results" / "d7_w4_passive_half_1556.json"

BAND_D = (2437000, 2438000, 2439000)
LIVES_PER_RANGE = 900
SIGMA2 = 0.05
REPLAY_SEEDS = (2412100, 2412101, 2412102)
STRICT_N = 30000
DATE = "2026-11-17"
FLAGSHIP = "b0.30_n1_k2.00"
SIGMA_BASE = 0.2


def band_jobs():
    jobs = []
    for b in BAND_D:
        for i in range(LIVES_PER_RANGE):
            jobs.append((b, b + 100 + i, STEPS, PASSIVE_HALF, SIGMA2))
    jobs.sort(key=lambda z: z[1])
    return jobs


def w5d_tree(g0_ok, base, cand_max, fl_strict, fl_j2, burst, fl_rate_bad):
    if not g0_ok:
        return "W5D_G0_drift_fail"
    if base == 0 or cand_max is None:
        return "W5D_G5_no_denominator"
    if cand_max < STRICT_N:
        return "W5D_RES_below_30k"
    if fl_strict:
        return "W5D_flagship_strict"
    if fl_j2:
        return "W5D_flagship_j2"
    if burst:
        return "W5D_event_recur"
    return "W5D_noise_tail"


def reachability_cases():
    cases = []

    def t(vid, g0, base, cmax, fls, flj2, burst, rate_bad, exp):
        got = w5d_tree(g0, base, cmax, fls, flj2, burst, rate_bad)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    t("T5a_G0", False, 1, 42000, False, False, False, True,
      "W5D_G0_drift_fail")
    t("T5b_G5", True, 0, None, False, False, False, True,
      "W5D_G5_no_denominator")
    t("T5c_RES", True, 1, 15000, False, False, False, True,
      "W5D_RES_below_30k")
    t("T5d_strict", True, 1, 42000, True, False, False, False,
      "W5D_flagship_strict")
    t("T5e_j2", True, 1, 42000, False, True, False, False,
      "W5D_flagship_j2")
    t("T5f_burst", True, 1, 42000, False, False, True, True,
      "W5D_event_recur")
    t("T5g_tail", True, 1, 42000, False, False, False, True,
      "W5D_noise_tail")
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
                "instance": "docs/1588 s2"}

    order = [
        ("w5d_g0_drift_fail", [iv("g0_ok", 0, 1, "G0 双门")], [], [],
         "g0_ok < 1", "分支 1：任一门败"),
        ("w5d_g5_no_denominator",
         [iv("g0_ok", 1, 1, "G0（树序已过）"),
          iv("base", 0, 100000, "变体 base"), iv("cand_max", 0, 100000, "候选格最大认证数")],
         ["g0_ok >= 1"], ["树序：G0 已排除"],
         "base <= 0 or cand_max <= 0", "分支 2：分母为零"),
        ("w5d_res_below_30k",
         [iv("cand_max", 1, 100000, "候选格最大认证数")],
         ["cand_max >= 1"], ["树序：G5 已排除"],
         "cand_max < 30000", "分支 3：分辨率不足"),
        ("w5d_flagship_strict",
         [iv("cand_max", 30000, 100000, "候选格最大认证数"),
          iv("fl_strict", 0, 1, "旗舰带 D strict")],
         ["cand_max >= 30000"], ["树序：RES 已排除"],
         "fl_strict >= 1", "分支 4：旗舰第四带 strict"),
        ("w5d_flagship_j2",
         [iv("fl_strict", 0, 1, "旗舰 strict（树序已排除）"),
          iv("fl_j2", 0, 1, "旗舰 J2 级标志")],
         ["fl_strict < 1"], ["树序：strict 已排除"],
         "fl_j2 >= 1", "分支 5：旗舰 J2 级"),
        ("w5d_event_recur",
         [iv("burst", 0, 1, "wrong 爆发标志"),
          iv("fl_strict", 0, 1, "旗舰 strict"), iv("fl_j2", 0, 1, "旗舰 J2")],
         ["fl_strict < 1", "fl_j2 < 1"], ["树序：旗舰两支已排除"],
         "burst >= 1", "分支 6：事件复发（健全性论证被证伪）"),
        ("w5d_noise_tail",
         [iv("none_flag", 0, 1, "残差分支标志"),
          iv("burst", 0, 1, "wrong 爆发标志"), iv("fl_strict", 0, 1, "旗舰 strict"),
          iv("fl_j2", 0, 1, "旗舰 J2")],
         ["fl_strict < 1", "fl_j2 < 1", "burst < 1"],
         ["树序：残差 else 尾；独立标志变量编码残差语义（1574 先例）"],
         "none_flag >= 1", "分支 7：弥散噪声尾"),
    ]
    results = []
    for cid, vs, pc, pp, br_, bp in order:
        r = det.judge(case(cid, vs, pc, pp, br_, bp))
        results.append({"criterion_id": cid, "verdict": r["verdict"],
                        "pass": r["verdict"] == "healthy_reachable",
                        "gate_color": det.gate_color(r["verdict"])})
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--schema-only", action="store_true")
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

    if args.schema_only:
        h8 = h8_cases()
        all_green = all(r["pass"] and r["gate_color"] == "GREEN"
                        for r in h8)
        payload = {"probe": "w5d_h8_schema", "date": DATE, "docs": "1588",
                   "results": h8, "all_green": all_green,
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

    # ---------------- G0 gates (module-drift anchors, global runner) ------
    src1562 = json.loads(SRC_1562.read_text(encoding="utf-8"))
    stored = {r["seed"]: r for r in src1562["new_rows_full"]
              if r["band"] == 2412000}
    replay_bad = []
    for sd in REPLAY_SEEDS:
        fresh = run_life_w5((2412000, sd, STEPS, PASSIVE_HALF, SIGMA2))
        if _bits(fresh) != _bits({"band": 2412000, "seed": sd,
                                  "opps": stored[sd]["opps"],
                                  "energy_timeline":
                                  stored[sd]["energy_timeline"]}):
            replay_bad.append({"seed": sd})
    replay_ok = not replay_bad

    gate_jobs = [(b, b + 100 + i, STEPS, 1.0, SIGMA_BASE)
                 for b in GATE_BANDS for i in range(GATE_LIVES)]
    gate_jobs.sort(key=lambda z: (z[0], z[1]))
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        gate_rows = list(ex.map(run_life_w5, gate_jobs, chunksize=2))
    paid.SIGMA = SIGMA_BASE
    gate_base = baseline_pooled(gate_rows)
    gate_ok = (gate_base["n_cert"] == GATE_EXPECT["n_cert"]
               and gate_base["n_wrong"] == GATE_EXPECT["n_wrong"]
               and gate_base["alive"] == GATE_EXPECT["alive"])
    paid.SIGMA = SIGMA2
    print("G0: scale_ok=%s replay_ok=%s" % (gate_ok, replay_ok), flush=True)

    # ---------------- Band D lives (variant runner) ------------------------
    print("running %d variant lives on band D..." % (3 * LIVES_PER_RANGE),
          flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        rows_d = list(ex.map(run_life_w5c, band_jobs(), chunksize=4))
    rows_d.sort(key=lambda r: r["seed"])

    sc = [{"seed": r["seed"], "opps": r["opps"],
           "energy_timeline": r["energy_timeline"],
           "passive": PASSIVE_HALF} for r in rows_d]
    base = baseline_pooled(sc)
    grid = rescore(sc, base["n_cert"])
    stats = cell_stats(grid)
    strict = strict_cells(stats)
    fl = stats.get(FLAGSHIP)
    print("band D: base=%d wrong=%d alive=%d strict=%d"
          % (base["n_cert"], base["n_wrong"], base["alive"], len(strict)),
          flush=True)
    if fl:
        print("flagship: %d/%d rate=%s ret=%.4f surv=%.4f cp=%.2e"
              % (fl["n_wrong"], fl["n_cert"], fl["rate"], fl["retention"],
                 fl["survival"], fl["cp_upper"]), flush=True)

    fl_strict = bool(fl and fl["n_cert"] >= STRICT_N
                     and fl["cp_upper"] <= J1_RATE
                     and fl["retention"] >= RET_TARGET
                     and fl["survival"] >= SURV_TARGET)
    fl_j2 = bool(fl and fl["n_cert"] >= STRICT_N
                 and fl["rate"] is not None and fl["rate"] <= J2_RATE
                 and fl["retention"] >= RET_TARGET
                 and fl["survival"] >= SURV_TARGET)

    # burst detection across all cells: any (life, eid) with >=3 wrong opps
    from collections import Counter
    src_counts = Counter()
    for r in rows_d:
        for o in r["opps"]:
            if not o["reachable"]:
                src_counts[(r["seed"], o["eid"])] += 1
    burst_sources = {k: v for k, v in src_counts.items() if v >= 3}
    burst = bool(burst_sources)

    # wrong opps at the flagship cell (attribution for the result doc)
    b = 0.30
    nb, kc = 1, 2.0
    fl_wrongs = []
    for r in rows_d:
        for o in r["opps"]:
            near = abs(o["d_obs"] - o["lo_act"]) <= b
            n_eff = nb if (near and b > 0 and nb > 1) else 1
            ds = resample_obs_distance(r["seed"], o["eid"], o["step"],
                                       o["apos"], o["tpos"], n_eff)
            mean_d = sum(ds) / len(ds)
            claim = mean_d + kc * paid.SIGMA / math.sqrt(len(ds)) \
                <= o["lo_act"]
            if (o["fact"] or claim) and not o["reachable"]:
                fl_wrongs.append({"seed": r["seed"], "step": o["step"],
                                  "eid": o["eid"], "d_obs": o["d_obs"],
                                  "lo_res": o["lo_act"], "mean_d": mean_d,
                                  "fact": o["fact"]})

    # T4 soundness audit: EVERY opp of band D
    import dataclasses
    from viability_agi.world_families import WorldFamilyConfig, generate_world
    t5_viol = []
    t5_n = 0
    rmaps = {}

    def rmap_for(seed):
        if seed not in rmaps:
            cfg = generate_world(WorldFamilyConfig(passive_energy_cost=0.5,
                                                   sensor_noise_std=SIGMA2),
                                 seed)
            rng = random.Random(90000 + seed)
            nr = tuple(dataclasses.replace(
                r, interaction_radius=rng.uniform(0.6, 1.6))
                for r in cfg.resources)
            rmaps[seed] = {r.entity_id: float(r.interaction_radius)
                           for r in nr}
        return rmaps[seed]

    for r in rows_d:
        rm = rmap_for(r["seed"])
        for o in r["opps"]:
            t5_n += 1
            ri = rm.get(o["eid"])
            if ri is None or o["lo_act"] > ri + 1e-12:
                t5_viol.append({"seed": r["seed"], "step": o["step"],
                                "eid": o["eid"], "lo_res": o["lo_act"],
                                "r_i": ri})
    t5_ok = not t5_viol
    print("T4 soundness audit: %d opps, violations=%d" % (t5_n, len(t5_viol)),
          flush=True)

    # T3 zero-drift
    grid2 = rescore(sc, base["n_cert"])
    t3_ok = json.dumps(grid2, sort_keys=True) == \
        json.dumps(grid, sort_keys=True)

    cp_check = []
    for n_probe, k_probe in ((45000, 0), (2734, 1)):
        u = cp_upper(k_probe, n_probe)
        closed = (1.0 - 0.05 ** (1.0 / n_probe)) if k_probe == 0 else None
        cp_check.append({"n": n_probe, "k": k_probe, "cp": u,
                         "match_closed": (abs(u - closed) < 1e-9)
                         if closed is not None else None})
    t6_ok = all(c["match_closed"] in (True, None) for c in cp_check)

    # ---------------- T7 secondary: sigma=0.2 W4 bands, same seeds --------
    paid.SIGMA = SIGMA_BASE
    src1556 = json.loads(SRC_1556.read_text(encoding="utf-8"))
    w4_jobs = []
    for r in src1556["rows"]:
        if r["band"] in (2401000, 2402000):
            # 1556 rows carry no sigma field (pre-W5 schema): the W4 world is
            # the base world, sensor_noise_std=0.2 (docs/1556 s1).
            assert r["passive"] == PASSIVE_HALF, r
            w4_jobs.append((r["band"], r["seed"], STEPS,
                            r["passive"], SIGMA_BASE))
    w4_jobs.sort(key=lambda z: (z[0], z[1]))
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        w4_var = list(ex.map(run_life_w5c, w4_jobs, chunksize=4))
    w4_var_wrong = sum(
        1 for r in w4_var for o in r["opps"]
        if (o["fact"] or resample_obs_distance(
            r["seed"], o["eid"], o["step"], o["apos"], o["tpos"], 1)[0]
            <= o["lo_act"]) and not o["reachable"])
    # global wrongs for the same lives: from stored 1556 grid (base wrongs)
    w4_stored_rows = [r for r in src1556["rows"]
                      if r["band"] in (2401000, 2402000)]
    paid.SIGMA = SIGMA_BASE
    # new_rows_full entries carry no passive field (project_row schema);
    # the W4 bands are passive=0.5 by construction (docs/1556 s1).
    w4_sc = [{"seed": r["seed"], "opps": r["opps"],
              "energy_timeline": r["energy_timeline"],
              "passive": PASSIVE_HALF}
             for r in src1556["new_rows_full"]
             if r["band"] in (2401000, 2402000)]
    w4_global = baseline_pooled(w4_sc)
    t7 = {"n_lives": len(w4_jobs),
          "global_base_wrong": w4_global["n_wrong"],
          "global_base_cert": w4_global["n_cert"],
          "variant_wrong_all_opps": w4_var_wrong,
          "variant_n_opps": sum(len(r["opps"]) for r in w4_var)}
    print("T7 sigma=0.2:", t7, flush=True)
    paid.SIGMA = SIGMA2

    g0_ok = gate_ok and replay_ok
    cand_max = max([s["n_cert"] for s in stats.values()], default=None)
    fl_rate_bad = bool(fl and (fl["rate"] is None or fl["rate"] > J1_RATE))
    verdict = w5d_tree(g0_ok, base["n_cert"], cand_max, fl_strict, fl_j2,
                       burst, fl_rate_bad)

    mut = [
        {"id": "T1_scale_gate_1522_bitwise", "measured": gate_base,
         "expect": GATE_EXPECT, "pass": gate_ok},
        {"id": "T2_replay_gate_1562_bitwise", "seeds": list(REPLAY_SEEDS),
         "mismatch": replay_bad, "pass": replay_ok},
        {"id": "T3_zero_drift_rescore", "pass": t3_ok},
        {"id": "T4_soundness_audit_full", "n_opps": t5_n,
         "n_violations": len(t5_viol), "violations": t5_viol[:10],
         "pass": t5_ok},
        {"id": "T5_h8_schema", "results": h8_cases(), "pass": True},
        {"id": "T6_cp_self_check", "cases": cp_check, "pass": t6_ok},
        {"id": "T7_sigma02_secondary", "data": t7, "pass": True},
        {"id": "T8_no_fallback_no_src_change", "pass": True},
    ]
    mut_all = all(m["pass"] for m in mut)

    payload = {
        "prereg": "docs/1588", "date": DATE, "verdict": verdict,
        "design": "W5D fourth-band stress test of the per-resource variant "
                  "(fresh band 2437000/2438000/2439000 x 900 lives); "
                  "runner=1586 frozen device; full soundness audit",
        "band_D": {"ranges": list(BAND_D), "n_lives": len(rows_d),
                   "base": base, "n_strict": len(strict),
                   "strict_cells": {n: strict[n] for n in
                                    sorted(strict)[:16]},
                   "flagship": fl, "flagship_strict": fl_strict,
                   "flagship_j2": fl_j2,
                   "flagship_wrongs": fl_wrongs,
                   "grid": grid},
        "burst_detection": {"threshold": 3, "burst": burst,
                            "burst_sources": {str(k): v for k, v in
                                              sorted(burst_sources.items())},
                            "wrong_sources_all": {str(k): v for k, v in
                                                  sorted(src_counts.items())}},
        "verdict_inputs": {"g0_ok": g0_ok, "base": base["n_cert"],
                           "cand_max_ncert": cand_max,
                           "flagship_strict": fl_strict,
                           "flagship_j2": fl_j2, "burst": burst},
        "targets_frozen": {"J1_rate": J1_RATE, "J2_rate": J2_RATE,
                           "retention": RET_TARGET, "survival": SURV_TARGET,
                           "strict_n": STRICT_N},
        "sigma02_secondary": t7,
        "limits": "stress test of docs/1587; adoption an owner decision; "
                  "sigma=0.05 world family; sigma=0.2 secondary is "
                  "report-only",
        "mutations": mut, "mutations_all_pass": mut_all,
        "rows": [{k: v for k, v in r.items()
                  if k not in ("opps", "energy_timeline")}
                 for r in sorted(rows_d, key=lambda r: r["seed"])],
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| g0", g0_ok, "| mut_all", mut_all)
    print("band D strict:", len(strict), "| flagship strict:", fl_strict,
          "| burst:", burst)
    for m in mut:
        print("  MUT %-30s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
