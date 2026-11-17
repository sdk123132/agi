"""docs/1536: E3 formal confirmation (GLM overnight continuation).

Confirms the docs/1535 F1 finding (11 same-cell + 77 dominating cells) on
TWO NEW independent formal bands (2331000/2341000, 80 lives each), running
ALL 88 cells + the Q1 anchor + N baselines -- no cherry-picking.  Two-stage
methodology honestly declared: these 88 cells were SCREENED on the probe
bands; this round tests winner's curse / regression to the mean.

Zero-drift gate: re-running the Q1 anchor on the OLD bands (2301000/2302000,
40 lives each) must reproduce the docs/1535 v2 anchor bit-for-bit
(alive 68 / width 0.6821 / cert_wrong 16 / fired 594).

Gates: frozen relative conventions (0.9*N_alive, 0.5*N_width, 2*N_rate,
per band from that band's own N).  The endpoint is the 1492/1498 gate
family -- NOT the 1521 main endpoint (rate<=1e-4), which stays closed.

Verdict tree C-series frozen in docs/1536 s3; mutations Z1-Z10 frozen s4.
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
from d7_e3_budget_grid import (run_life, summarize, gates_of, judge as judge_f,
                               REF_Q1, LIVES_PER_BAND, STEPS, _load_ta)

V2 = ROOT / "results" / "d7_e3_budget_grid_1535_v2.json"
OUT = ROOT / "results" / "d7_e3_confirm_1536.json"
NEW_BANDS = (2331000, 2341000)
OLD_BANDS = (2301000, 2302000)
FORMAL_LIVES = 80


def parse_key(key):
    pm_s, k_s, cap_s, mode = key.split("|")
    return int(pm_s), float(k_s.split("k")[1]), int(cap_s.split("cap")[1]), mode


def judge(recon_ok, fired_any, same_cell, bandA_pass, bandB_pass, exists_dom):
    """Frozen tree, docs/1536 s3 (same structure as 1535 F-tree)."""
    return judge_f(recon_ok, fired_any, same_cell, bandA_pass, bandB_pass,
                   exists_dom)


def mutations():
    cases = [
        {"id": "Z2_C0_outranks",
         "got": judge(False, True, True, True, True, True),
         "expected": "F0_replay_fail",
         "pass": judge(False, True, True, True, True, True) == "F0_replay_fail"},
        {"id": "Z3_C5_reachable",
         "got": judge(True, False, False, False, False, False),
         "expected": "F5_no_denominator",
         "pass": judge(True, False, False, False, False, False)
                 == "F5_no_denominator"},
        {"id": "Z4_C1_reachable",
         "got": judge(True, True, True, True, True, True),
         "expected": "F1_confirmed",
         "pass": judge(True, True, True, True, True, True) == "F1_confirmed"},
        {"id": "Z5a_C2_reachable",
         "got": judge(True, True, False, True, False, False),
         "expected": "F2_band_disjoint",
         "pass": judge(True, True, False, True, False, False)
                 == "F2_band_disjoint"},
        {"id": "Z5b_C3_reachable",
         "got": judge(True, True, False, False, False, True),
         "expected": "F3_pareto_improve",
         "pass": judge(True, True, False, False, False, True)
                 == "F3_pareto_improve"},
        {"id": "Z5c_C4_reachable",
         "got": judge(True, True, False, False, False, False),
         "expected": "F4_closed",
         "pass": judge(True, True, False, False, False, False)
                 == "F4_closed"},
    ]
    return cases


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--out", type=str,
                    default=str(ROOT / "results" / "d7_e3_confirm_1536.json"))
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

    v2 = json.loads(V2.read_text(encoding="utf-8"))
    same_keys = list(v2["same_cell_passing"])
    dom_keys = [k for k in v2["cells_dominating_Q1"]
                if k not in v2["same_cell_passing"]]
    cell_keys = sorted(set(same_keys) | set(dom_keys))
    anchor_key = "8|k3.0|cap6|global"
    z10_expected = set(cell_keys) | {anchor_key}

    # ---- jobs ---------------------------------------------------------------
    jobs = []
    # formal cells on new bands (80 lives each)
    for key in cell_keys + [anchor_key]:
        pm, k, cap, mode = parse_key(key)
        for band in NEW_BANDS:
            for i in range(FORMAL_LIVES):
                jobs.append((key, band, band + 100 + i, STEPS, pm, k, cap,
                             mode))
    # N baselines on new bands (80 lives each)
    for band in NEW_BANDS:
        for i in range(FORMAL_LIVES):
            jobs.append(("N", band, band + 100 + i, STEPS, 2, float("inf"),
                         2, "none"))
    # zero-drift: Q1 anchor rerun on OLD bands (probe scale 40)
    pm, k, cap, mode = parse_key(anchor_key)
    for band in OLD_BANDS:
        for i in range(LIVES_PER_BAND):
            jobs.append(("Z1", band, band + 100 + i, STEPS, pm, k, cap, mode))
    jobs.sort(key=lambda z: (z[0], z[1], z[2]))

    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for r in ex.map(_run_job, jobs, chunksize=4):
            rows.append(r)

    def sub(key, band=None):
        rs = [r for r in rows if r["cell_key"] == key
              and (band is None or r["band"] == band)]
        return rs

    # ---- Z1 zero-drift gate (POOLED over both old bands -- REF values are
    # pooled readings from docs/1535; comparing per-band against pooled was
    # a checker bug in the first run, verdict F0 was false) -------------------
    z1 = {}
    for band in OLD_BANDS:
        s = summarize(sub("Z1", band))
        z1[band] = s
    z1_pooled = summarize(sub("Z1"))
    recon_ok = (z1_pooled["alive"] == REF_Q1["alive"]
                and abs(z1_pooled["width_median"]
                        - REF_Q1["width_median"]) < 1e-3
                and z1_pooled["cert_wrong"] == REF_Q1["cert_wrong"]
                and z1_pooled["fired"] == REF_Q1["fired"])

    # ---- thresholds from each new band's own N -------------------------------
    thr_band = {}
    n_per_band = {}
    for band in NEW_BANDS:
        sb = summarize(sub("N", band))
        n_per_band[band] = sb
        thr_band[band] = {"alive_thr": sb["alive"] * 0.90,
                          "width_thr": sb["width_median"] * 0.5,
                          "rate_thr": (sb["cert_rate"] or 0.0) * 2}

    # ---- per-cell per-band readings ------------------------------------------
    results_cells = {}
    z7_ok = True
    for key in cell_keys + [anchor_key]:
        per_band = {}
        for band in NEW_BANDS:
            rs = sub(key, band)
            z7_ok = z7_ok and all(r["budget_ok"] for r in rs)
            s = summarize(rs)
            per_band[band] = {**s, **gates_of(s, thr_band[band])}
        results_cells[key] = per_band

    same_new = [key for key in same_keys
                if results_cells[key][NEW_BANDS[0]]["all_four"]
                and results_cells[key][NEW_BANDS[1]]["all_four"]]
    passA = [key for key in same_keys
             if results_cells[key][NEW_BANDS[0]]["all_four"]]
    passB = [key for key in same_keys
             if results_cells[key][NEW_BANDS[1]]["all_four"]]
    # C3: pooled-per-band dominance of that band's own Q1
    dom_new = []
    for key in cell_keys:
        ok_dom = True
        for band in NEW_BANDS:
            q1 = results_cells[anchor_key][band]
            c = results_cells[key][band]
            if not (c["alive"] > q1["alive"]
                    and c["width_median"] < q1["width_median"]):
                ok_dom = False
        if ok_dom:
            dom_new.append(key)
    fired_any = any(results_cells[key][b]["fired"] > 0
                    for key in cell_keys for b in NEW_BANDS)
    verdict = judge(recon_ok, fired_any, bool(same_new), bool(passA),
                    bool(passB), bool(dom_new))

    mut = mutations()
    mut.append({"id": "Z1_zero_drift_oldband_anchor",
                "detail": {"pooled": {kk: z1_pooled[kk] for kk in
                                      ("alive", "width_median", "cert_wrong",
                                       "fired")},
                           "per_band": {str(b): {kk: z1[b][kk] for kk in
                                                 ("alive", "width_median",
                                                  "cert_wrong", "fired")}
                                        for b in OLD_BANDS},
                           "ref": REF_Q1},
                "pass": recon_ok})
    mut.append({"id": "Z6_relative_thresholds",
                "thr": {str(b): thr_band[b] for b in NEW_BANDS},
                "pass": all(abs(thr_band[b]["alive_thr"]
                                - n_per_band[b]["alive"] * 0.9) < 1e-9
                            for b in NEW_BANDS)})
    mut.append({"id": "Z7_budget_invariant", "pass": z7_ok})
    # Z8: no truth leak (mechanism functions reused from 1535, re-asserted)
    import inspect
    from d7_e3_budget_grid import pick_info_target, pick_hi_target, \
        pick_widest_target
    z8 = True
    for f in (pick_info_target, pick_hi_target, pick_widest_target):
        banned = [p for p in inspect.signature(f).parameters
                  if p in ("r_true", "rt", "r_map", "truth")]
        z8 = z8 and not banned
    mut.append({"id": "Z8_no_truth_leak", "pass": z8})
    # Z9: determinism -- rerun one formal job in-process
    ra = run_life((NEW_BANDS[0], NEW_BANDS[0] + 100, STEPS, 2, 3.0, 2,
                   "global"))
    rb = run_life((NEW_BANDS[0], NEW_BANDS[0] + 100, STEPS, 2, 3.0, 2,
                   "global"))
    z9 = json.dumps(ra, sort_keys=True) == json.dumps(rb, sort_keys=True)
    mut.append({"id": "Z9_determinism", "pass": z9})
    mut.append({"id": "Z10_cellset_complete",
                "n_run": len(results_cells),
                "pass": z10_expected.issubset(set(results_cells))})
    mut_all = all(c["pass"] for c in mut)

    payload = {
        "prereg": "docs/1536 (E3 formal confirmation, mandate "
                  "D-2026-11-16-03 + hard rule 3)",
        "date": "2026-11-17", "verdict": verdict,
        "design": "88 frozen cells (11 same + 77 dom, no overlap) + Q1 "
                  "anchor + N baselines on two NEW formal bands "
                  "(2331000/2341000, 80 lives each); zero-drift gate on old "
                  "bands; winner's-curse test declared",
        "bands": {"new": list(NEW_BANDS), "old_z1": list(OLD_BANDS)},
        "same_keys_1535": same_keys, "dom_keys_1535": dom_keys,
        "N_per_band": n_per_band,
        "thresholds": {str(b): thr_band[b] for b in NEW_BANDS},
        "Q1_anchor_new_bands": {b: results_cells[anchor_key][b]
                                for b in NEW_BANDS},
        "confirmed_same_cells": same_new,
        "bandA_passing_same": passA, "bandB_passing_same": passB,
        "dominating_cells_new": dom_new,
        "cells_all": {key: {str(b): results_cells[key][b]
                            for b in NEW_BANDS}
                      for key in results_cells},
        "verdict_inputs": {"same_cell": bool(same_new), "bandA": bool(passA),
                           "bandB": bool(passB), "dom": bool(dom_new),
                           "fired_any": fired_any, "recon_ok": recon_ok},
        "limits": "endpoint is the 1492/1498 gate family (rate<=2*N_rate), "
                  "NOT the 1521 main endpoint (<=1e-4) which stays closed; "
                  "adoption and the 90/80 threshold split remain owner "
                  "decisions; cap=2 cells are cheap-peek budget cells, "
                  "cap=6 remains lethal (1535 in-grid contrast)",
        "mutations": mut, "mutations_all_pass": mut_all,
        "rows": [{kk: v for kk, v in r.items() if kk != "events"}
                 for r in sorted(rows, key=lambda r: (r["cell_key"],
                                                      r["band"], r["seed"]))],
    }
    out = Path(args.out)
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| Z1", recon_ok, "| mut_all", mut_all)
    for b in NEW_BANDS:
        s = n_per_band[b]
        print("N band %d: alive=%d width=%.4f rate=%.5f thr=(%.1f, %.4f, %.5f)"
              % (b, s["alive"], s["width_median"], s["cert_rate"] or -1,
                 thr_band[b]["alive_thr"], thr_band[b]["width_thr"],
                 thr_band[b]["rate_thr"]))
    print("confirmed same cells: %d %s" % (len(same_new), same_new[:6]))
    print("bandA passing: %d | bandB passing: %d | dom new: %d"
          % (len(passA), len(passB), len(dom_new)))
    for key in same_new[:12]:
        c = results_cells[key]
        print("  SAME %s aliveC=%d aliveD=%d wC=%.4f wD=%.4f"
              % (key, c[NEW_BANDS[0]]["alive"], c[NEW_BANDS[1]]["alive"],
                 c[NEW_BANDS[0]]["width_median"],
                 c[NEW_BANDS[1]]["width_median"]))
    if not same_new and dom_new:
        for key in dom_new[:6]:
            print("  DOM  %s" % key)
    # winners' curse table: probe-band alive vs new-band alive for same cells
    print("winner's curse check (probe pooled -> new per-band):")
    for key in same_keys:
        c_new = results_cells[key]
        v2c = v2["grid_cells"][key]
        print("  %-22s probe(A%d/B%d) -> new(C%d/D%d) %s"
              % (key, v2c["band_A"]["alive"], v2c["band_B"]["alive"],
                 c_new[NEW_BANDS[0]]["alive"], c_new[NEW_BANDS[1]]["alive"],
                 "PASS" if key in same_new else "fail"))
    for c in mut:
        print("  MUT %-30s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


def _run_job(job):
    key, band, seed, steps, pm, k, cap, mode = job
    r = run_life((band, seed, steps, pm, k, cap, mode))
    r["cell_key"] = key
    return r


if __name__ == "__main__":
    raise SystemExit(main())
