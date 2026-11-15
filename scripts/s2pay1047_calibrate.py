"""docs/1047 resolution calibration: the sparse_8 residual-bill payment round,
offline.

ZERO new worlds: everything is recomputed/resampled from the already-consumed
seed_rows of docs/1031 (band 2163000, n=200), docs/1034 (band 2170000, n=1600),
docs/1037 (band 2180000, n=200) and docs/1041 (band 2182200, n=1933) - the
docs/1033 s6 / docs/1037 s6 / docs/1041 s6 precedent (calibrate BEFORE the
prereg, offline, no new band).

Outputs (all script-produced, no mental arithmetic):
  1. pairing-structure audit of the four existing bands (1 pair per seed per
     family, verified again, not assumed).
  2. reconstruction check: the four-band pooled diff vectors rebuilt here must
     reproduce the published numbers exactly (pooled mean 107/10000 = 0.0107
     sparse_8 and 2/125 = 0.0160 short6, per-band means == the docs/1042 sign
     table).
  3. n_required check from the published four-band pooled half-widths
     (docs/1042 boundary table: sparse_8 1pp bill 4846 -> residual 913;
     short6 established, bill void) with the docs/1037 s5.3 formula.
  4. allocable capacity of the assigned band_algorithm offset +5300000
     (segments 5300000-5300979 + 5350000-5350079, 1060 numbers) under the
     docs/1041 device geometry: THREE phase worlds per seed per family => the
     coordinator's 913-pair bill needs 2739 numbers > 1060 allocated and is
     NOT reachable; the per-segment affine layout (docs/1043 blind-band
     precedent, strides 326 + 26) gives the allocable cap 352 pairs/family,
     1056 numbers consumed, 4 micro-fragments left unrecycled.
  5. prediction of the five-band pooled half-width at the allocable cap
     (i.i.d. resampling from the empirical four-band pooled diffs, no
     recentering, inner bootstrap B=2000, 500 reps, median + p90) => the
     honestly downgraded MDE50/MDE95 commitment for docs/1047.
  6. anchors (device validity): simulated n=200 half-width from the 1031
     empirical vector vs the actual 1031 half-width; simulated n=1600 from
     the 1034 vector vs the actual 1034 half-width; simulated n=1933 from the
     1041 vector vs the actual 1041 band-local half-width (tolerance 0.003
     stated in advance, docs/1037 s6 convention).

run: .venv/Scripts/python.exe scripts/s2pay1047_calibrate.py
out: results/s2pay1047_calibrate.json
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
M_1041 = os.path.join(ROOT, "results", "s2pay1041_main.json")
J_1031 = os.path.join(ROOT, "results", "s2formal1028_judgement.json")
J_1034 = os.path.join(ROOT, "results", "s2hp1033_judgement.json")
J_1037 = os.path.join(ROOT, "results", "s2arb1037_judgement_r2.json")
J_1041 = os.path.join(ROOT, "results", "s2pay1041_judgement.json")
OUT = os.path.join(ROOT, "results", "s2pay1047_calibrate.json")

# assigned band_algorithm segments (task authorization, verified verbatim
# against the auto-state-agi.md band_algorithm line 2026-11-13 05:1x:
# the +5300000 offset does not appear anywhere in that line or in docs/;
# G1 occupies +5200000; next registered offset after +5100000's note is
# "+5200000 (unverified)" -> +5300000 is free)
SEG_A_LO, SEG_A_HI = 5_300_000, 5_300_979   # 980 numbers
SEG_B_LO, SEG_B_HI = 5_350_000, 5_350_079   # 80 numbers


def diff_vec(path: str, fam: str) -> np.ndarray:
    """Per-seed paired diffs alive(v015_S) - alive(v014_S), one pair per seed."""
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
    band_vecs = {}
    for f in FAMILIES:
        band_vecs[f] = {}
        for tag, path in (("1031_2163000", M_1031), ("1034_2170000", M_1034),
                          ("1037_2180000", M_1037), ("1041_2182200", M_1041)):
            d = json.load(open(path, encoding="utf-8"))
            rows = [r for r in d["seed_rows"] if r["family"] == f
                    and r["cell"] in ("v015_S", "v014_S")]
            n_v15 = sum(1 for r in rows if r["cell"] == "v015_S")
            n_v14 = sum(1 for r in rows if r["cell"] == "v014_S")
            seeds = sorted({r["seed"] for r in rows})
            audit[f"{f}|{tag}"] = {
                "rows_v015_S": n_v15, "rows_v014_S": n_v14,
                "unique_seeds": len(seeds),
                "one_life_per_cell_family_seed": bool(
                    n_v15 == n_v14 == len(seeds)),
                "pair_contribution_per_family": len(seeds),
                "phases": d["phases"],
            }
            band_vecs[f][tag] = diff_vec(path, f)
    pool = {f: np.concatenate([band_vecs[f][t] for t in
                               ("1031_2163000", "1034_2170000", "1037_2180000",
                                "1041_2182200")])
            for f in FAMILIES}

    # ---------- 2. reconstruction check vs published numbers ----------------
    recon = {}
    sign_pub = {"sparse_8": [0.01, 0.0081, 0.04, 0.0098],
                "sparse_short6": [-0.02, 0.0238, -0.02, 0.0171]}
    pub_mean = {"sparse_8": 0.0107, "sparse_short6": 0.016}
    pub_mean_frac = {"sparse_8": "107/10000", "sparse_short6": "2/125"}
    for f in FAMILIES:
        m = round(float(pool[f].mean()), 4)
        recon[f] = {
            "pooled_mean_rebuilt": m,
            "pooled_mean_published": (pub_mean_frac[f] + f" = {pub_mean[f]}"),
            "mean_match": bool(m == pub_mean[f]),
            "n_rebuilt": int(len(pool[f])),
            "per_band_means": {
                "1031": round(float(band_vecs[f]["1031_2163000"].mean()), 4),
                "1034": round(float(band_vecs[f]["1034_2170000"].mean()), 4),
                "1037": round(float(band_vecs[f]["1037_2180000"].mean()), 4),
                "1041": round(float(band_vecs[f]["1041_2182200"].mean()), 4)},
        }
        recon[f]["sign_table_match"] = all(
            recon[f]["per_band_means"][k] == sign_pub[f][i]
            for i, k in enumerate(("1031", "1034", "1037", "1041")))
    recon["_all_match"] = all(recon[f]["mean_match"] and recon[f]["sign_table_match"]
                              for f in FAMILIES)

    # ---------- 3. n_required check vs docs/1042 boundary table -------------
    w4 = {f: actual_hw(J_1041, "M_pooled_merge", f) for f in FAMILIES}
    n_pool = int(len(pool["sparse_8"]))
    n_req = {}
    for f in FAMILIES:
        rows = {"published_pooled_halfwidth_W4": w4[f], "n_pool": n_pool}
        for target in (0.0100, 0.0050, 0.0025):
            nreq = math.ceil(n_pool * (w4[f] / target) ** 2)
            rows[f"hw_{target:.4f}"] = {
                "n_required_pairs": nreq,
                "new_pairs_beyond_current_pool": nreq - n_pool,
                "multiple_of_current_pool": round(nreq / n_pool, 2)}
        n_req[f] = rows
    sparse_bill = n_req["sparse_8"]["hw_0.0100"]["new_pairs_beyond_current_pool"]
    docs1042_residual_913_check = bool(sparse_bill == 913)

    # ---------- 4. allocable capacity of the +5300000 authorization ---------
    span_a = SEG_A_HI - SEG_A_LO + 1
    span_b = SEG_B_HI - SEG_B_LO + 1
    cap_a = span_a // 3          # segment A affine: stride 326
    cap_b = span_b // 3          # segment B affine: stride 26
    n_cap = cap_a + cap_b
    consumed = 3 * n_cap
    frag_a = span_a - 3 * cap_a
    frag_b = span_b - 3 * cap_b
    cap = {
        "authorization": "band_algorithm axis offset +5300000: "
                         "5300000-5300979 + 5350000-5350079 (1060 numbers)",
        "span_numbers": span_a + span_b,
        "phase_worlds_per_seed": 3,
        "packing": "per-segment affine layout (docs/1043 blind-band precedent): "
                   "segment A hosts seeds [0,326) with phase blocks "
                   "5300000-5300325 / 5300326-5300651 / 5300652-5300977; "
                   "segment B hosts seeds [326,352) with phase blocks "
                   "5350000-5350025 / 5350026-5350051 / 5350052-5350077; "
                   "all 3*352 = 1056 numeric phase seeds distinct",
        "segment_A": {"numbers": span_a, "seeds": cap_a,
                      "phase_blocks": [f"{SEG_A_LO}-{SEG_A_LO + cap_a - 1}",
                                       f"{SEG_A_LO + cap_a}-{SEG_A_LO + 2 * cap_a - 1}",
                                       f"{SEG_A_LO + 2 * cap_a}-{SEG_A_LO + 3 * cap_a - 1}"]},
        "segment_B": {"numbers": span_b, "seeds": cap_b,
                      "phase_blocks": [f"{SEG_B_LO}-{SEG_B_LO + cap_b - 1}",
                                       f"{SEG_B_LO + cap_b}-{SEG_B_LO + 2 * cap_b - 1}",
                                       f"{SEG_B_LO + 2 * cap_b}-{SEG_B_LO + 3 * cap_b - 1}"]},
        "N_max_pairs_per_family": n_cap,
        "consumed_numbers": consumed,
        "micro_fragments_unconsumed": [f"{SEG_A_LO + 3 * cap_a}-{SEG_A_HI}",
                                       f"{SEG_B_LO + 3 * cap_b}-{SEG_B_HI}"],
        "coordinator_bill_913_pairs_reachable": False,
        "coordinator_bill_913_needs_numbers": 3 * sparse_bill,
        "coordinator_bill_shortfall_note": (
            f"913 pairs/family at 3 phase worlds per seed need "
            f"{3 * sparse_bill} distinct numbers; the authorization holds "
            f"{span_a + span_b} (1059 usable after fragments) -> the 913-pair "
            "bill is NOT reachable under this allocation. This is device "
            "geometry, not a power choice (docs/1041 s6 sentence form). The "
            "honest frozen commitment is the allocable cap 352 pairs/family."),
    }
    for f in FAMILIES:
        target1 = n_req[f]["hw_0.0100"]["new_pairs_beyond_current_pool"]
        cap[f"bill_new_pairs_{f}"] = target1
        cap[f"bill_fits_authorization_{f}"] = bool(3 * target1 <= consumed)

    # ---------- 5. five-band pool prediction at the allocable cap -----------
    n5 = n_pool + n_cap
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
            "n_five_band": n5, "n_new": n_cap,
            "median_hw_sim": w_sim, "p90_hw_sim": round(float(np.percentile(hws, 90)), 4),
            "sqrt_scaling_crosscheck": round(w4[f] * math.sqrt(n_pool / n5), 4),
            "MDE50_prediction_pp": round(100 * w_sim, 2),
            "MDE95_prediction_pp": round(200 * w_sim, 2),
            "assumption": "new band exchangeable with the existing pool; "
                          "dispersion does not grow with band count "
                          "(stated assumptions, docs/1037 s5.3/s6 form)",
        }

    # ---------- 6. anchors (calibration device validity) ---------------------
    anchors = {}
    for f in FAMILIES:
        a31 = med_hw(band_vecs[f]["1031_2163000"], 200, RNG + 1)
        a34 = med_hw(band_vecs[f]["1034_2170000"], 1600, RNG + 2)
        act31 = actual_hw(J_1031, "P2", f)
        act34 = actual_hw(J_1034, "Q1", f)
        a41 = med_hw(band_vecs[f]["1041_2182200"], 1933, RNG + 4)
        act41 = actual_hw(J_1041, "T_band_local", f)
        anchors[f] = {"sim_n200": a31, "actual_1031": act31,
                      "sim_n1600": a34, "actual_1034": act34,
                      "sim_n1933": a41, "actual_1041_band_local": act41,
                      "anchor_pass": bool(abs(a31 - act31) <= 0.003
                                          and abs(a34 - act34) <= 0.003
                                          and abs(a41 - act41) <= 0.003)}
    out = {
        "registry": "docs/1047 (calibration precedes the prereg; zero new worlds)",
        "sources": {"band_1031": M_1031, "band_1034": M_1034,
                    "band_1037": M_1037, "band_1041": M_1041,
                    "judgement_1031": J_1031, "judgement_1034": J_1034,
                    "judgement_1037": J_1037, "judgement_1041": J_1041},
        "pairing_audit": audit,
        "reconstruction_check": recon,
        "n_required_four_band": n_req,
        "docs1042_residual_bill_913_verified": docs1042_residual_913_check,
        "allocable_capacity": cap,
        "five_band_prediction": pred,
        "anchors": anchors,
        "anchor_convention": ("pass iff |sim - actual| <= 0.003 "
                              "(docs/1033 s6 hit its anchor exactly; the "
                              "tolerance is stated in advance)"),
        "inner_B": B, "outer_reps": REPS, "rng": RNG,
        "downgraded_commitment": {
            "target_requested": ("pay the docs/1042 residual bill: +913 pairs "
                                 "sparse_8, five-band pool 4846 pairs/family, "
                                 "MDE50 <= 1pp (coordinator authorization "
                                 "2026-11-13)"),
            "allocable_cap_pairs_per_family": n_cap,
            "target_reachable_in_authorization": False,
            "statement_for_prereg": (
                "the +5300000 authorization (1060 numbers) holds only 352 new "
                "pairs/family at 3 phase worlds per seed; the honest frozen "
                "target is the allocable cap 352 pairs, five-band pool 4285 "
                "pairs/family, MDE improvement as predicted above; the 913-pair "
                "full payment needs a further axis allocation (owner decision)"),
        },
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: out[k] for k in ("reconstruction_check",
                                          "n_required_four_band",
                                          "docs1042_residual_bill_913_verified",
                                          "allocable_capacity",
                                          "five_band_prediction", "anchors",
                                          "downgraded_commitment")},
                     ensure_ascii=False, indent=1))
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
