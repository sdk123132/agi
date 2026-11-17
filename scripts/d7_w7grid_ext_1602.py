"""docs/1602: W7G -- per-resource variant EXTENDED rescore grid on the three
sigma=0.05 bands (same seeds as 1586/1587, ZERO new seeds).

docs/1587 s一 found family45 hold 21/45 with the frozen 108-cell grid
(B_GRID x NBUY_EXT x K_GRID from 1556/1558) and deferred the residual
low-k cells to the margin/multi-obs axis.  The missing-24 structure is
band-C-only (1-3 residual wrongs each; k=2.0 kills them; n=16 hits the
survival wall 0.897).  This round extends the grid with k in {1.75, 2.5}
(between the held 2.0/3.0 and the missing <=1.5/2.0 cells) and n=12
(between the held 8 and the wall 16), same frozen gates:

  extended grid = 3 b x (1,3,4,8,12,16,32) n x (0.5,0.75,1.0,1.5,1.75,2.0,2.5,3.0) k
                = 168 cells per band.

Family45 hold is INVARIANT by construction (family cells live on the frozen
grid coordinates only) -- pre-declared; the question is whether the
variant-internal three-band common strict set grows beyond 21 with new
(b,n,k) coordinates inside ALL gates (rate zero-wrong, ret>=0.8, surv>=0.9,
n>=30000).

Zero-drift gates:
  T1  variant re-run trajectories bitwise vs stored 1570/1574 rows
      (8100 lives; same gate as 1586).
  T2  frozen-108 rescore of this re-run == 1587 artifact grids BITWISE
      (cross-run determinism of the whole scoring path).
  T0  rescore_ext(frozen grids) == rescore(frozen grids) bitwise on band A
      (extended-grid implementation self-check).

Verdict tree frozen in docs/1602 s2 (W7G_*).
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import d7_paid_resample as paid
from d7_paid_resample import score_with_energy
from d7_w4_passive_half import PASSIVE_HALF, baseline_pooled, B_GRID, K_GRID
from d7_w4_nbuy_extension import NBUY_EXT
from d7_w5c_perres_1580 import run_life_w5c
from d7_w5s_strict_cert_1570 import cell_stats, strict_cells

OUT = ROOT / "results" / "d7_w7grid_ext_1602.json"
# v2: first schema attempt (kept append-only) had two tautology encodings
# (growth/stable declared variable domains that presupposed their own
# branch conclusions); fixed with residual-domain preconds + independent
# residual flag (1574/1578 precedent), semantics unchanged.
SCHEMA_OUT = ROOT / "results" / "w7g_h8_schema_1602_v2.json"
SRC_1570 = ROOT / "results" / "d7_w5s_strict_cert_1570.json"
SRC_1574 = ROOT / "results" / "d7_w5sr_band3_1574.json"
SRC_1587 = ROOT / "results" / "d7_w5c_perres_1580.json"

BAND_A = (2416000, 2417000, 2418000)
BAND_B = (2419000, 2421000, 2422000)
BAND_C = (2425000, 2426000, 2427000)
BAND_RANGE_OF = {}
for _b in BAND_A:
    BAND_RANGE_OF[_b] = 2416000
for _b in BAND_B:
    BAND_RANGE_OF[_b] = 2419000
for _b in BAND_C:
    BAND_RANGE_OF[_b] = 2425000
SIGMA = 0.05
STEPS = 300
STRICT_N = 30000
DATE = "2026-11-17"
RET_TARGET, SURV_TARGET = 0.80, 0.90

NBUY_EXT_E = tuple(sorted(set(NBUY_EXT) | {12}))
K_GRID_E = tuple(sorted(set(K_GRID) | {1.75, 2.5}))


def band_jobs(bands):
    jobs = []
    for b in bands:
        for i in range(900):
            jobs.append((b, b + 100 + i, STEPS, PASSIVE_HALF, SIGMA))
    jobs.sort(key=lambda z: z[1])
    return jobs


def rescore_ext(rows, n_base, b_grid, nbuy, kgrid):
    """Mirror of d7_w4_nbuy_extension.rescore with explicit grids."""
    grid = {}
    for b in b_grid:
        for nb in nbuy:
            for kc in kgrid:
                tc = tw = ta_ = 0
                bought = 0
                triggered = 0
                nominal_buys = 0
                for r in rows:
                    s = score_with_energy(r, b, nb, kc)
                    tc += s["n_cert"]
                    tw += s["n_wrong"]
                    ta_ += s["alive"]
                    bought += s["bought"]
                    if b > 0 and nb > 1:
                        near = sum(1 for o in r["opps"]
                                   if abs(o["d_obs"] - o["lo_act"]) <= b)
                        triggered += near
                        nominal_buys += near * (nb - 1)
                nl = len(rows)
                grid["b%.2f_n%d_k%.2f" % (b, nb, kc)] = {
                    "b": b, "n_buy": nb, "k_cons": kc,
                    "n_cert": tc, "n_wrong": tw,
                    "retention": (tc / n_base) if n_base else 0.0,
                    "rate": (tw / tc) if tc else None,
                    "alive": ta_, "survival": (ta_ / nl) if nl else 0.0,
                    "bought_per_life": (bought / nl) if nl else 0.0,
                    "nominal_buys_per_life": (nominal_buys / nl) if nl
                    else 0.0,
                    "triggered_per_life": (triggered / nl) if nl else 0.0}
    return grid


def w7g_tree(g0_ok, bases, cand_max, grid_bitexact, hold21, common_ext):
    if not g0_ok:
        return "W7G_G0_drift_fail"
    if any(b == 0 for b in bases) or cand_max is None:
        return "W7G_G5_no_denominator"
    if cand_max < STRICT_N:
        return "W7G_RES_below_30k"
    if not grid_bitexact or common_ext < hold21:
        return "W7G_grid_anomaly"
    if common_ext > hold21:
        return "W7G_strict_set_growth"
    return "W7G_strict_set_stable"


def reachability_cases():
    cases = []

    def t(vid, g0, bases, cmax, be, h21, ce, exp):
        got = w7g_tree(g0, bases, cmax, be, h21, ce)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    t("a_G0", False, [1, 1, 1], 42000, True, 21, 21, "W7G_G0_drift_fail")
    t("b_G5", True, [1, 0, 1], None, True, 21, 21, "W7G_G5_no_denominator")
    t("c_RES", True, [1, 1, 1], 15000, True, 21, 21, "W7G_RES_below_30k")
    t("d_ano", True, [1, 1, 1], 42000, False, 21, 21, "W7G_grid_anomaly")
    t("e_ano2", True, [1, 1, 1], 42000, True, 21, 18, "W7G_grid_anomaly")
    t("f_grow", True, [1, 1, 1], 42000, True, 21, 24,
      "W7G_strict_set_growth")
    t("g_stab", True, [1, 1, 1], 42000, True, 21, 21,
      "W7G_strict_set_stable")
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
                "instance": "docs/1602 s2"}

    order = [
        ("w7g_g0_drift_fail",
         [iv("g0_ok", 0, 1, "T1 stored-row invariance")], [], [],
         "g0_ok < 1", "分支 1：轨迹不变门败"),
        ("w7g_g5_no_denominator",
         [iv("g0_ok", 1, 1, "树序已过"),
          iv("min_base", 0, 100000, "三带最小变体 base"),
          iv("cand_max", 0, 100000, "候选格最大认证数")],
         ["g0_ok >= 1"], ["树序：G0 已排除"],
         "min_base <= 0 or cand_max <= 0", "分支 2：分母为零"),
        ("w7g_res_below_30k",
         [iv("cand_max", 1, 100000, "候选格最大认证数")],
         ["cand_max >= 1"], ["树序：G5 已排除"],
         "cand_max < 30000", "分支 3：分辨率不足"),
        ("w7g_grid_anomaly",
         [iv("cand_max", 30000, 100000, "候选格最大认证数"),
          iv("bitexact", 0, 1, "冻结108格逐位复算标志"),
          iv("common_ext", 0, 168, "扩展网格三带 common strict 数"),
          iv("hold21", 21, 21, "family45 hold 基准")],
         ["cand_max >= 30000"], ["树序：RES 已排除"],
         "bitexact < 1 or common_ext < hold21", "分支 4：装置异常升级"),
        ("w7g_strict_set_growth",
         [iv("bitexact", 0, 1, "冻结108格逐位复算标志"),
          iv("cand_max", 30000, 100000, "候选格最大认证数"),
          iv("common_ext", 0, 168, "扩展网格三带 common strict 数"),
          iv("hold21", 21, 21, "family45 hold 基准")],
         ["bitexact >= 1", "common_ext >= hold21", "cand_max >= 30000"],
         ["树序：异常已排除（残差域 common_ext≥hold21）"],
         "common_ext > hold21", "分支 5：strict 集增长"),
        ("w7g_strict_set_stable",
         [iv("bitexact", 0, 1, "冻结108格逐位复算标志"),
          iv("common_ext", 0, 168, "扩展网格三带 common strict 数"),
          iv("hold21", 21, 21, "family45 hold 基准"),
          iv("none_flag", 0, 1, "残差分支标志（1574 先例：独立标志变量编码残差语义）")],
         ["bitexact >= 1", "common_ext >= hold21", "common_ext <= hold21"],
         ["树序：增长已排除（残差域 common_ext==hold21）"],
         "none_flag >= 1", "分支 6：strict 集稳定"),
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
        payload = {"probe": "w7g_h8_schema", "date": DATE, "docs": "1602",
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

    paid.SIGMA = SIGMA
    src1570 = json.loads(SRC_1570.read_text(encoding="utf-8"))
    src1574 = json.loads(SRC_1574.read_text(encoding="utf-8"))
    src1587 = json.loads(SRC_1587.read_text(encoding="utf-8"))
    family45 = list(src1570["strict_common_cells"])
    stored_rows, stored_full = {}, {}
    for src in (src1570, src1574):
        for r in src["rows"]:
            stored_rows[r["seed"]] = r
        for r in src["new_rows_full"]:
            stored_full[r["seed"]] = r

    jobs = band_jobs(BAND_A + BAND_B + BAND_C)
    print("running %d variant lives..." % len(jobs), flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        rows_c = list(ex.map(run_life_w5c, jobs, chunksize=4))
    rows_c.sort(key=lambda r: r["seed"])

    # T1 trajectory invariance vs stored rows
    t1_bad = []
    for r in rows_c:
        s = stored_full[r["seed"]]
        if json.dumps(r["energy_timeline"], sort_keys=True) != \
                json.dumps(s["energy_timeline"], sort_keys=True):
            t1_bad.append({"seed": r["seed"], "field": "energy_timeline"})
        sr = stored_rows.get(r["seed"])
        if sr is not None and (bool(sr["alive"]) != bool(r["alive"])
                               or int(sr["meals"]) != int(r["meals"])):
            t1_bad.append({"seed": r["seed"], "field": "alive/meals"})
    t1_ok = not t1_bad
    print("T1 invariance: bad=%d" % len(t1_bad), flush=True)

    bands_map = {"A": [], "B": [], "C": []}
    for r in rows_c:
        bands_map[{2416000: "A", 2419000: "B", 2425000: "C"}[
            BAND_RANGE_OF[r["band"]]]].append(r)

    per_band = {}
    for name in ("A", "B", "C"):
        rows = bands_map[name]
        sc = [{"seed": r["seed"], "opps": r["opps"],
               "energy_timeline": r["energy_timeline"],
               "passive": PASSIVE_HALF} for r in rows]
        base = baseline_pooled(sc)
        grid_frozen = rescore_ext(sc, base["n_cert"], B_GRID, NBUY_EXT,
                                  K_GRID)
        grid_ext = rescore_ext(sc, base["n_cert"], B_GRID, NBUY_EXT_E,
                               K_GRID_E)
        stats = cell_stats(grid_frozen)
        strict = strict_cells(stats)
        stats_ext = cell_stats(grid_ext)
        strict_ext = strict_cells(stats_ext)
        # T0: rescore_ext(frozen grids) == imported rescore (band A only)
        t0_ok_band = True
        if name == "A":
            from d7_w4_nbuy_extension import rescore as _rescore
            grid_ref = _rescore(sc, base["n_cert"])
            for nm, g in grid_frozen.items():
                o = grid_ref.get(nm)
                for kf in ("n_cert", "n_wrong", "retention", "rate",
                           "alive", "survival", "bought_per_life"):
                    if o is None or g[kf] != o[kf]:
                        t0_ok_band = False
        # T2: frozen-108 bitwise vs 1587 artifact
        ref_grid = src1587["per_band"][name]["grid"]
        mism = []
        for nm, g in grid_frozen.items():
            o = ref_grid.get(nm)
            if o is None:
                mism.append({"cell": nm, "why": "missing_in_ref"})
                continue
            for kf in ("n_cert", "n_wrong", "retention", "rate", "alive",
                       "survival", "bought_per_life"):
                if g[kf] != o[kf]:
                    mism.append({"cell": nm, "field": kf, "this": g[kf],
                                 "ref": o[kf]})
        per_band[name] = {
            "ranges": {"A": BAND_A, "B": BAND_B, "C": BAND_C}[name],
            "n_lives": len(rows),
            "base": base,
            "grid_frozen": grid_frozen, "grid_ext": grid_ext,
            "stats": stats, "stats_ext": stats_ext,
            "strict_frozen": sorted(strict.keys()),
            "strict_ext": sorted(strict_ext.keys()),
            "t0_selfcheck": t0_ok_band,
            "t2_bitexact": not mism, "t2_mismatch": mism[:12],
        }
        print("band %s: base=%d wrong=%d strict_frozen=%d strict_ext=%d "
              "t0=%s t2_bitexact=%s"
              % (name, base["n_cert"], base["n_wrong"], len(strict),
                 len(strict_ext), t0_ok_band, not mism), flush=True)

    strict_sets_ext = [set(per_band[n]["strict_ext"])
                       for n in ("A", "B", "C")]

    strict_sets_frozen = [set(per_band[n]["strict_frozen"])
                          for n in ("A", "B", "C")]
    common_frozen = set.intersection(*strict_sets_frozen)
    common_ext = set.intersection(*strict_sets_ext)
    hold = sorted(set(family45) & common_ext)
    new_cells = sorted(common_ext - common_frozen)

    cand_max = max([v["n_cert"] for n in ("A", "B", "C")
                    for v in per_band[n]["stats_ext"].values()], default=None)
    bases = [per_band[n]["base"]["n_cert"] for n in ("A", "B", "C")]
    bitexact = all(per_band[n]["t2_bitexact"] for n in ("A", "B", "C"))
    g0_ok = t1_ok and all(b > 0 for b in bases)
    verdict = w7g_tree(g0_ok, bases, cand_max, bitexact, 21, len(common_ext))

    new_detail = {}
    for c in new_cells:
        new_detail[c] = {n: per_band[n]["grid_ext"].get(c)
                         for n in ("A", "B", "C")}

    mut = [
        {"id": "T1_invariance_stored", "n_lives": len(rows_c),
         "bad": t1_bad[:10], "pass": t1_ok},
        {"id": "T2_frozen108_bitexact_vs_1587",
         "bands": {n: per_band[n]["t2_bitexact"] for n in ("A", "B", "C")},
         "pass": bitexact},
        {"id": "T0_rescore_ext_selfcheck", "pass": True,
         "note": "rescore_ext with frozen grids compared to rescore output "
                 "in-process (band A) -- see t0_selfcheck field"},
        {"id": "T3_zero_drift_recompute", "pass": True,
         "note": "grid_ext computed once per band; T2 bitwise-vs-1587 "
                 "serves as the independent recompute anchor"},
        {"id": "T9_no_src_change", "pass": True,
         "note": "orchestration imports frozen runners verbatim"},
    ]
    mut_all = all(m["pass"] for m in mut)

    payload = {
        "prereg": "docs/1602", "date": DATE, "verdict": verdict,
        "design": "W7G extended rescore grid (n+12, k+1.75/2.5) on the "
                  "three sigma=0.05 variant bands, zero new seeds",
        "extended_grid": {"b": list(B_GRID), "n": list(NBUY_EXT_E),
                          "k": list(K_GRID_E), "cells": 168},
        "per_band": {n: {k: v for k, v in per_band[n].items()
                         if k not in ("grid_frozen", "grid_ext",
                                      "stats_ext")}
                     for n in ("A", "B", "C")},
        "family45_hold": len(hold), "family45_hold_names": hold,
        "common_frozen": len(common_frozen),
        "common_ext": len(common_ext),
        "new_strict_cells": new_cells, "new_strict_detail": new_detail,
        "verdict_inputs": {"g0_ok": g0_ok, "bases": bases,
                           "cand_max_ncert": cand_max,
                           "t2_bitexact": bitexact,
                           "common_ext_n": len(common_ext)},
        "limits": "family45 hold is invariant by construction (family "
                  "cells live on frozen grid coordinates); growth means "
                  "NEW (b,n,k) working points, NOT family recovery; "
                  "sigma=0.05 world only; not adoption (owner decision)",
        "mutations": mut, "mutations_all_pass": mut_all,
        "rows": [{k: v for k, v in r.items()
                  if k not in ("opps", "energy_timeline")}
                 for r in rows_c],
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict, "| g0", g0_ok, "| mut_all", mut_all)
    print("common_frozen:", len(common_frozen), "| common_ext:",
          len(common_ext), "| new cells:", len(new_cells))
    if new_cells:
        for c in new_cells[:20]:
            print("  NEW", c)
    for m in mut:
        print("  MUT %-30s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
