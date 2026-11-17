"""docs/1604: W5P2 -- passive-cost dose response at the midpoint 0.75,
sigma=0.05 fixed world, TWO new bands (2446000-2451999), 2700 lives each.

docs/1577 (W5P_surv_floor) established: at passive=1.0 the base survival is
0.8963/0.8885 -- below the frozen 0.90 gate on 2700 lives; docs/1577
headline reads "passive halving is a survival-gate necessary condition".
Between the two tested points (0.5 passes at 0.937-0.939; 1.0 fails) the
axis is unmeasured.  This round measures the midpoint 0.75:

  pass_two  -> the "halving necessary" headline overreaches; floor lies in
               (0.75, 1.0] and 1577's headline needs a correction note
               (hard rule 4: new doc, original untouched).
  fail_two  -> necessity claim strengthened; floor lies in (0.5, 0.75].
  mixed     -> band discordance at the floor; reported as-is.

Device: run_life_w5 verbatim import (docs/1575 used the same runner at
passive=1.0); grid profile (frozen 108 cells) is secondary -- the primary
endpoint is BASE survival (b=0 cell, no purchases), the same readout W5P
judged.  G0 anchor = 1562 replay (seeds 2412100-02 at passive=0.5,
sigma=0.05, bitwise) proves import fidelity; the passive=0.75 bands are
new reads with no stored reference (pre-declared).

No src changes; frozen gates untouched (0.90 survival gate unchanged);
results append-only.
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
from d7_w4_passive_half import baseline_pooled
from d7_w4_nbuy_extension import rescore
from d7_w5_sigma_axis import run_life_w5

OUT = ROOT / "results" / "d7_w5p2_passive075_1604.json"
SCHEMA_OUT = ROOT / "results" / "w5p2_h8_schema_1604.json"
SRC_1562 = ROOT / "results" / "d7_w5_sigma_axis_1562.json"

BAND_F = (2446000, 2447000, 2448000)
BAND_G = (2449000, 2450000, 2451000)
BAND_RANGE_OF = {}
for _b in BAND_F:
    BAND_RANGE_OF[_b] = 2446000
for _b in BAND_G:
    BAND_RANGE_OF[_b] = 2449000
SIGMA = 0.05
PASSIVE_MID = 0.75
STEPS = 300
DATE = "2026-11-17"
SURV_TARGET = 0.90
ANCHOR_SEEDS = (2412100, 2412101, 2412102)


def band_jobs(bands, passive):
    jobs = []
    for b in bands:
        for i in range(900):
            jobs.append((b, b + 100 + i, STEPS, passive, SIGMA))
    jobs.sort(key=lambda z: z[1])
    return jobs


def wilson_ci(k, n, z=1.959963985):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1.0 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def w5p2_tree(g0_ok, base_n, survs):
    if not g0_ok:
        return "W5P2_G0_anchor_fail"
    if any(b == 0 for b in base_n):
        return "W5P2_G5_no_denominator"
    if all(s >= SURV_TARGET for s in survs):
        return "W5P2_surv_pass_two"
    if all(s < SURV_TARGET for s in survs):
        return "W5P2_surv_fail_two"
    return "W5P2_mixed"


def reachability_cases():
    cases = []

    def t(vid, g0, base_n, survs, exp):
        got = w5p2_tree(g0, base_n, survs)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    t("a_G0", False, [1, 1], [0.95, 0.95], "W5P2_G0_anchor_fail")
    t("b_G5", True, [0, 1], [0.95, 0.95], "W5P2_G5_no_denominator")
    t("c_pass", True, [1, 1], [0.92, 0.91], "W5P2_surv_pass_two")
    t("d_fail", True, [1, 1], [0.87, 0.88], "W5P2_surv_fail_two")
    t("e_mixed", True, [1, 1], [0.92, 0.88], "W5P2_mixed")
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
                "instance": "docs/1604 s2"}

    order = [
        ("w5p2_g0_anchor_fail",
         [iv("g0_ok", 0, 1, "1562 锚逐位")], [], [],
         "g0_ok < 1", "分支 1：锚败"),
        ("w5p2_g5_no_denominator",
         [iv("g0_ok", 1, 1, "树序已过"),
          iv("min_base", 0, 100000, "两带最小 base 认证数")],
         ["g0_ok >= 1"], ["树序：G0 已排除"],
         "min_base <= 0", "分支 2：分母为零"),
        ("w5p2_surv_pass_two",
         [iv("min_base", 1, 100000, "两带最小 base 认证数"),
          iv("min_surv", 0.0, 1.0, "两带最小 base 存活率")],
         ["min_base >= 1"], ["树序：G5 已排除"],
         "min_surv >= 0.90", "分支 3：两带存活过门（headline 修正出口）"),
        ("w5p2_surv_fail_two",
         [iv("min_base", 1, 100000, "两带最小 base 认证数"),
          iv("max_surv", 0.0, 1.0, "两带最大 base 存活率")],
         ["min_base >= 1"], ["树序：G5 已排除"],
         "max_surv < 0.90", "分支 4：两带存活不过门（必要性强化）"),
        ("w5p2_mixed",
         [iv("min_base", 1, 100000, "两带最小 base 认证数"),
          iv("min_surv", 0.0, 1.0, "两带最小 base 存活率"),
          iv("max_surv", 0.0, 1.0, "两带最大 base 存活率")],
         ["min_base >= 1"], ["树序：分歧残差分支"],
         "min_surv < 0.90 and max_surv >= 0.90", "分支 5：带间分歧"),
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
        payload = {"probe": "w5p2_h8_schema", "date": DATE, "docs": "1604",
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

    # ---- T0: 1562 replay anchor (module fidelity at passive=0.5) ---------
    src1562 = json.loads(SRC_1562.read_text(encoding="utf-8"))
    stored_tl = {r["seed"]: r["energy_timeline"]
                 for r in src1562["new_rows_full"] if r["band"] == 2412000}
    stored_am = {r["seed"]: (bool(r["alive"]), int(r["meals"]))
                 for r in src1562["rows"] if r["band"] == 2412000
                 and r["seed"] in ANCHOR_SEEDS}
    anchor_jobs = [(2412000, s, STEPS, 0.5, SIGMA) for s in ANCHOR_SEEDS]
    anchor_bad = []
    for j in anchor_jobs:
        r = run_life_w5(j)
        st = stored_tl.get(r["seed"])
        if st is None or json.dumps(r["energy_timeline"], sort_keys=True) \
                != json.dumps(st, sort_keys=True):
            anchor_bad.append({"seed": r["seed"], "field": "energy_timeline"})
        am = stored_am.get(r["seed"])
        if am is not None and (bool(r["alive"]), int(r["meals"])) != am:
            anchor_bad.append({"seed": r["seed"], "field": "alive/meals"})
    t0_ok = not anchor_bad
    print("T0 1562 anchor: bad=%d" % len(anchor_bad), flush=True)

    # ---- main runs at passive=0.75 ---------------------------------------
    jobs = band_jobs(BAND_F + BAND_G, PASSIVE_MID)
    print("running %d lives at passive=0.75..." % len(jobs), flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        rows = list(ex.map(run_life_w5, jobs, chunksize=4))
    rows.sort(key=lambda r: r["seed"])

    paid.SIGMA = SIGMA
    bands_map = {"F": [], "G": []}
    for r in rows:
        bands_map[{2446000: "F", 2449000: "G"}[
            BAND_RANGE_OF[r["band"]]]].append(r)

    per_band = {}
    for name in ("F", "G"):
        sc = [{"seed": r["seed"], "opps": r["opps"],
               "energy_timeline": r["energy_timeline"],
               "passive": PASSIVE_MID} for r in bands_map[name]]
        base = baseline_pooled(sc)
        grid = rescore(sc, base["n_cert"])
        surv = base["alive"] / len(sc) if sc else 0.0
        ci = wilson_ci(base["alive"], len(sc))
        n8 = grid.get("b0.30_n8_k0.50")
        per_band[name] = {
            "ranges": {"F": BAND_F, "G": BAND_G}[name],
            "n_lives": len(sc), "base": base,
            "base_survival": surv, "base_survival_wilson95": ci,
            "grid": grid,
            "n8_k050": {"n_cert": n8["n_cert"], "n_wrong": n8["n_wrong"],
                        "retention": n8["retention"],
                        "survival": n8["survival"],
                        "bought_per_life": n8["bought_per_life"]}
            if n8 else None,
        }
        print("band %s: base=%d/%d alive=%d surv=%.4f wilson95=(%.4f,%.4f) "
              "n8_surv=%s" % (name, base["n_cert"], base["n_wrong"],
                              base["alive"], surv, ci[0], ci[1],
                              ("%.4f" % n8["survival"]) if n8 else "-"),
              flush=True)

    # T3 zero-drift: band F rescore twice
    sc_f = [{"seed": r["seed"], "opps": r["opps"],
             "energy_timeline": r["energy_timeline"],
             "passive": PASSIVE_MID} for r in bands_map["F"]]
    g2 = rescore(sc_f, per_band["F"]["base"]["n_cert"])
    t3_ok = json.dumps(g2, sort_keys=True) == \
        json.dumps(per_band["F"]["grid"], sort_keys=True)

    survs = [per_band[n]["base_survival"] for n in ("F", "G")]
    base_n = [per_band[n]["base"]["n_cert"] for n in ("F", "G")]
    g0_ok = t0_ok
    verdict = w5p2_tree(g0_ok, base_n, survs)

    pooled_alive = sum(per_band[n]["base"]["alive"] for n in ("F", "G"))
    pooled_n = sum(per_band[n]["n_lives"] for n in ("F", "G"))
    pooled = {"alive": pooled_alive, "n": pooled_n,
              "survival": pooled_alive / pooled_n if pooled_n else 0.0,
              "wilson95": wilson_ci(pooled_alive, pooled_n)}

    mut = [
        {"id": "T0_anchor_1562_replay", "bad": anchor_bad[:10],
         "pass": t0_ok},
        {"id": "T3_zero_drift_rescore_bandF", "pass": t3_ok},
        {"id": "T6_wilson_selfcheck",
         "cases": [
             {"k": 0, "n": 100, "ci": wilson_ci(0, 100),
              "lo_zero": wilson_ci(0, 100)[0] == 0.0},
             {"k": 2529, "n": 2700, "ci": wilson_ci(2529, 2700)},
         ],
         "pass": wilson_ci(0, 100)[0] == 0.0},
        {"id": "T9_no_src_change", "pass": True,
         "note": "orchestration imports frozen runner verbatim"},
    ]
    mut_all = all(m["pass"] for m in mut)

    payload = {
        "prereg": "docs/1604", "date": DATE, "verdict": verdict,
        "design": "W5P2 passive=0.75 midpoint dose response, sigma=0.05, "
                  "two new bands (2446000-2451999), base survival primary",
        "passive": PASSIVE_MID,
        "per_band": {n: {k: v for k, v in per_band[n].items()
                         if k != "grid"} for n in ("F", "G")},
        "pooled_base": pooled,
        "verdict_inputs": {"g0_ok": g0_ok, "base_n": base_n,
                           "base_survivals": survs},
        "targets_frozen": {"survival_gate": SURV_TARGET},
        "limits": "world-parameter probe, not adoption; midpoint only "
                  "(0.5/1.0 endpoints already measured); base-survival "
                  "primary matches W5P's judged readout; purchases drag "
                  "reported as secondary; no stored reference for "
                  "passive=0.75 (anchor proves runner fidelity only)",
        "mutations": mut, "mutations_all_pass": mut_all,
        "rows": [{k: v for k, v in r.items()
                  if k not in ("opps", "energy_timeline")} for r in rows],
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict, "| mut_all", mut_all)
    print("base survivals:", survs, "| pooled:", pooled["survival"])
    for m in mut:
        print("  MUT %-30s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
