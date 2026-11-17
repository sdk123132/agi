"""docs/1526: E1 cross-extension grid n x b x k (zero new band).

docs/1525 closed the k dimension (margin family) on band A: no cell satisfies
rate<=1e-4 AND retention>=0.80 (Pareto cliff at k=2.0, where "rate 0" becomes
abstention-trivial).  This script replays the same 240 existing lives from
docs/1522 and re-scores over the frozen cross grid
n in {2,4,5} x band in {0.25,0.30} x k in {1.0,1.5,2.0,3.0}
plus anchor cells (n3,b0.30,k0.75) and (n3,b0.30,k1.00) that must match
docs/1524 bit-for-bit.

Mechanics: n buys cost (n-1)*passive each; sigma_eff = sigma/sqrt(n) shrinks
with n, so larger n lowers the rate with a SMALLER margin k*sigma_eff/√3 ...
(margin = k*sigma/sqrt(n)) -- rate gate can be won via n instead of k, at the
price of energy (survival).  Purchase triggering depends on band only.
Verdict tree (frozen, G-series): G0 > G5 > G1_confirmed > G2_one_band >
G3_pareto_mapped > G4_closed.  Discrete-semantic assertions per docs/1525
W8 lesson (monotone on n_wrong counts, not on rates).
Truth only for scoring; no src change.
Authorization: owner overnight mandate D-2026-11-16-03.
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

import d7_paid_resample as paid  # NORMAL import, pickle-safe

run_life = paid.run_life
score_with_energy = paid.score_with_energy

# frozen grids, docs/1526 s1
N_EXT = (2, 4, 5)
B_EXT = (0.25, 0.30)
K_EXT = (1.0, 1.5, 2.0, 3.0)

GATE_BANDS = (2301000, 2302000)
GATE_LIVES = 40
GATE_EXPECT = {"n_cert": 1941, "n_wrong": 43, "alive": 78}

MAIN_BANDS = (2311000, 2321000)
MAIN_LIVES = 80

ANCHOR_1524 = Path(ROOT / "results" / "d7_e1_margin_1524.json")
RATE_TARGET = 1e-4
RET_TARGET = 0.80
SURV_TARGET = 0.90
# anchor cells (n=3, band=0.30) must match docs/1524 product bit-for-bit
ANCHOR_CELLS = {"b0.30_k0.75": (3, 0.30), "b0.30_k1.00": (3, 0.30)}


def load_anchor():
    d = json.loads(ANCHOR_1524.read_text(encoding="utf-8"))
    out = {}
    for b in MAIN_BANDS:
        for nm in ANCHOR_CELLS:
            g = d["bands"][str(b)]["grid"][nm]
            out[(str(b), nm)] = {"n_cert": g["n_cert"], "n_wrong": g["n_wrong"],
                                 "alive": g["alive"]}
    return out


def judge(anchor_ok, band_states):
    """Frozen tree, docs/1526 s3."""
    if not anchor_ok:
        return "G0_replay_fail"
    if any(s["n_base"] == 0 for s in band_states):
        return "G5_no_denominator"
    j1s = [s["j1"] for s in band_states]
    if all(j1s):
        return "G1_confirmed"
    if any(j1s):
        return "G2_one_band"
    rates = [s["best_rate_constrained"] for s in band_states
             if s["best_rate_constrained"] is not None]
    if rates and min(rates) <= RATE_TARGET:
        return "G3_pareto_mapped"
    return "G4_closed"


def mutations():
    cases = []

    def mk(j1a, j1b, ra, rb, nba=100, nbb=100):
        return [{"j1": j1a, "best_rate_constrained": ra, "n_base": nba},
                {"j1": j1b, "best_rate_constrained": rb, "n_base": nbb}]

    def c(vid, got, exp):
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    c("X1_gate_fail", judge(False, mk(True, True, 1e-5, 1e-5)),
      "G0_replay_fail")
    c("X2_anchor_fail", judge(False, mk(True, True, 1e-5, 1e-5)),
      "G0_replay_fail")
    c("X3_both_j1", judge(True, mk(True, True, 5e-5, 8e-5)), "G1_confirmed")
    c("X4_one_band", judge(True, mk(True, False, 5e-5, 2e-3)),
      "G2_one_band")
    c("X5_pareto", judge(True, mk(False, False, 5e-5, 2e-3)),
      "G3_pareto_mapped")
    c("X6_closed", judge(True, mk(False, False, 5e-3, 2e-3)), "G4_closed")
    c("X7_no_denominator",
      judge(True, mk(False, False, None, 1e-3, 100, 0)), "G5_no_denominator")
    cases.append({"id": "X8_n_wrong_monotone_discrete", "pass": None})
    cases.append({"id": "X9_n_survival_monotone", "pass": None})
    cases.append({"id": "X10_pickle_safe_module",
                  "module": run_life.__module__,
                  "pass": run_life.__module__ == "d7_paid_resample"})
    return cases


def run_jobs(jobs, workers):
    rows = []
    if workers <= 1:
        for j in jobs:
            rows.append(run_life(j))
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            for r in ex.map(run_life, jobs, chunksize=1):
                rows.append(r)
    rows.sort(key=lambda r: (r["band"], r["seed"]))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--steps", type=int, default=300)
    ap.add_argument("--out", type=str,
                    default=str(ROOT / "results" / "d7_e1_cross_1526.json"))
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    out = Path(args.out)
    if out.exists():
        print("refuse to overwrite:", out)
        return 1

    all_bands = list(GATE_BANDS) + list(MAIN_BANDS)
    lives_per = {GATE_BANDS[0]: GATE_LIVES, GATE_BANDS[1]: GATE_LIVES,
                 MAIN_BANDS[0]: MAIN_LIVES, MAIN_BANDS[1]: MAIN_LIVES}
    jobs = [(b, b + 100 + i, args.steps) for b in all_bands
            for i in range(lives_per[b])]
    jobs.sort(key=lambda z: (z[0], z[1]))
    rows = run_jobs(jobs, args.workers)
    by_band = {}
    for r in rows:
        by_band.setdefault(r["band"], []).append(r)

    g_claim = g_wrong = g_alive = 0
    for b in GATE_BANDS:
        for r in by_band[b]:
            s = score_with_energy(r, 0.0, 1, 0.0)
            g_claim += s["n_cert"]
            g_wrong += s["n_wrong"]
            g_alive += s["alive"]
    gate_ok = (g_claim == GATE_EXPECT["n_cert"]
               and g_wrong == GATE_EXPECT["n_wrong"]
               and g_alive == GATE_EXPECT["alive"])
    print("GATE replay:", "PASS" if gate_ok else "FAIL",
          "| n_cert", g_claim, "n_wrong", g_wrong, "alive", g_alive)

    band_blocks = {}
    for b in MAIN_BANDS:
        brows = by_band[b]
        base_claim = 0
        base_alive = 0
        for r in brows:
            s = score_with_energy(r, 0.0, 1, 0.0)
            base_claim += s["n_cert"]
            base_alive += s["alive"]
        cells = {}
        for n in N_EXT:
            for band in B_EXT:
                for kc in K_EXT:
                    tc = tw = ta_ = bought = 0
                    for r in brows:
                        s = score_with_energy(r, band, n, kc)
                        tc += s["n_cert"]
                        tw += s["n_wrong"]
                        ta_ += s["alive"]
                        bought += s["bought"]
                    nl = len(brows)
                    cells[f"n{n}_b{band:.2f}_k{kc:.2f}"] = {
                        "n_buy": n, "band": band, "k_cons": kc,
                        "n_cert": tc, "n_wrong": tw,
                        "retention": tc / base_claim if base_claim else 0.0,
                        "rate": tw / tc if tc else None,
                        "alive": ta_,
                        "survival": ta_ / nl if nl else 0.0,
                        "bought_per_life": bought / nl if nl else 0.0}
        j1_cells = [nm for nm, g in cells.items()
                    if g["rate"] is not None and g["rate"] <= RATE_TARGET
                    and g["retention"] >= RET_TARGET
                    and g["survival"] >= SURV_TARGET]
        cand = [g for g in cells.values()
                if g["rate"] is not None and g["retention"] >= RET_TARGET
                and g["survival"] >= SURV_TARGET]
        best = min(cand, key=lambda g: g["rate"]) if cand else None
        best_name = None
        if best is not None:
            best_name = next(nm for nm, g in cells.items() if g is best)
        band_blocks[str(b)] = {
            "n_lives": len(brows), "n_base": base_claim,
            "baseline_survival": base_alive / len(brows),
            "grid": cells, "J1_cells": j1_cells,
            "best_constrained_cell": (
                {"cell": best_name, **best} if best is not None else None),
            "j1": bool(j1_cells),
            "best_rate_constrained": best["rate"] if best else None}
        print(f"BAND {b}: J1 cells {j1_cells or 'NONE'} | best constrained "
              f"rate {band_blocks[str(b)]['best_rate_constrained']}")

    # anchors vs 1524 product (n=3 cells, scored separately since n=3 is not
    # in the cross grid)
    anchor = load_anchor()
    anchor_ok = gate_ok
    anchor_report = {}
    for b in MAIN_BANDS:
        brows = by_band[b]
        for nm, (n, band) in ANCHOR_CELLS.items():
            kc = float(nm.split("_k")[1])
            tc = tw = ta_ = 0
            for r in brows:
                s = score_with_energy(r, band, n, kc)
                tc += s["n_cert"]
                tw += s["n_wrong"]
                ta_ += s["alive"]
            exp = anchor[(str(b), nm)]
            ok = (tc == exp["n_cert"] and tw == exp["n_wrong"]
                  and ta_ == exp["alive"])
            anchor_report[f"{b}:{nm}"] = {"ok": ok, "mine": {
                "n_cert": tc, "n_wrong": tw, "alive": ta_},
                "expected_1524": exp}
            anchor_ok = anchor_ok and ok
    print("ANCHOR (n3,b0.30,k0.75/k1.00) vs 1524:",
          "PASS (4/4)" if anchor_ok else "FAIL")

    # property checks X8/X9 (discrete semantics per 1525 lesson)
    mut = mutations()
    x8 = x9 = True
    for b in MAIN_BANDS:
        cells = band_blocks[str(b)]["grid"]
        for band in B_EXT:
            for kc in K_EXT:
                prev = None
                for n in sorted(N_EXT):
                    g = cells[f"n{n}_b{band:.2f}_k{kc:.2f}"]
                    if prev is not None:
                        if g["n_wrong"] > prev["n_wrong"] + 1e-9:
                            x8 = False
                        if g["survival"] > prev["survival"] + 1e-12:
                            x9 = False
                    prev = g
    for cse in mut:
        if cse["id"] == "X8_n_wrong_monotone_discrete":
            cse["pass"] = x8
        elif cse["id"] == "X9_n_survival_monotone":
            cse["pass"] = x9

    band_states = [{"j1": band_blocks[str(b)]["j1"],
                    "best_rate_constrained":
                        band_blocks[str(b)]["best_rate_constrained"],
                    "n_base": band_blocks[str(b)]["n_base"]}
                   for b in MAIN_BANDS]
    verdict = judge(anchor_ok, band_states)
    payload = {
        "prereg": "docs/1526 (E1 cross-extension n x b x k, zero new band)",
        "date": "2026-11-16",
        "authorization": "owner overnight mandate D-2026-11-16-03",
        "gate": {"n_cert": g_claim, "n_wrong": g_wrong, "alive": g_alive,
                 "expected": GATE_EXPECT, "ok": gate_ok},
        "anchor_vs_1524": {"ok": anchor_ok, "cells": anchor_report},
        "bands": band_blocks,
        "verdict": verdict,
        "frozen_grids": {"n_ext": list(N_EXT), "band_ext": list(B_EXT),
                         "k_ext": list(K_EXT)},
        "targets_frozen": {"rate": RATE_TARGET, "retention": RET_TARGET,
                           "survival": SURV_TARGET},
        "design": "replay 240 existing lives (same seeds as docs/1522), "
                  "offline re-score over n in {2,4,5} x band in {0.25,0.30} "
                  "x k in {1.0,1.5,2.0,3.0}; anchors (n3,b0.30,k0.75/k1.00) "
                  "must match docs/1524 bit-for-bit; per-band J1 evaluation; "
                  "discrete-semantic monotone assertions (docs/1525 W8 "
                  "lesson); no src change; truth only for scoring",
        "limits": "rate 0 cells are 0/n finite-sample; G4 closure scoped to "
                  "this cross grid (n/b/k), not whole-space; single-band "
                  "pass is NOT confirmation (hard rule 3)",
        "mutations": mut,
        "mutations_all_pass": all(c["pass"] for c in mut),
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    for cse in mut:
        print("  MUT %-32s %s" % (cse["id"],
                                  "PASS" if cse["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
