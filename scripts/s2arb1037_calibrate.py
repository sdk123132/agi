"""docs/1037 resolution calibration: pooled three-band arbitration, offline.

ZERO new worlds: everything is resampled from the already-consumed seed_rows
of docs/1031 (band 2163000, n=200) and docs/1034 (band 2170000, n=1600),
exactly the docs/1033 s6 precedent (calibrate before the prereg, offline).

Anchors (must hit to trust the calibration device):
  simulated n=200 half-width from the 1031 empirical diff vector
    == the actual 1031 bootstrap half-width (0.0450 / 0.0600);
  simulated n=1600 half-width from the 1034 empirical diff vector
    == the actual 1034 half-width (0.0178 / 0.0225).

Predictions for docs/1037 (frozen as expectations, verdicts stay offline):
  pooled half-width with a third 200-seed band drawn exchangeably from the
  existing pool (the exchangeability assumption is stated, not assumed true);
  stratified (equal-band-weight) sensitivity half-width;
  n_required to push the pooled half-width to 0.01 / 0.005 under the observed
  pooled dispersion (the "never judgable below X pp" quantification inputs).

run: .venv/Scripts/python.exe scripts/s2arb1037_calibrate.py
out: results/s2arb1037_calibrate.json
"""
from __future__ import annotations

import json
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAMILIES = ["sparse_8", "sparse_short6"]
B = 2000          # inner bootstrap reps per simulation (docs/1033 s6 convention)
REPS = 500        # outer simulation reps
RNG = 20261113

M_1031 = os.path.join(ROOT, "results", "s2formal1028_main_r2.json")
M_1034 = os.path.join(ROOT, "results", "s2hp1033_main_r2.json")
OUT = os.path.join(ROOT, "results", "s2arb1037_calibrate.json")

# actual published half-widths (from the two rounds' judgement products,
# re-read here from the products, not from the docs)
J_1031 = os.path.join(ROOT, "results", "s2formal1028_judgement.json")
J_1034 = os.path.join(ROOT, "results", "s2hp1033_judgement.json")


def diff_vec(path: str, fam: str) -> np.ndarray:
    d = json.load(open(path, encoding="utf-8"))
    idx = {}
    for r in d["seed_rows"]:
        if r["family"] == fam and r["cell"] in ("v015_S", "v014_S"):
            idx.setdefault(r["seed"], {})[r["cell"]] = int(bool(r["alive"]))
    seeds = sorted(idx)
    assert len(seeds) == len(idx)
    return np.array([idx[s]["v015_S"] - idx[s]["v014_S"] for s in seeds],
                    dtype=float)


def actual_hw(jpath: str, key: str, fam: str) -> float:
    j = json.load(open(jpath, encoding="utf-8"))
    lo, hi = j[key][fam]["ci95"]
    return round((hi - lo) / 2.0, 4)


def sim_hw(diffs: np.ndarray, n: int, rng: np.random.Generator) -> float:
    """One outer rep: draw n i.i.d. from the empirical vector (no recenter),
    inner bootstrap B, return the CI half-width."""
    draw = diffs[rng.integers(0, len(diffs), size=n)]
    idx = rng.integers(0, n, size=(B, n))
    means = np.sort(draw[idx].mean(axis=1))
    lo = means[int(round(0.025 * (B - 1)))]
    hi = means[int(round(0.975 * (B - 1)))]
    return (hi - lo) / 2.0


def med_hw(diffs: np.ndarray, n: int, seed: int) -> float:
    rng = np.random.default_rng(seed)
    return round(float(np.median([sim_hw(diffs, n, rng)
                                  for _ in range(REPS)])), 4)


