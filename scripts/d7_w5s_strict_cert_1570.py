"""docs/1570: W5S -- large-sample STRICT certification at sigma=0.05.

docs/1569 honest boundary: the J1 reading (0/2616 pooled) is a sampling
zero whose Rule-of-Three upper bound (1.15e-3) exceeds 1e-4, so J1 is not
strictly certifiable at 80-lives sample sizes.  This round scales each of
TWO independent bands to 2700 lives (~42k certs/cell >= the 30,000
Rule-of-Three threshold) so that a 0-wrong cell certifies rate <= 1e-4
with an exact one-sided 95% Clopper-Pearson upper bound of ~7.2e-5.

ZERO device change: run_life_w5 / rescore / baseline_pooled / gate
constants imported verbatim from d7_w5_sigma_axis / d7_w4_passive_half /
d7_w4_nbuy_extension (same import set as d7_w5r_band2_1568).  This script
only orchestrates: the two G0 gates (replay + scale), 6 band-ranges x 900
lives, the frozen 108-cell scoring grid with paid.SIGMA=0.05 patched+
asserted, the strict-J1/J2 decision tree, and the zero-drift second pass.

Verdict tree frozen in docs/1570 s2 (W5S_*), ordered mutually exclusive:
  G0_drift_fail > G5_no_denominator > RES_below_30k
  > J1_strict_two_bands > J1_strict_one_band > J1_point_only
  > J2_pooled_strict > J2_one_band > rate_floor_above.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import sys
from math import exp, lgamma, log, log1p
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

OUT = ROOT / "results" / "d7_w5s_strict_cert_1570.json"
SRC_1562 = ROOT / "results" / "d7_w5_sigma_axis_1562.json"
SRC_1568 = ROOT / "results" / "d7_w5r_band2_1568.json"
SRC_1558 = ROOT / "results" / "d7_w4_nbuy_extension_1558_v2.json"

BAND_A_RANGES = (2416000, 2417000, 2418000)
BAND_B_RANGES = (2419000, 2421000, 2422000)
LIVES_PER_RANGE = 900
SIGMA2 = 0.05
REPLAY_SEEDS = (2412100, 2412101, 2412102)
STRICT_N = 30000
DATE = "2026-11-17"


# ---------------------------------------------------------------- statistics
def _binom_logpmf(n, j, p):
    if p <= 0.0:
        return 0.0 if j == 0 else float("-inf")
    if p >= 1.0:
        return 0.0 if j == n else float("-inf")
    return (lgamma(n + 1) - lgamma(j + 1) - lgamma(n - j + 1)
            + j * log(p) + (n - j) * log1p(-p))


def binom_cdf(k, n, p):
    if p <= 0.0:
        return 1.0
    if p >= 1.0:
        return 1.0 if k >= n else 0.0
    total = 0.0
    for j in range(k + 1):
        total += exp(_binom_logpmf(n, j, p))
    return min(total, 1.0)


def cp_upper(k, n):
    """Exact one-sided 95% Clopper-Pearson upper bound (bisection)."""
    if n <= 0:
        return None
    if k >= n:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if binom_cdf(k, n, mid) > 0.05:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-15:
            break
    return 0.5 * (lo + hi)


def rule_of_three(k, n):
    return ((k + 3) / n) if n else None


# ---------------------------------------------------------------- tree
def w5s_tree(g0_ok, n_bases, cand_max_ncert, strict_both, strict_any,
             point_j1_any, j2_pooled_ok, j2_band_any):
    """Frozen tree, docs/1570 s2 (ordered, mutually exclusive)."""
    if not g0_ok:
        return "W5S_G0_drift_fail"
    if n_bases == 0 or cand_max_ncert is None:
        return "W5S_G5_no_denominator"
    if cand_max_ncert < STRICT_N:
        return "W5S_RES_below_30k"
    if strict_both:
        return "W5S_J1_strict_two_bands"
    if strict_any:
        return "W5S_J1_strict_one_band"
    if point_j1_any:
        return "W5S_J1_point_only"
    if j2_pooled_ok:
        return "W5S_J2_pooled_strict"
    if j2_band_any:
        return "W5S_J2_one_band"
    return "W5S_rate_floor_above"


def reachability_cases():
    good = {"n_cert": 42000, "n_wrong": 0, "retention": 0.99,
            "rate": 0.0, "alive": 2650, "survival": 0.98,
            "bought_per_life": 0.0, "nominal_buys_per_life": 0.0,
            "b": 0.30, "n_buy": 1, "k_cons": 1.50}
    cases = []

    def t(vid, g0, n_bases, cmax, sboth, sany, pj1, j2p, j2b, exp):
        got = w5s_tree(g0, n_bases, cmax, sboth, sany, pj1, j2p, j2b)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    t("T5a_G0", False, 2, 42000, False, False, False, False, False,
      "W5S_G0_drift_fail")
    t("T5b_G5", True, 0, None, False, False, False, False, False,
      "W5S_G5_no_denominator")
    t("T5c_RES", True, 2, 15000, False, False, False, False, False,
      "W5S_RES_below_30k")
    t("T5d_J1two", True, 2, 42000, True, True, False, False, False,
      "W5S_J1_strict_two_bands")
    t("T5e_J1one", True, 2, 42000, False, True, False, False, False,
      "W5S_J1_strict_one_band")
    t("T5f_J1point", True, 2, 42000, False, False, True, False, False,
      "W5S_J1_point_only")
    t("T5g_J2pooled", True, 2, 42000, False, False, False, True, False,
      "W5S_J2_pooled_strict")
    t("T5h_J2band", True, 2, 42000, False, False, False, False, True,
      "W5S_J2_one_band")
    t("T5i_floor", True, 2, 42000, False, False, False, False, False,
      "W5S_rate_floor_above")
    return cases


# ---------------------------------------------------------------- helpers
def project_row(r):
    return {"band": r["band"], "seed": r["seed"],
            "opps": r["opps"], "energy_timeline": r["energy_timeline"]}


def _bits(r):
    return json.dumps(project_row(r), sort_keys=True, default=list)


def band_jobs(ranges):
    jobs = []
    for b in ranges:
        for i in range(LIVES_PER_RANGE):
            jobs.append((b, b + 100 + i, STEPS, PASSIVE_HALF, SIGMA2))
    jobs.sort(key=lambda z: z[1])
    return jobs


def cell_stats(grid):
    """Candidate cells (ret target met, rate defined) with CP bounds."""
    out = {}
    for name, g in grid.items():
        if g["retention"] >= RET_TARGET and g["rate"] is not None:
            n, k = g["n_cert"], g["n_wrong"]
            out[name] = {"n_cert": n, "n_wrong": k, "rate": g["rate"],
                         "retention": g["retention"],
                         "survival": g["survival"],
                         "alive": g["alive"],
                         "bought_per_life": g["bought_per_life"],
                         "cp_upper": cp_upper(k, n),
                         "rule_of_three": rule_of_three(k, n)}
    return out


def strict_cells(stats):
    return {name: s for name, s in stats.items()
            if s["n_cert"] >= STRICT_N and s["n_wrong"] == 0
            and s["retention"] >= RET_TARGET
            and s["survival"] >= SURV_TARGET}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--smoke", action="store_true",
                    help="tiny-path smoke run; writes to logs/, not results/")
    args = ap.parse_args()
    if args.smoke:
        globals()["LIVES_PER_RANGE"] = 2
        globals()["BAND_A_RANGES"] = (2416000,)
        globals()["BAND_B_RANGES"] = (2419000,)
        out_path = ROOT / "logs" / "_smoke_w5s_1570.json"
    else:
        out_path = OUT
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
    jobs_a, jobs_b = band_jobs(BAND_A_RANGES), band_jobs(BAND_B_RANGES)
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        gate_rows = list(ex.map(run_life_w5, gate_jobs, chunksize=2))
        rows_a = list(ex.map(run_life_w5, jobs_a, chunksize=4))
        rows_b = list(ex.map(run_life_w5, jobs_b, chunksize=4))

    paid.SIGMA = 0.2
    gate_base = baseline_pooled(gate_rows)
    gate_ok = (gate_base["n_cert"] == GATE_EXPECT["n_cert"]
               and gate_base["n_wrong"] == GATE_EXPECT["n_wrong"]
               and gate_base["alive"] == GATE_EXPECT["alive"])

    # ---- scoring at sigma=0.05 (per band) ---------------------------------
    def to_scoring(rows):
        return [{"seed": r["seed"], "opps": r["opps"],
                 "energy_timeline": r["energy_timeline"],
                 "passive": PASSIVE_HALF} for r in rows]

    sc_a, sc_b = to_scoring(rows_a), to_scoring(rows_b)
    sigma_ok = all(r["sigma"] == SIGMA2 for r in rows_a + rows_b)
    paid.SIGMA = SIGMA2
    sigma_assert = {"sigma_set": SIGMA2, "sigma_read": paid.SIGMA,
                    "ok": paid.SIGMA == SIGMA2}
    base_a, base_b = baseline_pooled(sc_a), baseline_pooled(sc_b)
    grid_a = rescore(sc_a, base_a["n_cert"])
    grid_b = rescore(sc_b, base_b["n_cert"])

    # ---- strict / point / pooled evaluations ------------------------------
    stats_a, stats_b = cell_stats(grid_a), cell_stats(grid_b)
    strict_a, strict_b = strict_cells(stats_a), strict_cells(stats_b)
    strict_common = sorted(set(strict_a) & set(strict_b))
    strict_any = bool(strict_a or strict_b)

    point_j1_a = {n: s for n, s in stats_a.items()
                  if s["rate"] <= J1_RATE and s["survival"] >= SURV_TARGET}
    point_j1_b = {n: s for n, s in stats_b.items()
                  if s["rate"] <= J1_RATE and s["survival"] >= SURV_TARGET}
    point_j1_any = bool(point_j1_a or point_j1_b)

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
                         "retention_A": sa["retention"],
                         "retention_B": sb["retention"],
                         "survival_A": sa["survival"],
                         "survival_B": sb["survival"]}
    j2_pooled_ok = any(
        s["rate"] is not None and s["rate"] <= J2_RATE
        and s["cp_upper"] is not None and s["cp_upper"] <= J2_RATE
        and s["retention_A"] >= RET_TARGET and s["retention_B"] >= RET_TARGET
        and s["survival_A"] >= SURV_TARGET and s["survival_B"] >= SURV_TARGET
        for s in pooled2.values())
    j2_band_ok_a = any(s["rate"] <= J2_RATE and s["retention"] >= RET_TARGET
                       and s["survival"] >= SURV_TARGET
                       for s in stats_a.values())
    j2_band_ok_b = any(s["rate"] <= J2_RATE and s["retention"] >= RET_TARGET
                       and s["survival"] >= SURV_TARGET
                       for s in stats_b.values())
    j2_band_any = j2_band_ok_a or j2_band_ok_b

    cand_max_ncert = max([s["n_cert"] for s in stats_a.values()]
                         + [s["n_cert"] for s in stats_b.values()],
                         default=None)
    n_bases = (1 if base_a["n_cert"] else 0) + (1 if base_b["n_cert"] else 0)
    g0_ok = replay_ok and gate_ok
    verdict = w5s_tree(g0_ok, n_bases, cand_max_ncert, bool(strict_common),
                       strict_any, point_j1_any, j2_pooled_ok, j2_band_any)

    # ---- T4 zero drift ------------------------------------------------------
    grid_a2 = rescore(sc_a, base_a["n_cert"])
    grid_b2 = rescore(sc_b, base_b["n_cert"])
    drift_bad = [k for k in grid_a if grid_a[k] != grid_a2[k]]
    drift_bad += ["B:" + k for k in grid_b if grid_b[k] != grid_b2[k]]

    # ---- T6 no-fallback disclosure -----------------------------------------
    no_fallback = all(g["nominal_buys_per_life"] == 0
                      or g["bought_per_life"] == g["nominal_buys_per_life"]
                      for g in list(grid_a.values()) + list(grid_b.values()))

    # ---- T7 pooled across six bands ----------------------------------------
    old1558 = json.loads(SRC_1558.read_text(encoding="utf-8"))["per_band"]
    src1568 = json.loads(SRC_1568.read_text(encoding="utf-8"))
    g_2412 = src["per_band"]["2412000"]["grid"]
    g_2415 = src1568["band"]["grid"]
    g_2401 = old1558["2401000"]["grid"]
    g_2402 = old1558["2402000"]["grid"]
    pooled6 = {}
    for name in grid_a:
        acc_w = acc_n = 0
        for g in (grid_a.get(name), grid_b.get(name), g_2412.get(name),
                  g_2415.get(name), g_2401.get(name), g_2402.get(name)):
            if g and g.get("n_cert") is not None:
                acc_w += g["n_wrong"] or 0
                acc_n += g["n_cert"]
        pooled6[name] = [acc_w, acc_n]

    # ---- T8 CP self-check ---------------------------------------------------
    cp_check = []
    for n_probe, k_probe in ((41850, 0), (30000, 0), (2734, 1),
                             (44000, 5), (1000, 3)):
        u = cp_upper(k_probe, n_probe)
        closed = (1.0 - 0.05 ** (1.0 / n_probe)) if k_probe == 0 else None
        resid = binom_cdf(k_probe, n_probe, u)
        cp_check.append({"n": n_probe, "k": k_probe, "cp": u,
                         "closed_form": closed,
                         "match_closed": (abs(u - closed) < 1e-9)
                         if closed is not None else None,
                         "cdf_at_u": resid,
                         "self_consistent": abs(resid - 0.05) < 1e-6})
    cp_ok = all(c["self_consistent"]
                and (c["match_closed"] in (True, None)) for c in cp_check)
    strict_cp_equiv = all(
        s["cp_upper"] is not None and s["cp_upper"] <= J1_RATE
        for s in list(strict_a.values()) + list(strict_b.values()))

    best_a = min(stats_a.values(), key=lambda s: (s["rate"], -s["survival"])) \
        if stats_a else None
    best_b = min(stats_b.values(), key=lambda s: (s["rate"], -s["survival"])) \
        if stats_b else None
    best_a_name = min(stats_a, key=lambda n: (stats_a[n]["rate"],
                                              -stats_a[n]["survival"])) \
        if stats_a else None
    best_b_name = min(stats_b, key=lambda n: (stats_b[n]["rate"],
                                              -stats_b[n]["survival"])) \
        if stats_b else None

    mut = [
        {"id": "T1_replay_gate_1562_bitwise", "seeds": list(REPLAY_SEEDS),
         "mismatch": replay_bad, "pass": replay_ok},
        {"id": "T2_scale_gate_1522", "measured": gate_base,
         "expect": GATE_EXPECT, "pass": gate_ok},
        {"id": "T3_sigma_crosscheck", "n_rows": len(rows_a) + len(rows_b),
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
        {"id": "T7_pooled_six_bands", "cells": len(pooled6), "pass": True},
        {"id": "T8_cp_self_check", "cases": cp_check, "cp_ok": cp_ok,
         "strict_cp_equivalence": strict_cp_equiv,
         "pass": cp_ok and strict_cp_equiv},
        {"id": "T9_nbase_recorded",
         "n_base_A": base_a["n_cert"], "n_base_B": base_b["n_cert"],
         "strict_threshold": STRICT_N, "pass": True},
    ]
    mut_all = all(m["pass"] for m in mut)

    payload = {
        "prereg": "docs/1570", "date": DATE, "verdict": verdict,
        "design": "W5S large-sample STRICT certification at FIXED "
                  "sigma=0.05 (two independent bands x 2700 lives each, "
                  "passive=0.5): upgrades the docs/1569 sampling-zero J1 "
                  "reading to an exact Clopper-Pearson one-sided 95% "
                  "upper-bound certification (0 wrong on >=30k certs "
                  "=> CP ~7.2e-5 <= 1e-4); device functions imported "
                  "verbatim",
        "gate": {"expect": GATE_EXPECT, "measured": gate_base, "ok": gate_ok},
        "replay_1562": {"seeds": list(REPLAY_SEEDS), "mismatch": replay_bad,
                        "ok": replay_ok},
        "band_A": {"ranges": list(BAND_A_RANGES),
                   "n_lives": len(rows_a),
                   "n_cert_base": base_a["n_cert"],
                   "n_wrong_base": base_a["n_wrong"],
                   "alive_base": base_a["alive"],
                   "best_name": best_a_name, "best": best_a,
                   "n_strict_cells": len(strict_a),
                   "strict_cells": {n: strict_a[n] for n in
                                    sorted(strict_a)[:12]},
                   "grid": grid_a},
        "band_B": {"ranges": list(BAND_B_RANGES),
                   "n_lives": len(rows_b),
                   "n_cert_base": base_b["n_cert"],
                   "n_wrong_base": base_b["n_wrong"],
                   "alive_base": base_b["alive"],
                   "best_name": best_b_name, "best": best_b,
                   "n_strict_cells": len(strict_b),
                   "strict_cells": {n: strict_b[n] for n in
                                    sorted(strict_b)[:12]},
                   "grid": grid_b},
        "strict_common_cells": strict_common,
        "pooled_two_sigma005_bands": pooled2,
        "pooled_six_bands": pooled6,
        "verdict_inputs": {
            "g0_ok": g0_ok, "n_bases": n_bases,
            "cand_max_ncert": cand_max_ncert,
            "strict_common": bool(strict_common),
            "strict_any": strict_any,
            "n_strict_A": len(strict_a), "n_strict_B": len(strict_b),
            "point_j1_any": point_j1_any,
            "j2_pooled_ok": j2_pooled_ok, "j2_band_any": j2_band_any,
            "wall": wall_exists(grid_a) or wall_exists(grid_b)},
        "targets_frozen": {"J1_rate": J1_RATE, "J2_rate": J2_RATE,
                           "retention": RET_TARGET, "survival": SURV_TARGET,
                           "strict_n": STRICT_N},
        "sampling_zero_caveat": "superseded design goal: this round sized "
                                "certs/cell to >=30k so a 0-wrong cell is "
                                "CP-strict, not a sampling zero (docs/1523 "
                                "lesson applies to any residual small-n "
                                "cell)",
        "limits": "sigma=0.05 + passive=0.5 is a world hypothesis "
                  "(adoption/world semantics an owner decision; 1531 "
                  "next-mountain condition #2 axis); original-budget world "
                  "1527 G4 untouched; not T1; multi-observation axis reads "
                  "bought=0 in this world (1563/1569); strict = CP "
                  "one-sided 95% upper bound <= 1e-4, engineering "
                  "certification, not mathematical zero",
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
    print("gate base (passive=1.0, sigma=0.2):", gate_base,
          "expect", GATE_EXPECT)
    for tag, base, rows, stats in (("A", base_a, rows_a, stats_a),
                                   ("B", base_b, rows_b, stats_b)):
        print("band %s: lives=%d base cert=%d wrong=%d alive=%d | cand=%d "
              "strict=%d" % (tag, len(rows), base["n_cert"],
                             base["n_wrong"], base["alive"], len(stats),
                             len(strict_a if tag == "A" else strict_b)))
    if best_a:
        print("   best A %s rate=%s ret=%.4f surv=%.4f cp=%s"
              % (best_a_name, "%.2e" % best_a["rate"], best_a["retention"],
                 best_a["survival"], "%.2e" % best_a["cp_upper"]))
    if best_b:
        print("   best B %s rate=%s ret=%.4f surv=%.4f cp=%s"
              % (best_b_name, "%.2e" % best_b["rate"], best_b["retention"],
                 best_b["survival"], "%.2e" % best_b["cp_upper"]))
    print("   strict common cells:", strict_common[:6] or "none")
    p2 = pooled2.get("b0.30_n1_k1.50")
    if p2:
        print("   pooled2 ref b0.30_n1_k1.50:", p2)
    for m in mut:
        print("  MUT %-30s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
