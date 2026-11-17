"""docs/1524: E1 margin-family k-extension grid (zero new band).

docs/1523 closed the L1 confirmation attempt with C4_energy_wall: the
b0.40_k0.50 point does not reproduce on two new independent bands, and the
"rate 0" of docs/1520 is a finite-sample sampling zero (pooled 4/4493 ~
8.9e-4).  The k dimension, however, was only ever swept up to 0.75
(docs/1519 frozen grid).  This script replays the 240 existing lives from
docs/1522 (gate 80 + band A 80 + band B 80; zero-drift already proven by
the replay gate) and re-scores them offline over the frozen margin grid
k in {1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0} x band in {0.30, 0.35, 0.40},
n_buy=3, plus k=0.75 anchor cells that must match docs/1522 bit-for-bit.

Key structural fact (pre-registered, docs/1524 s2): purchase triggering
depends on |d_obs - lo_act| <= band, NOT on k => survival reads are
invariant across k; the k dimension trades rate against retention only.
The two-band J1 existence question is therefore decidable on this grid.

Verdict tree (frozen): E0 (replay/anchor fail) > E5 (no denominator) >
E1_confirmed (both bands have a J1 cell) > E2_one_band > E3_pareto_mapped
(some band's best rate<=1e-4 under retention/survival constraints) >
E4_closed (best rate >1e-4 everywhere => online 1e-4 unreachable under
n3 + margin family + current energy budget).
Truth only for scoring; no src change; energy accounting honest.
Authorization: owner overnight mandate D-2026-11-16-03 (E1 margin-family
grid explicitly listed).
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

# frozen grids, docs/1524 s1-s2
K_EXT = (0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0)
B_EXT = (0.30, 0.35, 0.40)
NBUY = 3

GATE_BANDS = (2301000, 2302000)
GATE_LIVES = 40
GATE_EXPECT = {"n_cert": 1941, "n_wrong": 43, "alive": 78}

MAIN_BANDS = (2311000, 2321000)
MAIN_LIVES = 80

ANCHOR_1522 = Path(ROOT / "results" / "d7_n3_confirm_1522.json")
RATE_TARGET = 1e-4
RET_TARGET = 0.80
SURV_TARGET = 0.90


def load_anchor():
    d = json.loads(ANCHOR_1522.read_text(encoding="utf-8"))
    out = {}
    for b in MAIN_BANDS:
        for band in B_EXT:
            nm = f"b{band:.2f}_k0.75"
            g = d["bands"][str(b)]["grid"][nm]
            out[(str(b), nm)] = {"n_cert": g["n_cert"], "n_wrong": g["n_wrong"],
                                 "alive": g["alive"]}
    return out


def judge(anchor_ok, band_states):
    """Frozen tree, docs/1524 s3.  band_states: list of dicts with
    'j1' (bool) and 'best_rate_constrained' (float or None)."""
    if not anchor_ok:
        return "E0_replay_fail"
    if any(s["n_base"] == 0 for s in band_states):
        return "E5_no_denominator"
    j1s = [s["j1"] for s in band_states]
    if all(j1s):
        return "E1_confirmed"
    if any(j1s):
        return "E2_one_band"
    rates = [s["best_rate_constrained"] for s in band_states
             if s["best_rate_constrained"] is not None]
    if rates and min(rates) <= RATE_TARGET:
        return "E3_pareto_mapped"
    return "E4_closed"


def mutations():
    cases = []

    def mk(j1a, j1b, ra, rb, nba=100, nbb=100):
        return [{"j1": j1a, "best_rate_constrained": ra, "n_base": nba},
                {"j1": j1b, "best_rate_constrained": rb, "n_base": nbb}]

    def c(vid, got, exp):
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    c("W1_replay_fail", judge(False, mk(True, True, 1e-5, 1e-5)),
      "E0_replay_fail")
    c("W2_anchor_fail", judge(False, mk(True, True, 1e-5, 1e-5)),
      "E0_replay_fail")  # anchor fail routes through anchor_ok=False too
    c("W3_both_j1", judge(True, mk(True, True, 5e-5, 8e-5)), "E1_confirmed")
    c("W4_one_band", judge(True, mk(True, False, 5e-5, 2e-3)),
      "E2_one_band")
    c("W5_pareto", judge(True, mk(False, False, 5e-5, 2e-3)),
      "E3_pareto_mapped")
    c("W6_closed", judge(True, mk(False, False, 5e-3, 2e-3)), "E4_closed")
    c("W7_no_denominator", judge(True, mk(False, False, None, 1e-3, 100, 0)),
      "E5_no_denominator")
    # W8/W9/W10 are property checks on real grid reads, validated in main
    cases.append({"id": "W8_k_rate_monotone", "pass": None})
    cases.append({"id": "W9_k_retention_monotone", "pass": None})
    cases.append({"id": "W10_survival_k_invariant", "pass": None})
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


def score_grid(rows, n_base):
    """Offline re-score over the frozen extension grid; returns cells dict
    plus property-check inputs.  Sorted deterministic reduction."""
    cells = {}
    for band in B_EXT:
        for kc in K_EXT:
            tc = tw = ta_ = bought = 0
            for r in rows:
                s = score_with_energy(r, band, NBUY, kc)
                tc += s["n_cert"]
                tw += s["n_wrong"]
                ta_ += s["alive"]
                bought += s["bought"]
            nl = len(rows)
            cells[f"b{band:.2f}_k{kc:.2f}"] = {
                "band": band, "k_cons": kc, "n_buy": NBUY,
                "n_cert": tc, "n_wrong": tw,
                "retention": tc / n_base if n_base else 0.0,
                "rate": tw / tc if tc else None,
                "alive": ta_, "survival": ta_ / nl if nl else 0.0,
                "bought_per_life": bought / nl if nl else 0.0}
    return cells


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--steps", type=int, default=300)
    ap.add_argument("--out", type=str,
                    default=str(ROOT / "results" / "d7_e1_margin_1524.json"))
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    out = Path(args.out)
    if out.exists():
        print("refuse to overwrite:", out)
        return 1

    # 1. replay all 240 lives (gate 80 + A 80 + B 80)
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

    # 2. device zero-drift gate (bit-for-bit vs 1501 S3)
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

    # 3. per-band extension grid
    band_blocks = {}
    for b in MAIN_BANDS:
        brows = by_band[b]
        base_claim = 0
        for r in brows:
            base_claim += score_with_energy(r, 0.0, 1, 0.0)["n_cert"]
        cells = score_grid(brows, base_claim)
        # J1 cells across the extension grid
        j1_cells = [nm for nm, g in cells.items()
                    if g["rate"] is not None and g["rate"] <= RATE_TARGET
                    and g["retention"] >= RET_TARGET
                    and g["survival"] >= SURV_TARGET]
        # best (min) rate under retention+survival constraints
        cand = [g for g in cells.values()
                if g["rate"] is not None and g["retention"] >= RET_TARGET
                and g["survival"] >= SURV_TARGET]
        best = min(cand, key=lambda g: g["rate"]) if cand else None
        best_name = None
        if best is not None:
            best_name = next(nm for nm, g in cells.items() if g is best)
        band_blocks[str(b)] = {
            "n_lives": len(brows), "n_base": base_claim,
            "baseline_survival": sum(
                score_with_energy(r, 0.0, 1, 0.0)["alive"]
                for r in brows) / len(brows),
            "grid": cells, "J1_cells": j1_cells,
            "best_constrained_cell": (
                {"cell": best_name, **best} if best is not None else None),
            "j1": bool(j1_cells),
            "best_rate_constrained": best["rate"] if best else None}
        print(f"BAND {b}: J1 cells {j1_cells or 'NONE'} | best constrained "
              f"rate {band_blocks[str(b)]['best_rate_constrained']}")

    # 4. k=0.75 anchor: bit-for-bit vs 1522 product
    anchor = load_anchor()
    anchor_ok = gate_ok
    anchor_report = {}
    for b in MAIN_BANDS:
        for band in B_EXT:
            nm = f"b{band:.2f}_k0.75"
            mine = band_blocks[str(b)]["grid"][nm]
            exp = anchor[(str(b), nm)]
            ok = (mine["n_cert"] == exp["n_cert"]
                  and mine["n_wrong"] == exp["n_wrong"]
                  and mine["alive"] == exp["alive"])
            anchor_report[f"{b}:{nm}"] = {
                "ok": ok, "mine": {"n_cert": mine["n_cert"],
                                   "n_wrong": mine["n_wrong"],
                                   "alive": mine["alive"]},
                "expected_1522": exp}
            anchor_ok = anchor_ok and ok
    print("ANCHOR k=0.75 vs 1522:",
          "PASS (9/9)" if anchor_ok else "FAIL",)

    # 5. property checks W8/W9/W10
    mut = mutations()
    w8 = w9 = w10 = True
    for b in MAIN_BANDS:
        cells = band_blocks[str(b)]["grid"]
        for band in B_EXT:
            prev_rate = prev_ret = prev_surv = None
            for kc in K_EXT:
                g = cells[f"b{band:.2f}_k{kc:.2f}"]
                if prev_rate is not None:
                    if g["rate"] is not None and g["rate"] > prev_rate + 1e-12:
                        w8 = False
                    if g["retention"] > prev_ret + 1e-12:
                        w9 = False
                    if abs(g["survival"] - prev_surv) > 1e-12:
                        w10 = False
                prev_rate = g["rate"] if g["rate"] is not None else prev_rate
                prev_ret, prev_surv = g["retention"], g["survival"]
    for cse in mut:
        if cse["id"] == "W8_k_rate_monotone":
            cse["pass"] = w8
        elif cse["id"] == "W9_k_retention_monotone":
            cse["pass"] = w9
        elif cse["id"] == "W10_survival_k_invariant":
            cse["pass"] = w10

    # 6. verdict
    band_states = [{"j1": band_blocks[str(b)]["j1"],
                    "best_rate_constrained":
                        band_blocks[str(b)]["best_rate_constrained"],
                    "n_base": band_blocks[str(b)]["n_base"]}
                   for b in MAIN_BANDS]
    verdict = judge(anchor_ok, band_states)
    all_pass = all(c["pass"] for c in mut)
    payload = {
        "prereg": "docs/1524 (E1 margin-family k-extension, zero new band)",
        "date": "2026-11-16",
        "authorization": "owner overnight mandate D-2026-11-16-03 "
                         "(E1 margin family explicitly listed)",
        "gate": {"n_cert": g_claim, "n_wrong": g_wrong, "alive": g_alive,
                 "expected": GATE_EXPECT, "ok": gate_ok},
        "anchor_k075_vs_1522": {"ok": anchor_ok, "cells": anchor_report},
        "bands": band_blocks,
        "verdict": verdict,
        "frozen_grids": {"k_ext": list(K_EXT), "band_ext": list(B_EXT),
                         "n_buy": NBUY},
        "targets_frozen": {"rate": RATE_TARGET, "retention": RET_TARGET,
                           "survival": SURV_TARGET},
        "design": "replay 240 existing lives from docs/1522 (same seeds; "
                  "zero-drift proven), offline re-score over k in "
                  "{0.75 anchor,1.0,1.25,1.5,2.0,2.5,3.0,4.0} x band in "
                  "{0.30,0.35,0.40}, n_buy=3; per-band J1 evaluation; "
                  "k does not affect purchase triggering => survival "
                  "invariant; no src change; truth only for scoring",
        "limits": "rate 0 cells are 0/n finite-sample, not certified "
                  "<=1e-4; E4 closure is scoped to n3 + margin family + "
                  "current energy budget, not a whole-space theorem; "
                  "single-band pass is NOT confirmation (hard rule 3)",
        "mutations": mut, "mutations_all_pass": all_pass,
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    for cse in mut:
        print("  MUT %-28s %s" % (cse["id"],
                                  "PASS" if cse["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
