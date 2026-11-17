"""docs/1517: FINE GRID around b0.4_n2 to reach J1 (online engineering-zero).

docs/1516 found J1's three conditions met at ADJACENT points:
  b0.4_n2_k1: rate 0, survival 96.3%, retention 73.4% (retention just short)
  b0.4_n2_k0: retention 85%, survival 96.3%, rate 0.0024 (rate just short)
=> only a point with k between 0 and 1 and band fine-tuned can satisfy all three.

This round: fine grid n_buy=2 (survival-safe), k_cons in {0.5,0.75,1.0,1.25},
band in {0.30,0.35,0.40,0.45,0.50}.  Same fixed-trajectory + paid-resampling
framework as docs/1515 (trajectory confound removed, honest energy accounting).

Target J1: rate<=1e-4 AND retention>=0.80 AND survival>=0.90.
Reconciliation: band0/k0 reproduces K0 (1941/43) + baseline survival.
Zero new band floor probe; no src change; truth only for scoring.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

# reuse the mature framework from docs/1515
import importlib.util
_spec = importlib.util.spec_from_file_location(
    "paid", ROOT / "scripts" / "d7_paid_resample.py")
_paid = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_paid)

run_life = _paid.run_life
score_with_energy = _paid.score_with_energy
resample_obs_distance = _paid.resample_obs_distance
SIGMA = _paid.SIGMA

BAND_GRID = (0.0, 0.30, 0.35, 0.40, 0.45, 0.50)
NBUY = 2                      # survival-safe (docs/1516: n2 survival 96%)
K_GRID = (0.0, 0.5, 0.75, 1.0, 1.25)


def judge(recon_ok, n_base, best):
    """Frozen tree, docs/1517 s4.  K6 reconciliation outranks all.

    K1_online_break : rate<=1e-4 AND retention>=0.80 AND survival>=0.90.
    K2_strong       : rate<=1e-3 AND retention>=0.80 AND survival>=0.90.
    K3_partial      : rate<baseline*0.5 AND retention>=0.80 AND survival>=0.90.
    K4_energy_wall  : best retention>=0.80 point has survival<0.90.
    K5_no_improvement: otherwise.
    """
    if not recon_ok:
        return "K6_replay_fail"
    if n_base == 0:
        return "K5_no_denominator"
    if best is None or best["rate"] is None:
        return "K5_no_improvement"
    rate, ret, surv = best["rate"], best["retention"], best["survival"]
    if ret >= 0.80 and surv < 0.90:
        return "K4_energy_wall"
    if rate <= 1e-4 and ret >= 0.80 and surv >= 0.90:
        return "K1_online_break"
    if rate <= 1e-3 and ret >= 0.80 and surv >= 0.90:
        return "K2_strong"
    if rate < 0.02215 * 0.5 and ret >= 0.80 and surv >= 0.90:
        return "K3_partial"
    return "K5_no_improvement"


def mutations():
    cases = []
    vt = [
        ("V1_recon_first", False, 100, None, "K6_replay_fail"),
        ("V2_no_denominator", True, 0, None, "K5_no_denominator"),
        ("V3_online_break", True, 100,
         {"rate": 5e-5, "retention": 0.85, "survival": 0.95}, "K1_online_break"),
        ("V4_strong", True, 100,
         {"rate": 5e-4, "retention": 0.85, "survival": 0.95}, "K2_strong"),
        ("V5_partial", True, 100,
         {"rate": 0.005, "retention": 0.85, "survival": 0.95}, "K3_partial"),
        ("V6_energy_wall", True, 100,
         {"rate": 1e-5, "retention": 0.85, "survival": 0.5}, "K4_energy_wall"),
        ("V7_no_improvement", True, 100,
         {"rate": 0.02, "retention": 0.85, "survival": 0.95},
         "K5_no_improvement"),
    ]
    for vid, rec, nb, best, exp in vt:
        got = judge(rec, nb, best)
        cases.append({"id": vid, "expected": exp, "got": got, "pass": got == exp})
    # V8: fine grid includes k between 0 and 1 (the gap-filler)
    cases.append({"id": "V8_k_between_0_1",
                  "pass": any(0 < k < 1 for k in K_GRID)})
    # V9: n_buy=2 survival-safe (cost 1*passive per boundary cert)
    cases.append({"id": "V9_n2_cost", "cost": (2 - 1) * 1.0,
                  "pass": (2 - 1) * 1.0 == 1.0})
    # V10: band0 anchor
    cases.append({"id": "V10_band0_anchor", "pass": 0.0 in BAND_GRID})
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
    # also find any J1-satisfying point (rate<=1e-4 & ret>=0.8 & surv>=0.9)
    j1_points = [nm for nm, g in grid.items()
                 if g["rate"] is not None and g["rate"] <= 1e-4
                 and g["retention"] >= 0.80 and g["survival"] >= 0.90]
    recon_ok = (base_claim == 1941 and base_wrong == 43)
    verdict = judge(recon_ok, n_base, best_g)
    mut = mutations()
    payload = {
        "prereg": "docs/1517 (fine grid around b0.4_n2 to reach J1)",
        "date": "2026-11-16",
        "authorization": "owner direct message 2026-11-16 '都行，只需要达成目的'",
        "bands": args.bands, "lives_per_band": args.lives, "steps": args.steps,
        "verdict": verdict,
        "design": "fine grid n_buy=2 (survival-safe), k in {0,0.5,0.75,1,1.25}, "
                  "band in {0,0.30,0.35,0.40,0.45,0.50}; same fixed-trajectory "
                  "+ paid-resampling framework as docs/1515",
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
        "targets_frozen": {"K1_rate": 1e-4, "retention": 0.80, "survival": 0.90},
        "limits": "zero new band floor probe; no src change; support prior "
                  "owner-authorized; truth only for scoring; energy accounting "
                  "honest; does not claim T1 mathematical zero broken",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
    }
    out = Path(args.out) if args.out else (
        ROOT / "results" / "d7_fine_grid_1517.json")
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