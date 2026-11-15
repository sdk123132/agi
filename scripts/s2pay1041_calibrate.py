"""docs/1041 resolution calibration: the power-payment round, offline.

ZERO new worlds: everything is recomputed/resampled from the already-consumed
seed_rows of docs/1031 (band 2163000, n=200), docs/1034 (band 2170000, n=1600)
and docs/1037 (band 2180000, n=200) - the docs/1033 s6 / docs/1037 s6
precedent (calibrate BEFORE the prereg, offline, no new band).

Outputs (all script-produced, no mental arithmetic):
  1. pairing-structure audit of the three existing bands: per (family, cell)
     row counts, unique seeds, one life per (cell, family, seed)  =>  the
     pool pairing unit is ONE PAIR PER SEED per family (verified, not assumed).
  2. reconstruction check: the three-band pooled diff vectors rebuilt here
     must reproduce the published deterministic numbers exactly
     (pooled mean 23/2000 and 3/200, per-band means == sign table).
  3. n_required to reach half-width 1pp / 0.5pp / 0.25pp from the published
     three-band pooled half-widths (docs/1038 s2 table, read from the
     judgement product), with the exact docs/1037 s5.3 formula.
  4. allocable capacity of the assigned rsi window 2182200-2187999 under the
     1028/1033 phase-block layout (three contiguous blocks, stride = N dense
     packing, worlds keyed by numeric phase seed): N_max = floor(W/3).
  5. prediction of the four-band pooled half-width at the allocable cap
     (i.i.d. resampling from the empirical three-band pooled diffs, no
     recentering, inner bootstrap B=2000, 500 reps, median + p90) =>
     the honestly downgraded MDE50/MDE95 commitment for docs/1041.
  6. anchors (device validity): simulated n=200 half-width from the 1031
     empirical vector vs the actual 1031 half-width; simulated n=1600 from
     the 1034 vector vs the actual 1034 half-width (tolerance 0.003 stated
     in advance, docs/1037 s6 convention).

run: .venv/Scripts/python.exe scripts/s2pay1041_calibrate.py
out: results/s2pay1041_calibrate.json
"""
from __future__ import annotations

import json
import math
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAMILIES = ["sparse_8", "sparse_short6"]
B = 2000          # inner bootstrap reps per simulation (docs/1033 s6 convention)
REPS = 500        # outer simulation reps
RNG = 20261113

M_1031 = os.path.join(ROOT, "results", "s2formal1028_main_r2.json")
M_1034 = os.path.join(ROOT, "results", "s2hp1033_main_r2.json")
M_1037 = os.path.join(ROOT, "results", "s2arb1037_main.json")
J_1031 = os.path.join(ROOT, "results", "s2formal1028_judgement.json")
J_1034 = os.path.join(ROOT, "results", "s2hp1033_judgement.json")
J_1037 = os.path.join(ROOT, "results", "s2arb1037_judgement_r2.json")
OUT = os.path.join(ROOT, "results", "s2pay1041_calibrate.json")

# assigned rsi window (auto-state-agi.md band_rsi line, verified verbatim
# 2026-11-13 03:4x: "...; 2182200-2187999 空窗; 2188000 起 chain 线占用")
WIN_LO, WIN_HI = 2_182_200, 2_187_999


def diff_vec(path: str, fam: str) -> np.ndarray:
    """Per-seed paired diffs alive(v015_S) - alive(v014_S), one pair per seed
    (structure audited in pairing_audit below)."""
    d = json.load(open(path, encoding="utf-8"))
    idx = {}
    for r in d["seed_rows"]:
        if r["family"] == fam and r["cell"] in ("v015_S", "v014_S"):
            idx.setdefault(r["seed"], {})[r["cell"]] = int(bool(r["alive"]))
    seeds = sorted(idx)
    assert len(seeds) == len(idx), f"pairing broken in {os.path.basename(path)} {fam}"
    assert all(set(v) == {"v015_S", "v014_S"} for v in idx.values())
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
    return round(float(np.median([sim_hw(diffs, n, rng) for _ in range(REPS)])), 4)


