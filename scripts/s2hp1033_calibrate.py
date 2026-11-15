"""docs/1033 preregistration input: offline MDE calibration from the docs/1031
pilot data (results/s2formal1028_main_r2.json seed_rows).

ZERO new worlds: this re-samples the stored 200-pair per-family diff vectors
(Q1: v015_S - v014_S alive; Q3: oracle_S - v015_S / oracle_S - v014_S alive)
to estimate what CI half-width (hence MDE) an n-pair paired bootstrap gives
on this device.  A simulated "experiment" draws n i.i.d. pairs from the pilot
empirical distribution (no recentering - the sampling noise of the estimate is
part of what power must capture), computes the bootstrap CI with the
docs/1022 s5 percentile convention (inner B=2000 here - the real gate uses
B=10000), and "detects" iff that CI excludes 0.
Sanity anchor: the simulated half-width at n=200 must reproduce the measured
1031 CI half-widths (0.045 / 0.060 for Q1).

purpose: freeze the n for docs/1033 with an honest resolution statement
BEFORE the new band is touched.  This file is not a gate and produces no
verdict word.

output: results/s2hp1033_calibrate.json
run: .venv/Scripts/python.exe scripts/s2hp1033_calibrate.py
"""
from __future__ import annotations

import json
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "results", "s2formal1028_main_r2.json")
JUDGE = os.path.join(ROOT, "results", "s2formal1028_judgement.json")
OUT = os.path.join(ROOT, "results", "s2hp1033_calibrate.json")

FAMILIES = ["sparse_8", "sparse_short6"]
SEEDS = 200
NS = [200, 400, 800, 1600]
REPS = 500
INNER_B = 2000
RNG_SEED = 20261113


def boot_ci(diffs: np.ndarray, rng: np.random.Generator, b: int) -> tuple[float, float]:
    """docs/1022 s5 convention; returns (mean, HALF-width) of the bootstrap CI."""
    n = len(diffs)
    idx = rng.integers(0, n, size=(b, n))
    m = np.sort(diffs[idx].mean(axis=1))
    lo = float(m[int(round(0.025 * (b - 1)))])
    hi = float(m[int(round(0.975 * (b - 1)))])
    mean = float(diffs.mean())
    return mean, (hi - lo) / 2.0