def main() -> int:
    d31 = {f: diff_vec(M_1031, f) for f in FAMILIES}
    d34 = {f: diff_vec(M_1034, f) for f in FAMILIES}
    pool = {f: np.concatenate([d31[f], d34[f]]) for f in FAMILIES}

    out = {"registry": "docs/1037 (calibration precedes the prereg; zero new worlds)",
           "sources": {"band_1031": M_1031, "band_1034": M_1034,
                       "judgement_1031": J_1031, "judgement_1034": J_1034},
           "n": {"band_1031": 200, "band_1034": 1600},
           "inner_B": B, "outer_reps": REPS, "rng": RNG}

    # ---- anchors
    anchors = {}
    for f in FAMILIES:
        a31 = med_hw(d31[f], 200, RNG + 1)
        a34 = med_hw(d34[f], 1600, RNG + 2)
        act31 = actual_hw(J_1031, "P2", f)
        act34 = actual_hw(J_1034, "Q1", f)
        anchors[f] = {"sim_n200": a31, "actual_1031": act31,
                      "sim_n1600": a34, "actual_1034": act34,
                      "anchor_pass": bool(abs(a31 - act31) <= 0.003
                                          and abs(a34 - act34) <= 0.003)}
    out["anchors"] = anchors
    out["anchor_convention"] = ("pass iff |sim - actual| <= 0.003 "
                                "(docs/1033 s6 hit its anchor exactly; this "
                                "round states the tolerance in advance)")

    # ---- pooled prediction: third band of 200 drawn exchangeably from the pool
    # (band labels ignored under exchangeability; assumption stated)
    pooled_pred = {}
    for f in FAMILIES:
        rng = np.random.default_rng(RNG + 3)
        hws = []
        for _ in range(REPS):
            third = pool[f][rng.integers(0, len(pool[f]), size=200)]
            full = np.concatenate([pool[f], third])
            idx = rng.integers(0, len(full), size=(B, len(full)))
            means = np.sort(full[idx].mean(axis=1))
            lo = means[int(round(0.025 * (B - 1)))]
            hi = means[int(round(0.975 * (B - 1)))]
            hws.append((hi - lo) / 2.0)
        pooled_pred[f] = {"median_hw": round(float(np.median(hws)), 4),
                          "p90_hw": round(float(np.percentile(hws, 90)), 4)}
    out["pooled_prediction_n2000"] = pooled_pred

    # ---- two-band pool as-is (no third band): the C1 handoff's ~0.015 claim
    two_band = {}
    for f in FAMILIES:
        rng = np.random.default_rng(RNG + 4)
        full = pool[f]
        hws = []
        for _ in range(REPS):
            idx = rng.integers(0, len(full), size=(B, len(full)))
            means = np.sort(full[idx].mean(axis=1))
            hws.append((means[int(round(0.975 * (B - 1)))]
                        - means[int(round(0.025 * (B - 1)))]) / 2.0)
        two_band[f] = {"median_hw": round(float(np.median(hws)), 4),
                       "n": int(len(full))}
    out["two_band_pool_n1800"] = two_band

    # ---- n_required for target half-widths under observed pooled dispersion
    # W(n) ~ c * sigma / sqrt(n); c calibrated from the anchors (median over
    # the four anchor cells), then inverted.
    sig = {f: float(np.std(pool[f], ddof=1)) for f in FAMILIES}
    n_req = {}
    for f in FAMILIES:
        rows = {}
        for target in (0.0100, 0.0050, 0.0025):
            # empirical scaling: from the pooled prediction, W ~ sigma_pool * c / sqrt(n)
            n_cur = 2000  # 200 + 1600 + 200
            c = pooled_pred[f]["median_hw"] * np.sqrt(n_cur) / sig[f]
            nreq = int(np.ceil((c * sig[f] / target) ** 2))
            rows[f"hw_{target:.4f}"] = {"n_required_pairs": nreq,
                                        "multiple_of_current_pool": round(nreq / n_cur, 2)}
        n_req[f] = {"pooled_sd": round(sig[f], 4), **rows}
    out["n_required"] = n_req
    out["n_required_note"] = (
        "W scales as sigma/sqrt(n) only under i.i.d. exchangeability and a "
        "dispersion that does not grow with more bands; these are the "
        "documented assumptions of the boundary, not established facts")

    # ---- two-band point estimates (sign table inputs, descriptive)
    pts = {}
    for f in FAMILIES:
        pts[f] = {"mean_1031": round(float(d31[f].mean()), 4),
                  "mean_1034": round(float(d34[f].mean()), 4),
                  "pool_mean_2band": round(float(pool[f].mean()), 4)}
    out["point_estimates_existing_bands"] = pts

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: out[k] for k in ("anchors", "pooled_prediction_n2000",
                                          "two_band_pool_n1800", "n_required",
                                          "point_estimates_existing_bands")},
                     ensure_ascii=False, indent=1))
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
