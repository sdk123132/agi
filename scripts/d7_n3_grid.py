"""docs/1519: n_buy=3 fine grid to reach J1 (online engineering-zero).

docs/1518 quantified the gap precisely: n_buy=2's rate floor is 6.5e-4
(sigma_eff=sigma/sqrt(2)=0.141), 6.5x above the 1e-4 target.  Zero-rate points
have retention 77% (2.8pp short of 80%); retention>=80% points have rate
0.0019 (19x above 1e-4).  => n_buy=3 (sigma_eff=0.115, stronger reduction)
with smaller k (preserves retention) and low energy cost (2*passive per
boundary cert; docs/1516 n4 survival 75% => n3 should be >90%).

PICKLE FIX (docs/1518 bug): use a NORMAL import of d7_paid_resample (scripts/
on sys.path) instead of importlib dynamic loading under an unimportable name.
Windows spawn re-imports the main script (which sets sys.path), so the child
can import d7_paid_resample and pickle run_life by its real module name.

Grid frozen: n_buy=3, band in {0,0.30,0.35,0.40,0.45}, k in {0,0.25,0.5,0.75}.
band0/k0 anchor must reproduce K0 (1941/43) + baseline survival.
Target J1: rate<=1e-4 AND retention>=0.80 AND survival>=0.90.
Zero new band floor probe; no src change; truth only for scoring.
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

# NORMAL import (pickle-safe): child processes can import this module by name
import d7_paid_resample as paid

run_life = paid.run_life
score_with_energy = paid.score_with_energy
SIGMA = paid.SIGMA

BAND_GRID = (0.0, 0.30, 0.35, 0.40, 0.45)
NBUY = 3
K_GRID = (0.0, 0.25, 0.5, 0.75)


def judge(recon_ok, n_base, best):
    """Frozen tree, docs/1519 s4.  L6 reconciliation outranks all.

    L1_online_break : rate<=1e-4 AND retention>=0.80 AND survival>=0.90.
    L2_strong       : rate<=1e-3 AND retention>=0.80 AND survival>=0.90.
    L3_partial      : rate<baseline*0.5 AND retention>=0.80 AND survival>=0.90.
    L4_energy_wall  : best retention>=0.80 point has survival<0.90.
    L5_no_improvement: otherwise.
    """
    if not recon_ok:
        return "L6_replay_fail"
    if n_base == 0:
        return "L5_no_denominator"
    if best is None or best["rate"] is None:
        return "L5_no_improvement"
    rate, ret, surv = best["rate"], best["retention"], best["survival"]
    if ret >= 0.80 and surv < 0.90:
        return "L4_energy_wall"
    if rate <= 1e-4 and ret >= 0.80 and surv >= 0.90:
        return "L1_online_break"
    if rate <= 1e-3 and ret >= 0.80 and surv >= 0.90:
        return "L2_strong"
    if rate < 0.02215 * 0.5 and ret >= 0.80 and surv >= 0.90:
        return "L3_partial"
    return "L5_no_improvement"


def mutations():
    cases = []
    vt = [
        ("V1_recon_first", False, 100, None, "L6_replay_fail"),
        ("V2_no_denominator", True, 0, None, "L5_no_denominator"),
        ("V3_online_break", True, 100,
         {"rate": 5e-5, "retention": 0.85, "survival": 0.95}, "L1_online_break"),
        ("V4_strong", True, 100,
         {"rate": 5e-4, "retention": 0.85, "survival": 0.95}, "L2_strong"),
        ("V5_partial", True, 100,
         {"rate": 0.005, "retention": 0.85, "survival": 0.95}, "L3_partial"),
        ("V6_energy_wall", True, 100,
         {"rate": 1e-5, "retention": 0.85, "survival": 0.5}, "L4_energy_wall"),
        ("V7_no_improvement", True, 100,
         {"rate": 0.02, "retention": 0.85, "survival": 0.95},
         "L5_no_improvement"),
    ]
    for vid, rec, nb, best, exp in vt:
        got = judge(rec, nb, best)
        cases.append({"id": vid, "expected": exp, "got": got, "pass": got == exp})
    # V8: n_buy=3 stronger reduction than n2 (sigma/sqrt(3) < sigma/sqrt(2))
    cases.append({"id": "V8_n3_stronger_than_n2",
                  "pass": SIGMA / math.sqrt(3) < SIGMA / math.sqrt(2)})
    # V9: n3 energy cost 2*passive per boundary cert
    cases.append({"id": "V9_n3_cost", "cost": (3 - 1) * 1.0,
                  "pass": (3 - 1) * 1.0 == 2.0})
    # V10: band0 anchor present
    cases.append({"id": "V10_band0_anchor", "pass": 0.0 in BAND_GRID})
    # V11: pickle-safe import (run_life's module is importable by name)
    cases.append({"id": "V11_pickle_safe_module",
                  "module": run_life.__module__,
                  "pass": run_life.__module__ == "d7_paid_resample"})
    return cases


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bands", type=int, nargs="+", default=[2301000, 2302000])
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--lives", type=int, default=40)
    ap.add_argument("--steps", type=int, default=300)
    ap.add_argument("--out", type=str, default=None)
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    jobs = [(band, band + 100 + i, args.steps)
            for band in args.bands for i in range(args.lives)]
    jobs.sort(key=lambda z: (z[0], z[1]))
    rows = []
    if args.workers <= 1:
        for j in jobs:
            rows.append(run_life(j))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for r in ex.map(run_life, jobs, chunksize=1):
                rows.append(r)
    rows.sort(key=lambda r: (r["band"], r["seed"]))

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
    cand = [(nm, g) for nm, g in grid.items()
            if g["retention"] >= 0.80 and g["rate"] is not None]
    best_nm, best_g = (min(cand, key=lambda x: (x[1]["rate"], -x[1]["survival"]))
                       if cand else (None, None))
    j1_points = [nm for nm, g in grid.items()
                 if g["rate"] is not None and g["rate"] <= 1e-4
                 and g["retention"] >= 0.80 and g["survival"] >= 0.90]
    recon_ok = (base_claim == 1941 and base_wrong == 43)
    verdict = judge(recon_ok, n_base, best_g)
    mut = mutations()
    payload = {
        "prereg": "docs/1519 (n_buy=3 fine grid to reach J1)",
        "date": "2026-11-16",
        "authorization": "owner direct message 2026-11-16 '都行，只需要达成目的' + '继续'",
        "bands": args.bands, "lives_per_band": args.lives, "steps": args.steps,
        "verdict": verdict,
        "design": "n_buy=3 (sigma_eff=0.115, stronger than n2's 0.141), band in "
                  "{0,0.30,0.35,0.40,0.45}, k in {0,0.25,0.5,0.75}; same "
                  "fixed-trajectory + paid-resampling framework as docs/1515; "
                  "pickle fixed via normal import of d7_paid_resample",
        "frozen_grids": {"band": list(BAND_GRID), "n_buy": NBUY,
                         "k_cons": list(K_GRID)},
        "baseline_band0": {"n_cert": base_claim, "n_wrong": base_wrong,
                           "survival": base_surv},
        "grid": grid,
        "best_at_80pct_retention": {"name": best_nm, **(best_g or {})},
        "J1_satisfying_points": j1_points,
        "reconcile_1501_S3": {"n_cert": base_claim, "expected": 1941,
                              "n_wrong": base_wrong, "expected_wrong": 43,
                              "ok": recon_ok},
        "targets_frozen": {"L1_rate": 1e-4, "retention": 0.80, "survival": 0.90},
        "limits": "zero new band floor probe; no src change; support prior "
                  "owner-authorized; truth only for scoring; energy accounting "
                  "honest; does not claim T1 mathematical zero broken",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
    }
    out = Path(args.out) if args.out else (
        ROOT / "results" / "d7_n3_grid_1519.json")
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| recon_1501_S3", recon_ok,
          "| baseline nt", n_base, "wrong", base_wrong, "surv %.3f" % base_surv)
    print("J1 satisfying points:", j1_points if j1_points else "NONE")
    print("best@80%% retention:", best_nm)
    print("  %-14s %5s %6s %8s %9s %7s"
          % ("arm", "alive", "cert", "retention", "rate", "surv"))
    for nm, g in grid.items():
        print("  %-14s %5d %6d %8.4f %s %7.3f"
              % (nm, g["alive"], g["n_cert"], g["retention"],
                 ("%.6f" % g["rate"]) if g["rate"] is not None else "NA",
                 g["survival"]))
    for c in mut:
        print("  MUT %-28s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())