def main() -> int:
    d = json.load(open(MAIN, encoding="utf-8"))
    idx = {(r["family"], r["seed"], r["cell"]): r for r in d["seed_rows"]}
    out = {"purpose": "docs/1033 preregistration MDE derivation (offline, zero new worlds)",
           "source": "results/s2formal1028_main_r2.json seed_rows (docs/1031 pilot, n=200)",
           "inner_b": INNER_B, "reps": REPS,
           "rng": f"default_rng({RNG_SEED}) sequential per (vector, n, rep)",
           "measured_1031": {}, "vectors": {}, "sim": {}}

    vectors = {}
    for fam in FAMILIES:
        vectors[fam] = {
            "q1_v015_minus_v014": [int(idx[(fam, s, "v015_S")]["alive"])
                                   - int(idx[(fam, s, "v014_S")]["alive"])
                                   for s in range(SEEDS)],
            "q3_oracle_minus_v015": [int(idx[(fam, s, "oracle_S")]["alive"])
                                     - int(idx[(fam, s, "v015_S")]["alive"])
                                     for s in range(SEEDS)],
            "q3_oracle_minus_v014": [int(idx[(fam, s, "oracle_S")]["alive"])
                                     - int(idx[(fam, s, "v014_S")]["alive"])
                                     for s in range(SEEDS)],
        }
        v1 = np.array(vectors[fam]["q1_v015_minus_v014"], dtype=float)
        out["vectors"][fam] = {
            "q1_mean": round(float(v1.mean()), 4),
            "q1_sd": round(float(v1.std(ddof=1)), 4),
            "q1_nonzero_pairs": int(np.count_nonzero(v1)),
            "q3a_mean": round(float(np.mean(vectors[fam]["q3_oracle_minus_v015"])), 4),
            "q3b_mean": round(float(np.mean(vectors[fam]["q3_oracle_minus_v014"])), 4),
        }

    j = json.load(open(JUDGE, encoding="utf-8"))
    for fam in FAMILIES:
        ci = j["P2"][fam]["ci95"]
        out["measured_1031"][fam] = {
            "q1_ci95": ci,
            "q1_halfwidth": round((ci[1] - ci[0]) / 2.0, 4),
            "q3_oracle_v015_ci95": j["P4"]["primary"][fam]["ci95"],
            "q3_oracle_v015_halfwidth": round(
                (j["P4"]["primary"][fam]["ci95"][1] - j["P4"]["primary"][fam]["ci95"][0]) / 2.0, 4),
        }

    rng = np.random.default_rng(RNG_SEED)
    for fam in FAMILIES:
        out["sim"][fam] = {}
        for key in ("q1_v015_minus_v014", "q3_oracle_minus_v015", "q3_oracle_minus_v014"):
            emp = np.array(vectors[fam][key], dtype=float)
            rows = {}
            for n in NS:
                hw, excl = [], 0
                for _ in range(REPS):
                    samp = emp[rng.integers(0, len(emp), size=n)]
                    m, h = boot_ci(samp, rng, INNER_B)
                    hw.append(h)
                    if m - h > 0 or m + h < 0:
                        excl += 1
                rows[str(n)] = {
                    "median_halfwidth": round(float(np.median(hw)), 4),
                    "p90_halfwidth": round(float(np.percentile(hw, 90)), 4),
                    "power_exclude0_at_pilot": round(excl / REPS, 4),
                    "normal_approx_halfwidth": round(
                        1.96 * float(np.std(emp, ddof=1)) / np.sqrt(n), 4),
                }
            out["sim"][fam][key] = rows

    # analytic power curve (no rng): power(delta) = Phi(d*z - 1.96) + Phi(-d*z - 1.96)
    # with z = sqrt(n)*|delta_pilot_mean|/sigma_hat; equivalently the power an
    # effect of k * halfwidth(n) would have (d = k*1.96).
    import math

    def phi(x: float) -> float:
        return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

    out["analytic_power"] = {}
    for fam in FAMILIES:
        v1 = np.array(vectors[fam]["q1_v015_minus_v014"], dtype=float)
        sd = float(v1.std(ddof=1))
        mu = abs(float(v1.mean()))
        curve = {}
        for n in NS:
            z0 = math.sqrt(n) * mu / sd
            row = {f"power_at_pilot_mean": round(phi(z0 - 1.96) + phi(-z0 - 1.96), 4)}
            for k in (1.0, 1.27, 1.65, 2.0):
                d = k * 1.96
                row[f"power_at_{k}x_halfwidth"] = round(phi(d - 1.96) + phi(-d - 1.96), 4)
            curve[str(n)] = row
        out["analytic_power"][fam] = {"q1_sd": round(sd, 4), "q1_abs_mean": round(mu, 4),
                                      "by_n": curve}

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    for fam in FAMILIES:
        q1 = out["sim"][fam]["q1_v015_minus_v014"]
        print(f"[{fam}] Q1 median halfwidth: "
              + " ".join(f"n={n}:{q1[str(n)]['median_halfwidth']:.4f}" for n in NS))
        print(f"[{fam}] Q1 power at pilot mean ({out['vectors'][fam]['q1_mean']}): "
              + " ".join(f"n={n}:{q1[str(n)]['power_exclude0_at_pilot']:.3f}" for n in NS))
        q3 = out["sim"][fam]["q3_oracle_minus_v015"]
        print(f"[{fam}] Q3 median halfwidth: "
              + " ".join(f"n={n}:{q3[str(n)]['median_halfwidth']:.4f}" for n in NS))
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