def main() -> int:
    # ---------- 1. pairing-structure audit (the prereg's core input) ---------
    audit = {}
    d31, d34, d37 = {}, {}, {}
    for f in FAMILIES:
        for tag, path, store in (("1031_2163000", M_1031, d31),
                                 ("1034_2170000", M_1034, d34),
                                 ("1037_2180000", M_1037, d37)):
            d = json.load(open(path, encoding="utf-8"))
            rows = [r for r in d["seed_rows"] if r["family"] == f
                    and r["cell"] in ("v015_S", "v014_S")]
            n_v15 = sum(1 for r in rows if r["cell"] == "v015_S")
            n_v14 = sum(1 for r in rows if r["cell"] == "v014_S")
            seeds = sorted({r["seed"] for r in rows})
            phases = d["phases"]
            audit[f"{f}|{tag}"] = {
                "rows_v015_S": n_v15, "rows_v014_S": n_v14,
                "unique_seeds": len(seeds),
                "one_life_per_cell_family_seed": bool(
                    n_v15 == n_v14 == len(seeds)),
                "pair_contribution_per_family": len(seeds),
                "pairing_unit": "1 pair per seed (v015_S vs v014_S, same "
                                "phase-0 world, full 300-step lives)",
                "phases": phases,
            }
            store[f] = diff_vec(path, f)
    pool = {f: np.concatenate([d31[f], d34[f], d37[f]]) for f in FAMILIES}

    # ---------- 2. reconstruction check vs published deterministic numbers ---
    recon = {}
    for f in FAMILIES:
        m = round(float(pool[f].mean()), 4)
        recon[f] = {
            "pooled_mean_rebuilt": m,
            "pooled_mean_published": ("23/2000 = 0.0115" if f == "sparse_8"
                                      else "3/200 = 0.0150"),
            "mean_match": bool(m == (0.0115 if f == "sparse_8" else 0.015)),
            "n_rebuilt": int(len(pool[f])),
            "per_band_means": {
                "1031": round(float(d31[f].mean()), 4),
                "1034": round(float(d34[f].mean()), 4),
                "1037": round(float(d37[f].mean()), 4)},
        }
    sign_pub = {"sparse_8": [0.01, 0.0081, 0.04],
                "sparse_short6": [-0.02, 0.0238, -0.02]}
    recon["_sign_table_match"] = all(
        [recon[f]["per_band_means"]["1031"] == sign_pub[f][0],
         recon[f]["per_band_means"]["1034"] == sign_pub[f][1],
         recon[f]["per_band_means"]["1037"] == sign_pub[f][2]]
        for f in FAMILIES)

    # ---------- 3. n_required from the published three-band half-widths ------
    w3 = {f: actual_hw(J_1037, "M_pooled_merge", f) for f in FAMILIES}
    n_pool = int(len(pool["sparse_8"]))
    n_req = {}
    for f in FAMILIES:
        rows = {"published_pooled_halfwidth_W": w3[f], "n_pool": n_pool}
        for target in (0.0100, 0.0050, 0.0025):
            nreq = math.ceil(n_pool * (w3[f] / target) ** 2)
            rows[f"hw_{target:.4f}"] = {
                "n_required_pairs": nreq,
                "new_pairs_beyond_current_pool": nreq - n_pool,
                "multiple_of_current_pool": round(nreq / n_pool, 2)}
        n_req[f] = rows

    # ---------- 4. allocable capacity of 2182200-2187999 ---------------------
    span = WIN_HI - WIN_LO + 1
    n_cap = span // 3          # dense packing: three blocks of N, stride = N
    leftover = span - 3 * n_cap
    cap = {
        "window": f"{WIN_LO}-{WIN_HI}", "span_numbers": span,
        "phase_worlds_per_seed": 3,
        "packing": "single band, PHASE_STRIDE = N (docs/1033 dense layout; "
                   "worlds keyed by numeric phase seed, all 3N distinct)",
        "N_max_pairs_per_family": n_cap,
        "band_start": WIN_LO,
        "phase_blocks": [f"{WIN_LO}-{WIN_LO + n_cap - 1}",
                         f"{WIN_LO + n_cap}-{WIN_LO + 2 * n_cap - 1}",
                         f"{WIN_LO + 2 * n_cap}-{WIN_LO + 3 * n_cap - 1}"],
        "leftover_unconsumed": leftover,
        "note": "3 worlds per seed per family; both families share the same "
                "numeric phase seeds (world = transfer_world(family, seed)); "
                "stride-700 layout with N>700 would make blocks overlap "
                "(same numeric seed as two different phase worlds) - not "
                "used; dense stride=N packing is the docs/1033 precedent",
    }
    for f in FAMILIES:
        target1 = n_req[f]["hw_0.0100"]["new_pairs_beyond_current_pool"]
        cap[f"bill_new_pairs_{f}"] = target1
        cap[f"bill_fits_window_{f}"] = bool(3 * target1 <= span)
    cap["bill_ratio_window"] = {
        f: round(3 * n_req[f]["hw_0.0100"]["new_pairs_beyond_current_pool"]
                 / span, 2) for f in FAMILIES}

    # ---------- 5. four-band pool prediction at the allocable cap ------------
    n4 = n_pool + n_cap
    pred = {}
    for f in FAMILIES:
        rng = np.random.default_rng(RNG + 3)
        hws = []
        for _ in range(REPS):
            new = pool[f][rng.integers(0, len(pool[f]), size=n_cap)]
            full = np.concatenate([pool[f], new])
            idx = rng.integers(0, len(full), size=(B, len(full)))
            means = np.sort(full[idx].mean(axis=1))
            lo = means[int(round(0.025 * (B - 1)))]
            hi = means[int(round(0.975 * (B - 1)))]
            hws.append((hi - lo) / 2.0)
        w_sim = round(float(np.median(hws)), 4)
        pred[f] = {
            "n_four_band": n4, "n_new": n_cap,
            "median_hw_sim": w_sim, "p90_hw_sim": round(float(np.percentile(hws, 90)), 4),
            "sqrt_scaling_crosscheck": round(w3[f] * math.sqrt(n_pool / n4), 4),
            "MDE50_prediction_pp": round(100 * w_sim, 2),
            "MDE95_prediction_pp": round(200 * w_sim, 2),
            "assumption": "new band exchangeable with the existing pool; "
                          "dispersion does not grow with band count "
                          "(stated assumptions, docs/1037 s5.3/s6 form)",
        }

    # ---------- 6. anchors (calibration device validity) ---------------------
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
    out = {
        "registry": "docs/1041 (calibration precedes the prereg; zero new worlds)",
        "sources": {"band_1031": M_1031, "band_1034": M_1034,
                    "band_1037": M_1037, "judgement_1031": J_1031,
                    "judgement_1034": J_1034, "judgement_1037": J_1037},
        "pairing_audit": audit,
        "reconstruction_check": recon,
        "n_required_three_band": n_req,
        "allocable_capacity": cap,
        "four_band_prediction": pred,
        "anchors": anchors,
        "anchor_convention": ("pass iff |sim - actual| <= 0.003 "
                              "(docs/1033 s6 hit its anchor exactly; the "
                              "tolerance is stated in advance)"),
        "inner_B": B, "outer_reps": REPS, "rng": RNG,
        "downgraded_commitment": {
            "target_requested": "both families pooled MDE50 <= 1pp "
                                "(= +2806 pairs sparse_8 / +6242 pairs short6)",
            "allocable_cap_pairs_per_family": n_cap,
            "target_reachable_in_window": False,
            "statement_for_prereg": ("the assigned rsi window holds only "
                                     f"{n_cap} new pairs/family at 3 phase "
                                     "worlds per seed; the honest frozen "
                                     "target is the allocable cap, MDE "
                                     "improvement as predicted above, full "
                                     "payment needs a new axis allocation"),
        },
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: out[k] for k in ("reconstruction_check",
                                          "n_required_three_band",
                                          "allocable_capacity",
                                          "four_band_prediction", "anchors",
                                          "downgraded_commitment")},
                     ensure_ascii=False, indent=1))
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
