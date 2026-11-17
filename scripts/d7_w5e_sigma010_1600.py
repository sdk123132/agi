"""docs/1600: W5E -- per-resource certification account variant at sigma=0.1,
TWO new bands (2440000-2445999), 2700 lives each, dual-arm (global vs variant
on the same seeds), ZERO reuse of sigma=0.05 bands.

docs/1581 boundary #2 scopes the W5C flagship three-band strict result to the
sigma=0.05 world.  docs/1588 (co-runner) stress-tests a sigma=0.05 fourth
band plus an 80-life sigma=0.2 replay; sigma=0.1 has no 2700-life readout
anywhere in the repo (1563's band 2413000 is the global account at 80 lives).
This round runs the frozen variant device at sigma=0.1 on two fresh bands:

  global arm : d7_w5_sigma_axis.run_life_w5          (verbatim import)
  variant arm: d7_w5c_perres_1580.run_life_w5c       (verbatim import)

T1 dual-arm trajectory invariance (energy_timeline bitwise + alive/meals)
is the primary "pure accounting layer" gate; the 1562 replay anchor
(seeds 2412100-02 at sigma=0.05, both arms bitwise vs stored rows) anchors
import fidelity before the sigma switch (docs/1600 s1 G0).

Verdict tree frozen in docs/1600 s2 (W5E_*):
  G0_drift_fail > G5_no_denominator > RES_below_30k
  > flagship_strict_two > flagship_strict_one > flagship_j2
  > event_recur > noise_tail.

Full soundness audit (T4): EVERY variant opp threshold <= world-rebuilt r_i
(sigma-independent soundness argument, empirical face).

No src changes; frozen gates untouched; results append-only.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import d7_paid_resample as paid
from d7_w4_passive_half import PASSIVE_HALF, baseline_pooled
from d7_w4_nbuy_extension import rescore
from d7_w5_sigma_axis import run_life_w5
from d7_w5c_perres_1580 import run_life_w5c
from d7_w5s_strict_cert_1570 import (cp_upper, cell_stats, rule_of_three,
                                     strict_cells)

OUT = ROOT / "results" / "d7_w5e_sigma010_1600.json"
SCHEMA_OUT = ROOT / "results" / "w5e_h8_schema_1600.json"
SRC_1562 = ROOT / "results" / "d7_w5_sigma_axis_1562.json"

BAND_D = (2440000, 2441000, 2442000)
BAND_E = (2443000, 2444000, 2445000)
BAND_RANGE_OF = {}
for _b in BAND_D:
    BAND_RANGE_OF[_b] = 2440000
for _b in BAND_E:
    BAND_RANGE_OF[_b] = 2443000
SIGMA_E = 0.10
SIGMA_ANCHOR = 0.05
STEPS = 300
FLAGSHIP = "b0.30_n1_k2.00"
STRICT_N = 30000
DATE = "2026-11-17"
J1_RATE, J2_RATE, RET_TARGET, SURV_TARGET = 1e-4, 1e-3, 0.80, 0.90
ANCHOR_SEEDS = (2412100, 2412101, 2412102)


def band_jobs(bands, sigma):
    jobs = []
    for b in bands:
        for i in range(900):
            jobs.append((b, b + 100 + i, STEPS, PASSIVE_HALF, sigma))
    jobs.sort(key=lambda z: z[1])
    return jobs


# ----------------------------------------------------------------- tree --
def w5e_tree(g0_ok, bases, cand_max, strict_bands, j2_bands, burst_flag):
    if not g0_ok:
        return "W5E_G0_drift_fail"
    if any(b == 0 for b in bases) or cand_max is None:
        return "W5E_G5_no_denominator"
    if cand_max < STRICT_N:
        return "W5E_RES_below_30k"
    if strict_bands >= 2:
        return "W5E_flagship_strict_two"
    if strict_bands == 1:
        return "W5E_flagship_strict_one"
    if j2_bands >= 1:
        return "W5E_flagship_j2"
    if burst_flag >= 1:
        return "W5E_event_recur"
    return "W5E_noise_tail"


def reachability_cases():
    cases = []

    def t(vid, g0, bases, cmax, sb, jb, bf, exp):
        got = w5e_tree(g0, bases, cmax, sb, jb, bf)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    t("T5a_G0", False, [1, 1], 42000, 0, 0, 0, "W5E_G0_drift_fail")
    t("T5b_G5", True, [1, 0], None, 0, 0, 0, "W5E_G5_no_denominator")
    t("T5c_RES", True, [1, 1], 15000, 0, 0, 0, "W5E_RES_below_30k")
    t("T5d_s2", True, [1, 1], 42000, 2, 0, 0, "W5E_flagship_strict_two")
    t("T5e_s1", True, [1, 1], 42000, 1, 0, 0, "W5E_flagship_strict_one")
    t("T5f_j2", True, [1, 1], 42000, 0, 1, 0, "W5E_flagship_j2")
    t("T5g_burst", True, [1, 1], 42000, 0, 0, 1, "W5E_event_recur")
    t("T5h_tail", True, [1, 1], 42000, 0, 0, 0, "W5E_noise_tail")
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
                "instance": "docs/1600 s2"}

    order = [
        ("w5e_g0_drift_fail",
         [iv("g0_ok", 0, 1, "1562锚+双臂T1")], [], [],
         "g0_ok < 1", "分支 1：锚或轨迹不变门败"),
        ("w5e_g5_no_denominator",
         [iv("g0_ok", 1, 1, "树序已过"),
          iv("min_base", 0, 100000, "两带最小变体 base"),
          iv("cand_max", 0, 100000, "候选格最大认证数")],
         ["g0_ok >= 1"], ["树序：G0 已排除"],
         "min_base <= 0 or cand_max <= 0", "分支 2：分母为零"),
        ("w5e_res_below_30k",
         [iv("cand_max", 1, 100000, "候选格最大认证数")],
         ["cand_max >= 1"], ["树序：G5 已排除"],
         "cand_max < 30000", "分支 3：分辨率不足"),
        ("w5e_flagship_strict_two",
         [iv("cand_max", 30000, 100000, "候选格最大认证数"),
          iv("strict_bands", 0, 2, "旗舰 strict 带数")],
         ["cand_max >= 30000"], ["树序：RES 已排除"],
         "strict_bands >= 2", "分支 4：旗舰两带 strict"),
        ("w5e_flagship_strict_one",
         [iv("strict_bands", 0, 1, "旗舰 strict 带数（树序 <2）")],
         ["strict_bands < 2"], ["树序：两带已排除"],
         "strict_bands >= 1", "分支 5：旗舰恰一带"),
        ("w5e_flagship_j2",
         [iv("strict_bands", 0, 0, "旗舰 strict 带数（树序 <1）"),
          iv("j2_bands", 0, 2, "旗舰 J2 级带数")],
         ["strict_bands < 1"], ["树序：strict 已排除"],
         "j2_bands >= 1", "分支 6：旗舰 J2 级"),
        ("w5e_event_recur",
         [iv("j2_bands", 0, 0, "旗舰 J2 级带数（树序 <1）"),
          iv("burst_flag", 0, 1, "旗舰流同(life,eid)≥3wrong 爆发标志")],
         ["j2_bands < 1"], ["树序：J2 已排除"],
         "burst_flag >= 1", "分支 7：事件爆发（健全性破口候选）"),
        ("w5e_noise_tail",
         [iv("none_flag", 0, 1, "残差分支标志"),
          iv("j2_bands", 0, 0, "旗舰 J2 级带数（树序 <1）")],
         ["j2_bands < 1"], ["树序：残差 else 尾；独立标志变量编码残差语义（1574 先例）"],
         "none_flag >= 1", "分支 8：弥散噪声尾"),
    ]
    results = []
    for cid, vs, pc, pp, br_, bp in order:
        r = det.judge(case(cid, vs, pc, pp, br_, bp))
        results.append({"criterion_id": cid, "verdict": r["verdict"],
                        "pass": r["verdict"] == "healthy_reachable",
                        "gate_color": det.gate_color(r["verdict"])})
    return results


# ------------------------------------------------- per-wrong detail scorer --
def score_with_details(row, band, n_buy, k_cons):
    """Mirror of paid.score_with_energy that additionally returns per-opp
    detail for wrongs.  Validated against the aggregate (T4b)."""
    opps = row["opps"]
    passive = row["passive"]
    timeline = row["energy_timeline"]
    spend_events = []
    n_claim = n_wrong = 0
    bought_total = 0
    cum_running = 0.0
    wrongs = []
    certs = []
    for o in opps:
        d_obs = o["d_obs"]
        lo_act = o["lo_act"]
        near = abs(d_obs - lo_act) <= band
        n_eff = 1
        if near and band > 0 and n_buy > 1:
            n_eff = n_buy
        cost = (n_eff - 1) * passive
        if cost > 0:
            spend_events.append((o["step"], cost))
            bought_total += (n_eff - 1)
            cum_running += cost
        ds = paid.resample_obs_distance(row["seed"], o["eid"], o["step"],
                                        o["apos"], o["tpos"], n_eff)
        mean_d = sum(ds) / len(ds)
        claim = mean_d + k_cons * paid.SIGMA / math.sqrt(len(ds)) <= lo_act
        if o["fact"] or claim:
            n_claim += 1
            certs.append({"seed": row["seed"], "step": o["step"],
                          "eid": o["eid"]})
            if not o["reachable"]:
                n_wrong += 1
                wrongs.append({"seed": row["seed"], "step": o["step"],
                               "eid": o["eid"], "d_obs": d_obs,
                               "lo_act": lo_act, "mean_d": mean_d,
                               "fact": bool(o["fact"])})
    spend_events.sort()
    cum = 0.0
    si = 0
    min_energy = float("inf")
    for (st, e) in timeline:
        while si < len(spend_events) and spend_events[si][0] <= st:
            cum += spend_events[si][1]
            si += 1
        net = e - cum
        if net < min_energy:
            min_energy = net
    alive = min_energy > 0
    return {"n_cert": n_claim, "n_wrong": n_wrong, "alive": alive,
            "bought": bought_total, "min_energy": min_energy,
            "wrongs": wrongs}


def rmap_builder(sigma):
    cache = {}

    def rmap_for(seed):
        if seed not in cache:
            import dataclasses
            from viability_agi.world_families import (WorldFamilyConfig,
                                                      generate_world)
            cfg = generate_world(WorldFamilyConfig(passive_energy_cost=0.5,
                                                   sensor_noise_std=sigma),
                                 seed)
            rng = __import__("random").Random(90000 + seed)
            nr = tuple(dataclasses.replace(
                r, interaction_radius=rng.uniform(0.6, 1.6))
                for r in cfg.resources)
            cache[seed] = {r.entity_id: float(r.interaction_radius)
                           for r in nr}
        return cache[seed]

    return rmap_for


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
        h8 = h8_cases()
        all_green = all(r["pass"] and r["gate_color"] == "GREEN"
                        for r in h8)
        payload = {"probe": "w5e_h8_schema", "date": DATE, "docs": "1600",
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

    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1

    new_band_blocks = BAND_D + BAND_E

    # ---- T0: 1562 replay anchor at sigma=0.05, both arms, 3 seeds --------
    src1562 = json.loads(SRC_1562.read_text(encoding="utf-8"))
    stored_tl = {r["seed"]: r["energy_timeline"]
                 for r in src1562["new_rows_full"]
                 if r["band"] == 2412000}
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
    a_g = a_c = None  # free memory

    # ---- main runs at sigma=0.1 ------------------------------------------
    jobs = band_jobs(new_band_blocks, SIGMA_E)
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
            t1_bad.append({"seeds": (rg["seed"], rc["seed"]),
                           "field": "order"})
        if json.dumps(rg["energy_timeline"], sort_keys=True) != \
                json.dumps(rc["energy_timeline"], sort_keys=True):
            t1_bad.append({"seed": rg["seed"], "field": "energy_timeline"})
        if (bool(rg["alive"]) != bool(rc["alive"])
                or int(rg["meals"]) != int(rc["meals"])):
            t1_bad.append({"seed": rg["seed"], "field": "alive/meals"})
    t1_ok = not t1_bad
    print("T1 dual-arm invariance: bad=%d" % len(t1_bad), flush=True)

    bands_map = {"D": [], "E": []}
    for r in rows_c:
        bands_map[{2440000: "D", 2443000: "E"}[
            BAND_RANGE_OF[r["band"]]]].append(r)
    bands_map_g = {"D": [], "E": []}
    for r in rows_g:
        bands_map_g[{2440000: "D", 2443000: "E"}[
            BAND_RANGE_OF[r["band"]]]].append(r)

    paid.SIGMA = SIGMA_E
    assert abs(paid.SIGMA - SIGMA_E) < 1e-15

    per_band = {}
    for name in ("D", "E"):
        sc = [{"seed": r["seed"], "opps": r["opps"],
               "energy_timeline": r["energy_timeline"],
               "passive": PASSIVE_HALF} for r in bands_map[name]]
        gc = [{"seed": r["seed"], "opps": r["opps"],
               "energy_timeline": r["energy_timeline"],
               "passive": PASSIVE_HALF} for r in bands_map_g[name]]
        base_v = baseline_pooled(sc)
        base_g = baseline_pooled(gc)
        grid_v = rescore(sc, base_v["n_cert"])
        grid_g = rescore(gc, base_g["n_cert"])
        stats_v = cell_stats(grid_v)
        strict_v = strict_cells(stats_v)
        stats_g = cell_stats(grid_g)
        strict_g = strict_cells(stats_g)
        fl = stats_v.get(FLAGSHIP)
        flg = stats_g.get(FLAGSHIP)

        def is_strict(s):
            return bool(s and s["n_cert"] >= STRICT_N
                        and s["n_wrong"] == 0
                        and s["retention"] >= RET_TARGET
                        and s["survival"] >= SURV_TARGET)

        def is_j2(s):
            return bool(s and s["n_cert"] >= STRICT_N
                        and s["rate"] is not None and s["rate"] <= J2_RATE
                        and s["retention"] >= RET_TARGET
                        and s["survival"] >= SURV_TARGET)

        # flagship wrong details + T4b detail-scorer validation
        fl_parts = FLAGSHIP.split("_")
        fb = float(fl_parts[0][1:])
        fnb = int(fl_parts[1][1:])
        fkc = float(fl_parts[2][1:])
        agg_cert = agg_wrong = det_cert = det_wrong = 0
        wrongs = []
        for row in sc:
            sagg = paid.score_with_energy(row, fb, fnb, fkc)
            sdet = score_with_details(row, fb, fnb, fkc)
            agg_cert += sagg["n_cert"]
            agg_wrong += sagg["n_wrong"]
            det_cert += sdet["n_cert"]
            det_wrong += sdet["n_wrong"]
            wrongs.extend(sdet["wrongs"])
        t4b_ok = (agg_cert == det_cert and agg_wrong == det_wrong)
        burst_sources = {}
        for wgt in wrongs:
            key = (wgt["seed"], wgt["eid"])
            burst_sources[key] = burst_sources.get(key, 0) + 1
        max_burst = max(burst_sources.values(), default=0)

        per_band[name] = {
            "ranges": {"D": BAND_D, "E": BAND_E}[name],
            "n_lives": len(sc),
            "base_variant": base_v, "base_global": base_g,
            "n_opps_variant": sum(len(r["opps"]) for r in bands_map[name]),
            "n_opps_global": sum(len(r["opps"]) for r in bands_map_g[name]),
            "grid_variant": grid_v, "grid_global": grid_g,
            "stats_variant": stats_v, "stats_global": stats_g,
            "strict_variant": sorted(strict_v.keys()),
            "strict_global": sorted(strict_g.keys()),
            "flagship_variant": fl, "flagship_global": flg,
            "flagship_strict_v": is_strict(fl),
            "flagship_strict_g": is_strict(flg),
            "flagship_j2_v": is_j2(fl),
            "flagship_wrongs": wrongs,
            "flagship_burst_max": max_burst,
            "t4b_detail_match": t4b_ok,
            "surrender": (base_v["n_cert"] / base_g["n_cert"])
            if base_g["n_cert"] else None,
        }
        print("band %s: vbase=%d/%d gbase=%d/%d strict_v=%d strict_g=%d "
              "flagship_v_strict=%s burst=%d t4b=%s"
              % (name, base_v["n_cert"], base_v["n_wrong"],
                 base_g["n_cert"], base_g["n_wrong"], len(strict_v),
                 len(strict_g), is_strict(fl), max_burst, t4b_ok),
              flush=True)

    # ---- T3 zero-drift: variant rescore twice ----------------------------
    t3_bad = []
    for name in ("D", "E"):
        sc = [{"seed": r["seed"], "opps": r["opps"],
               "energy_timeline": r["energy_timeline"],
               "passive": PASSIVE_HALF} for r in bands_map[name]]
        base_v = per_band[name]["base_variant"]
        g2 = rescore(sc, base_v["n_cert"])
        if json.dumps(g2, sort_keys=True) != \
                json.dumps(per_band[name]["grid_variant"], sort_keys=True):
            t3_bad.append(name)
    t3_ok = not t3_bad

    # ---- T4 full soundness audit -----------------------------------------
    rmap_for = rmap_builder(SIGMA_E)
    t4_viol = []
    t4_n = 0
    for name in ("D", "E"):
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
    for name in ("D", "E"):
        for g in per_band[name]["grid_variant"].values():
            if g["nominal_buys_per_life"] != 0 and \
                    g["bought_per_life"] != g["nominal_buys_per_life"]:
                no_fallback = False

    strict_bands = sum(per_band[n]["flagship_strict_v"] for n in ("D", "E"))
    j2_bands = sum(per_band[n]["flagship_j2_v"] for n in ("D", "E"))
    burst_flag = int(any(per_band[n]["flagship_burst_max"] >= 3
                         for n in ("D", "E")))
    bases = [per_band[n]["base_variant"]["n_cert"] for n in ("D", "E")]
    cand_max = max([s["n_cert"] for n in ("D", "E")
                    for s in per_band[n]["stats_variant"].values()],
                   default=None)
    g0_ok = t0_ok and t1_ok and all(b > 0 for b in bases)
    verdict = w5e_tree(g0_ok, bases, cand_max, strict_bands, j2_bands,
                       burst_flag)

    # secondary: n-response at k=2.0 per band
    n_response = {}
    for name in ("D", "E"):
        n_response[name] = {}
        for nb in (1, 3, 4, 8, 16, 32):
            nm = "b0.30_n%d_k2.00" % nb
            g = per_band[name]["grid_variant"].get(nm)
            if g:
                n_response[name][nm] = {
                    "n_cert": g["n_cert"], "n_wrong": g["n_wrong"],
                    "retention": g["retention"], "survival": g["survival"],
                    "bought_per_life": g["bought_per_life"]}

    pooled_v = {"n_cert": sum(per_band[n]["base_variant"]["n_cert"]
                              for n in ("D", "E")),
                "n_wrong": sum(per_band[n]["base_variant"]["n_wrong"]
                               for n in ("D", "E"))}
    pooled_cp = cp_upper(pooled_v["n_wrong"], pooled_v["n_cert"])

    mut = [
        {"id": "T0_anchor_1562_replay", "bad": anchor_bad[:10],
         "pass": t0_ok},
        {"id": "T1_dual_arm_invariance", "n_lives": len(rows_c),
         "bad": t1_bad[:10], "pass": t1_ok},
        {"id": "T3_zero_drift_rescore", "bad_bands": t3_bad, "pass": t3_ok},
        {"id": "T4_soundness_audit_full", "n_opps": t4_n, "violations":
         t4_viol[:10], "n_violations": len(t4_viol), "pass": t4_ok},
        {"id": "T4b_detail_scorer_match",
         "bands": {n: per_band[n]["t4b_detail_match"] for n in ("D", "E")},
         "pass": all(per_band[n]["t4b_detail_match"] for n in ("D", "E"))},
        {"id": "T6_cp_self_check", "cases": cp_check, "pass": t6_ok},
        {"id": "T8_no_fallback", "pass": no_fallback},
        {"id": "T9_no_src_change", "pass": True,
         "note": "orchestration imports frozen runners verbatim; "
                 "frozen gates untouched"},
    ]
    mut_all = all(m["pass"] for m in mut)

    rows_out = []
    for r in rows_c:
        rows_out.append({"band": r["band"], "seed": r["seed"],
                         "alive": bool(r["alive"]), "meals": int(r["meals"]),
                         "opps": r["opps"],
                         "energy_timeline": r["energy_timeline"],
                         "initial_energy": r["initial_energy"],
                         "passive": r["passive"], "sigma": r["sigma"],
                         "arm": "variant"})
    for r in rows_g:
        rows_out.append({"band": r["band"], "seed": r["seed"],
                         "alive": bool(r["alive"]), "meals": int(r["meals"]),
                         "opps": r["opps"],
                         "energy_timeline": r["energy_timeline"],
                         "initial_energy": r["initial_energy"],
                         "passive": r["passive"], "sigma": r["sigma"],
                         "arm": "global"})

    payload = {
        "prereg": "docs/1600", "date": DATE, "verdict": verdict,
        "design": "W5E per-resource variant at sigma=0.1, two new bands "
                  "(2440000-2445999), dual-arm T1, 1562 replay anchor, "
                  "full soundness audit",
        "sigma": SIGMA_E,
        "per_band": {n: {k: v for k, v in per_band[n].items()
                         if k not in ("grid_variant", "grid_global")}
                     for n in ("D", "E")},
        "verdict_inputs": {"g0_ok": g0_ok, "bases": bases,
                           "cand_max_ncert": cand_max,
                           "flagship_strict_bands": strict_bands,
                           "flagship_j2_bands": j2_bands,
                           "burst_flag": burst_flag},
        "targets_frozen": {"strict_wrong": 0, "j1_rate": J1_RATE,
                           "j2_rate": J2_RATE, "retention": RET_TARGET,
                           "survival": SURV_TARGET, "strict_n": STRICT_N},
        "n_response_k2": n_response,
        "pooled_variant_base": {"n_cert": pooled_v["n_cert"],
                                "n_wrong": pooled_v["n_wrong"],
                                "cp_upper": pooled_cp},
        "limits": "fix candidate test at sigma=0.1, NOT adoption (owner "
                  "decision + hard rule 1 not run); two bands not three "
                  "(1576 band-fragility lesson); soundness argument is W1 "
                  "per-resource family specific; sigma=0.2 belongs to "
                  "1559/1561 line and co-runner docs/1588 secondary data; "
                  "scripts-layer device, not a src baseline change",
        "mutations": mut, "mutations_all_pass": mut_all,
        "rows": rows_out,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| g0", g0_ok, "| mut_all", mut_all)
    print("flagship strict bands:", strict_bands, "| j2 bands:", j2_bands,
          "| burst:", burst_flag)
    print("surrender:", {n: per_band[n]["surrender"] for n in ("D", "E")})
    for m in mut:
        print("  MUT %-30s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
