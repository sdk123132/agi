"""docs/1522: L1 adoption prerequisite -- two NEW independent bands, 80 lives
each, reproducing the b0.40_k0.50 J1 point (rate<=1e-4, retention>=0.80,
survival>=0.90) established by docs/1520 on the zero-new-band floor probe.

Design (frozen in docs/1522 before execution):
  1. Device zero-drift gate FIRST: replay lives 2301000/2302000 (40/band,
     same seeds as 1519) and check band0/k0 scoring reproduces 1501 S3
     bit-for-bit: n_cert=1941, n_wrong=43, survival 78/80=97.5%.
  2. Main experiment: NEW bands 2311000/2321000, 80 lives each
     (seeds band+100+i, i in [0,80)), full frozen 20-cell grid (same as
     1519): band {0,0.30,0.35,0.40,0.45} x k {0,0.25,0.5,0.75}, n_buy=3.
     Per-band reads reported; no cell cherry-picking.
  3. Primary criterion cell = b0.40_k0.50 (docs/1520 L1 point).
Verdict tree (C-series, frozen): C6 > C5(denominator) > C4(energy wall) >
C1_confirmed / C2_one_band / C3_near_miss / C5_no_improvement.
No src change (mechanism lives in scripts/d7_paid_resample.py); default
branch is src-untouched; contract tests land in tests/ separately.
Truth only for scoring; energy accounting honest.
Authorization: owner overnight mandate (D-2026-11-16-03, incl. autonomous
band allocation) + direct instruction "按新端点定义（1521）推进".
Adoption decision itself stays with owner.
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

# frozen grids, identical element-wise to docs/1519
BAND_GRID = (0.0, 0.30, 0.35, 0.40, 0.45)
K_GRID = (0.0, 0.25, 0.5, 0.75)
NBUY = 3

GATE_BANDS = (2301000, 2302000)   # replay gate: existing lives, 40/band
GATE_LIVES = 40
GATE_EXPECT = {"n_cert": 1941, "n_wrong": 43, "alive": 78}  # 1501 S3 / 1520

MAIN_BANDS = (2311000, 2321000)   # NEW independent bands, 80 lives each
MAIN_LIVES = 80
PRIMARY = "b0.40_k0.50"           # docs/1520 L1 working point


def judge_band(primary_cell, n_base):
    """Per-band J1 evaluation on the primary cell (frozen thresholds)."""
    if n_base == 0:
        return "no_denominator"
    if primary_cell is None:
        return "no_cell"
    rate = primary_cell["rate"]
    ret = primary_cell["retention"]
    surv = primary_cell["survival"]
    if rate is None:
        return "no_denominator"
    j1 = rate <= 1e-4 and ret >= 0.80 and surv >= 0.90
    if j1:
        return "J1_pass"
    if ret >= 0.80 and surv < 0.90:
        return "energy_wall"
    return "miss"


def judge(recon_ok, band_a, band_b):
    """Frozen tree, docs/1522 s4.  Device gate outranks all.

    C6_replay_fail    : replay gate bit-for-bit failure.
    C5_no_denominator : new-band baseline n_cert == 0.
    C4_energy_wall    : >=1 band primary cell survival <0.90 with other
                        conditions fine on that band.
    C1_confirmed      : BOTH bands primary cell pass rate<=1e-4,
                        retention>=0.80, survival>=0.90.
    C2_one_band       : exactly one band passes all three.
    C3_near_miss      : neither passes; per-band nearest-gap quantified.
    C5_no_improvement : otherwise.
    """
    if not recon_ok:
        return "C6_replay_fail"
    if band_a is None or band_b is None:
        return "C5_no_denominator"
    states = (band_a["verdict_band"], band_b["verdict_band"])
    if "no_denominator" in states:
        return "C5_no_denominator"
    # frozen order: C6 > C5 > C4 > C1/C2/C3/C5 (C4 outranks C1/C2)
    if "energy_wall" in states:
        return "C4_energy_wall"
    if states == ("J1_pass", "J1_pass"):
        return "C1_confirmed"
    if "J1_pass" in states:
        return "C2_one_band"
    return "C3_near_miss"


def mutations():
    cases = []

    def j1_case(vid, ba_v, bb_v, exp):
        def mk(v):
            if v == "no_denominator":
                return None
            return {"verdict_band": v}
        got = judge(True, mk(ba_v), mk(bb_v))
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    # V1: device gate failure outranks everything (even two J1 bands)
    got_v1 = judge(False, {"verdict_band": "J1_pass"},
                   {"verdict_band": "J1_pass"})
    cases.append({"id": "V1_replay_fail_gate", "expected": "C6_replay_fail",
                  "got": got_v1, "pass": got_v1 == "C6_replay_fail"})
    j1_case("V2_no_denominator", "no_denominator", "J1_pass",
            "C5_no_denominator")
    j1_case("V3_both_pass", "J1_pass", "J1_pass", "C1_confirmed")
    j1_case("V4_one_band", "J1_pass", "miss", "C2_one_band")
    j1_case("V5_both_miss", "miss", "miss", "C3_near_miss")
    j1_case("V6_energy_wall", "energy_wall", "energy_wall",
            "C4_energy_wall")
    j1_case("V7_energy_wall_one_band", "energy_wall", "miss",
            "C4_energy_wall")
    # V8: band symmetry (independent per-band evaluation, swapped order)
    cases.append({"id": "V8_band_symmetry",
                  "pass": judge(True, {"verdict_band": "J1_pass"},
                                {"verdict_band": "miss"}) ==
                  judge(True, {"verdict_band": "miss"},
                        {"verdict_band": "J1_pass"})})
    # V9: grid frozen identical to 1519
    g1519 = {"band": [0.0, 0.30, 0.35, 0.40, 0.45],
             "k_cons": [0.0, 0.25, 0.5, 0.75], "n_buy": 3}
    mine = {"band": list(BAND_GRID), "k_cons": list(K_GRID), "n_buy": NBUY}
    cases.append({"id": "V9_grid_frozen_same_1519",
                  "pass": g1519 == mine})
    # V10: seed generation deterministic (band, band+100+i), i in [0,80)
    jobs = [(b, b + 100 + i, 300) for b in MAIN_BANDS
            for i in range(MAIN_LIVES)]
    ok = (len(jobs) == 160 and jobs[0] == (2311000, 2311100, 300)
          and jobs[79] == (2311000, 2311179, 300)
          and jobs[80] == (2321000, 2321100, 300)
          and jobs[-1] == (2321000, 2321179, 300)
          and len({(b, s) for b, s, _ in jobs}) == 160)
    cases.append({"id": "V10_seed_generation", "pass": ok})
    # V11: refuse-to-overwrite guard exists in main (results/ append-only)
    import inspect as _ins
    src_main = _ins.getsource(main)
    cases.append({"id": "V11_refuse_overwrite",
                  "pass": "out.exists()" in src_main and "return 1" in src_main})
    # V12: pickle-safe import (run_life importable by real module name)
    cases.append({"id": "V12_pickle_safe_module",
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


def score_rows(rows, label, lives_expected):
    """Full 20-cell grid on this band-set + baseline; reads reported all."""
    base_claim = base_wrong = base_alive = 0
    for r in rows:
        s = score_with_energy(r, 0.0, 1, 0.0)
        base_claim += s["n_cert"]
        base_wrong += s["n_wrong"]
        base_alive += s["alive"]
    n_base = base_claim
    base_surv = base_alive / len(rows) if rows else 0.0
    grid = {}
    for band in BAND_GRID:
        for kc in K_GRID:
            tc = tw = ta_ = bought = 0
            for r in rows:
                s = score_with_energy(r, band, NBUY, kc)
                tc += s["n_cert"]
                tw += s["n_wrong"]
                ta_ += s["alive"]
                bought += s["bought"]
            nl = len(rows)
            grid[f"b{band:.2f}_k{kc:.2f}"] = {
                "band": band, "n_buy": NBUY, "k_cons": kc,
                "n_cert": tc, "n_wrong": tw,
                "retention": tc / n_base if n_base else 0.0,
                "rate": tw / tc if tc else None,
                "alive": ta_, "survival": ta_ / nl if nl else 0.0,
                "bought_per_life": bought / nl if nl else 0.0}
    # J1 points across ALL cells (reported, not cherry-picked)
    j1_points = [nm for nm, g in grid.items()
                 if g["rate"] is not None and g["rate"] <= 1e-4
                 and g["retention"] >= 0.80 and g["survival"] >= 0.90]
    primary = grid[PRIMARY]
    vband = judge_band(primary, n_base)
    return {
        "label": label, "n_lives": len(rows),
        "lives_expected": lives_expected,
        "baseline_band0": {"n_cert": base_claim, "n_wrong": base_wrong,
                           "alive": base_alive, "survival": base_surv},
        "grid": grid,
        "primary_cell": {"name": PRIMARY, **primary},
        "verdict_band": vband,
        "J1_satisfying_points": j1_points,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--steps", type=int, default=300)
    ap.add_argument("--out", type=str,
                    default=str(ROOT / "results" / "d7_n3_confirm_1522.json"))
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    out = Path(args.out)
    if out.exists():
        print("refuse to overwrite:", out)
        return 1

    # ---- 1. device zero-drift gate: replay existing lives, bit-for-bit
    gate_jobs = [(b, b + 100 + i, args.steps)
                 for b in GATE_BANDS for i in range(GATE_LIVES)]
    gate_jobs.sort(key=lambda z: (z[0], z[1]))
    gate_rows = run_jobs(gate_jobs, args.workers)
    g_claim = g_wrong = g_alive = 0
    for r in gate_rows:
        s = score_with_energy(r, 0.0, 1, 0.0)
        g_claim += s["n_cert"]
        g_wrong += s["n_wrong"]
        g_alive += s["alive"]
    recon_ok = (g_claim == GATE_EXPECT["n_cert"]
                and g_wrong == GATE_EXPECT["n_wrong"]
                and g_alive == GATE_EXPECT["alive"])
    gate_block = {
        "replayed_lives": len(gate_rows),
        "n_cert": g_claim, "n_wrong": g_wrong, "alive": g_alive,
        "expected": GATE_EXPECT, "ok": recon_ok}
    print("GATE replay:", "PASS" if recon_ok else "FAIL",
          "| n_cert", g_claim, "n_wrong", g_wrong, "alive", g_alive)
    if not recon_ok:
        payload = {"prereg": "docs/1522", "date": "2026-11-16",
                   "verdict": judge(False, None, None),
                   "gate": gate_block,
                   "limits": "device zero-drift gate FAILED; stop everything "
                             "until drift is diagnosed (docs/1522 s7)",
                   "mutations": mutations()}
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print("VERDICT: C6_replay_fail -- wrote", out.name)
        return 0

    # ---- 2. main experiment: two NEW independent bands, 80 lives each
    per_band = {}
    for b in MAIN_BANDS:
        jobs = [(b, b + 100 + i, args.steps) for i in range(MAIN_LIVES)]
        jobs.sort(key=lambda z: z[1])
        rows = run_jobs(jobs, args.workers)
        block = score_rows(rows, f"band{b}", MAIN_LIVES)
        per_band[str(b)] = block
        print(f"BAND {b}: primary {PRIMARY} rate="
              f"{block['primary_cell']['rate']} ret="
              f"{block['primary_cell']['retention']:.4f} surv="
              f"{block['primary_cell']['survival']:.3f} -> "
              f"{block['verdict_band']} | J1 points: "
              f"{block['J1_satisfying_points'] or 'NONE'}")

    # merged reads (reported, secondary to per-band independence): merge
    # per-band grids arithmetically (deterministic; per-band reduction is
    # already sorted by (cond, seed))
    merged_cells = {}
    for band in BAND_GRID:
        for kc in K_GRID:
            nm = f"b{band:.2f}_k{kc:.2f}"
            a = per_band[str(MAIN_BANDS[0])]["grid"][nm]
            c = per_band[str(MAIN_BANDS[1])]["grid"][nm]
            merged_cells[nm] = {
                "n_cert": a["n_cert"] + c["n_cert"],
                "n_wrong": a["n_wrong"] + c["n_wrong"],
                "alive": a["alive"] + c["alive"],
                "rate": (a["n_wrong"] + c["n_wrong"])
                        / (a["n_cert"] + c["n_cert"])
                        if (a["n_cert"] + c["n_cert"]) else None,
                "retention": None,  # needs merged baseline, filled below
                "survival": (a["alive"] + c["alive"]) / (MAIN_LIVES * 2)}
    base_total = sum(per_band[str(b)]["baseline_band0"]["n_cert"]
                     for b in MAIN_BANDS)
    wrong_total = sum(per_band[str(b)]["baseline_band0"]["n_wrong"]
                      for b in MAIN_BANDS)
    for nm, g in merged_cells.items():
        g["retention"] = g["n_cert"] / base_total if base_total else 0.0
    merged_primary = merged_cells[PRIMARY]
    merged_block = {
        "baseline_band0": {"n_cert": base_total, "n_wrong": wrong_total,
                           "survival": sum(
                               per_band[str(b)]["baseline_band0"]["survival"]
                               for b in MAIN_BANDS) / 2},
        "primary_cell": {"name": PRIMARY, **merged_primary},
        "note": "merged reads are arithmetic sums of per-band reads "
                "(deterministic); per-band independence is the primary "
                "criterion per docs/1522"}

    verdict = judge(True, per_band[str(MAIN_BANDS[0])],
                    per_band[str(MAIN_BANDS[1])])
    mut = mutations()
    payload = {
        "prereg": "docs/1522 (L1 adoption prerequisite: two new independent "
                  "bands, 80 lives each)",
        "date": "2026-11-16",
        "authorization": "owner overnight mandate D-2026-11-16-03 "
                         "(autonomous band allocation) + direct instruction "
                         "'按新端点定义（1521）推进'; adoption decision stays "
                         "with owner",
        "gate": gate_block,
        "bands": {"2311000": per_band["2311000"],
                  "2321000": per_band["2321000"]},
        "merged": merged_block,
        "verdict": verdict,
        "primary_cell_frozen": PRIMARY,
        "frozen_grids": {"band": list(BAND_GRID), "n_buy": NBUY,
                         "k_cons": list(K_GRID)},
        "targets_frozen": {"rate": 1e-4, "retention": 0.80,
                           "survival": 0.90},
        "design": "replay gate on existing lives 2301000/2302000 (40/band) "
                  "bit-for-bit vs 1501 S3; then NEW bands 2311000/2321000, "
                  "80 lives each, same 20-cell grid as 1519 (n_buy=3); "
                  "per-band J1 evaluation on b0.40_k0.50; no src change; "
                  "energy accounting honest; truth only for scoring",
        "band_ledger": {"new_allocation": "2311000-2311999 (confirm band A) + "
                       "2321000-2321999 (confirm band B), 2026-11-16, "
                       "GLM overnight, three-way vacancy check passed",
                        "replay_no_new_consumption":
                            "2301000/2302000 same-seed replay"},
        "limits": "adoption decision stays with owner; engineering-zero is "
                  "finite-sample, not T1 mathematical zero; single-band pass "
                  "is NOT confirmation (hard rule 3); all 20 cells reported",
        "mutations": mut,
        "mutations_all_pass": all(c["pass"] for c in mut),
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    for c in mut:
        print("  MUT %-28s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
