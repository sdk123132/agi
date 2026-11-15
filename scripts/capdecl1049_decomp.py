"""docs/1049 capture-rate decline attribution decomposer (offline, read-only).

Implements the frozen prereg docs/1049 exactly:
- G0 cross-check gate: recomputed D_trig/D_q2 means, judge-style capture
  rates and rate_exposed fractions must match the three band judgement
  products bit-exactly (4-decimal / reduced Fraction) before anything runs.
- G1 identity gate: non-fired lives must contribute exactly 0 alive-difference
  in every band x family block (identity ID1/ID2, docs/1049 s3).
- Exact four-factor decomposition (ID2):
  capture = rate_exposed x exposure_share x fired_benefit / denominator_dq2;
  log-shares sum to the total log decline (exact rational ratios -> float ln).
- Frozen separability bootstrap (docs/1049 s5): B=10000, 2000-rep chunks,
  0-based round percentile, 4-decimal endpoints with Fraction gate;
  per-band frozen seeds band1=20261113, band2=20261114, band3=20261115,
  fresh instance per (factor, band).
- Frozen verdict tree (docs/1049 s6) applied to sparse_8 ONLY; sparse_short6
  runs the identical decomposition as contrast and produces NO verdict word
  (its cross-band form is already frozen as capture_rate_fluctuation).
- Q2 phase/timing slices, Q3 band-difficulty tables, Q4 frozen OLS
  extrapolation (descriptive only, never a prediction).

Outputs (refuse-overwrite):
  results/capdecl1049_decomp.json     decomposition detail + readouts
  results/capdecl1049_judgement.json  gates + separability + verdict
usage: .venv/Scripts/python.exe scripts/capdecl1049_decomp.py
"""
from __future__ import annotations

import json
import math
import os
import sys
from fractions import Fraction

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANDS = [
    ("band1_1039", "results/multitrig1039_main.json",
     "results/multitrig1039_judgement.json", "seed", 400),
    ("band2_blind", "results/blind1043_main.json",
     "results/blind1043_judgement.json", "global_s", 352),
    ("band3_arb1045", "results/arb1045_main.json",
     "results/arb1045_judgement.json", "global_s", 352),
]
OUT_DECOMP = os.path.join(ROOT, "results", "capdecl1049_decomp.json")
OUT_JUDGE = os.path.join(ROOT, "results", "capdecl1049_judgement.json")

FAMILIES = ["sparse_8", "sparse_short6"]
VERDICT_FAMILY = "sparse_8"
MECH_SIDE = ("rate_exposed", "fired_benefit")
WORLD_SIDE = ("exposure_share", "denominator_dq2")
FACTORS = ["rate_exposed", "fired_benefit", "exposure_share", "denominator_dq2"]
STEPS_PER_PHASE = 100
BOOT = 10000
CHUNK = 2000
SEEDS = {1: 20261113, 2: 20261114, 3: 20261115}   # frozen docs/1049 s5
TH_DRIVER = Fraction(3, 5)      # frozen docs/1049 s6
TH_SECOND = Fraction(1, 4)      # frozen docs/1049 s6
TH_IMPURE = Fraction(1, 10)     # frozen docs/1049 s3 (impurity force-stop)
LAG_BINS = [("lag_0_2", 0, 2), ("lag_3_9", 3, 9), ("lag_10_plus", 10, None)]
FROZEN_MIXED_WORDS = {
    "decline_mixed_rate_exposed_fired_benefit",
    "decline_mixed_rate_exposed_exposure_share",
    "decline_mixed_fired_benefit_exposure_share",
}


def r4(x) -> float:
    return round(float(x), 4)


def frac4(x) -> Fraction:
    return Fraction(str(round(float(x), 4)))


def boot_means(arr: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    n = len(arr)
    means = []
    for _ in range(0, BOOT, CHUNK):
        b = min(CHUNK, BOOT - len(means))
        idx = rng.integers(0, n, size=(b, n))
        means.extend(arr[idx].mean(axis=1).tolist())
    return np.array(means)


def pct_ci(draws: np.ndarray):
    s = np.sort(draws)
    lo = float(s[int(round(0.025 * (BOOT - 1)))])
    hi = float(s[int(round(0.975 * (BOOT - 1)))])
    return lo, hi, r4(lo), r4(hi)


def ci_excludes_0(lo4: float, hi4: float) -> bool:
    lo, hi = frac4(lo4), frac4(hi4)
    return bool(lo > 0 or hi < 0)


def load_band(entry):
    name, main_rel, judge_rel, key, n = entry
    main_doc = json.load(open(os.path.join(ROOT, main_rel), encoding="utf-8"))
    judge = json.load(open(os.path.join(ROOT, judge_rel), encoding="utf-8"))
    index = {(r["family"], r[key], r["cell"]): r for r in main_doc["seed_rows"]}
    return {"name": name, "n": n, "index": index, "judge": judge,
            "judge_path": judge_rel, "main_path": main_rel}


def paired(band, fam):
    """Per-life paired records for one band x family (trigger/carry/reset)."""
    n = band["n"]
    lives = []
    for s in range(n):
        idx = band["index"]
        t = idx[(fam, s, "v015t_S")]
        c = idx[(fam, s, "v015_S")]
        rr = idx[(fam, s, "v015r_S")]
        lives.append({
            "s": s,
            "at": int(bool(t["alive"])), "ac": int(bool(c["alive"])),
            "ar": int(bool(rr["alive"])),
            "st": int(t["steps"]), "sc": int(c["steps"]), "sr": int(rr["steps"]),
            "fired": int(t["trig_fired_total"]) > 0,
            "ffs": t.get("first_fire_step"),
        })
    return lives


def factor_table(band, fam, lives):
    n = band["n"]
    S = sum(l["at"] - l["ac"] for l in lives)
    Dq = sum(l["ar"] - l["ac"] for l in lives)
    fired = [l for l in lives if l["fired"]]
    nonfired = [l for l in lives if not l["fired"]]
    exposed = [l for l in lives if l["st"] >= STEPS_PER_PHASE + 1]
    f, e = len(fired), len(exposed)
    S_fired = sum(l["at"] - l["ac"] for l in fired)
    nonfired_sum = sum(l["at"] - l["ac"] for l in nonfired)
    violations = sum(1 for l in nonfired if l["at"] != l["ac"])
    # exact Fractions (docs/1049 s3/s4)
    rate_exposed = Fraction(f, e)
    exposure = Fraction(e, n)
    benefit = Fraction(S_fired, f)
    denom = Fraction(Dq, n)
    rate_all = Fraction(f, n)
    dt = Fraction(S, n)
    cap_exact = Fraction(S, Dq) if Dq > 0 else None
    # judge-style capture (arb1045_judge.py verbatim convention)
    dt4, dq4 = r4(dt), r4(denom)
    cap_style = r4(dt4 / dq4) if dq4 > 0 else None
    return {
        "counts": {"n": n, "n_fired": f, "n_exposed": e,
                   "n_nonfired": len(nonfired), "S": S, "Dq": Dq,
                   "S_fired": S_fired, "nonfired_sum": nonfired_sum,
                   "nonfired_alive_violations": violations},
        "rate_exposed": {"fraction": str(rate_exposed), "float": r4(rate_exposed)},
        "exposure_share": {"fraction": str(exposure), "float": r4(exposure)},
        "fired_benefit": {"fraction": str(benefit), "float": r4(benefit)},
        "denominator_dq2": {"fraction": str(denom), "float": dq4},
        "rate_all": {"fraction": str(rate_all), "float": r4(rate_all)},
        "D_trig": {"fraction": str(dt), "float4": dt4},
        "D_q2": {"fraction": str(denom), "float4": dq4},
        "cap_exact": (str(cap_exact) if cap_exact is not None else None),
        "cap_exact_float": (r4(cap_exact) if cap_exact is not None else None),
        "cap_judge_style": cap_style,
        "nonfired_contribution": str(Fraction(nonfired_sum, n)),
    }


def log_shares(ft, fam, b1, b2=None):
    """Log-shares over band1->band3 (primary) or segments (b2 given = endpoint).

    Exact rational ratios -> float ln (docs/1049 s4). Returns dict with
    L_total, per-factor L_f/s_f, residual, plus the 4-decimal-cap variant of
    L_total for the prereg disclosure clause.
    """
    lo_band, hi_band = ft[b1][fam], ft[b2 if b2 else 3][fam]
    cap_lo = Fraction(lo_band["cap_exact"])
    cap_hi = Fraction(hi_band["cap_exact"])
    L_total = math.log(float(cap_lo / cap_hi))
    L = {}
    for fkey, flo, fhi in (
        ("rate_exposed", "rate_exposed", "rate_exposed"),
        ("exposure_share", "exposure_share", "exposure_share"),
        ("fired_benefit", "fired_benefit", "fired_benefit"),
        ("denominator_dq2", "denominator_dq2", "denominator_dq2"),
    ):
        num = Fraction(lo_band[flo]["fraction"])
        if fkey == "denominator_dq2":
            ratio = Fraction(hi_band[fhi]["fraction"]) / num
        else:
            ratio = num / Fraction(hi_band[fhi]["fraction"])
        L[fkey] = math.log(float(ratio))
    s_resid = 1.0 - sum(L.values()) / L_total
    shares = {k: v / L_total for k, v in L.items()}
    cap_lo4 = frac4(lo_band["cap_judge_style"])
    cap_hi4 = frac4(hi_band["cap_judge_style"])
    L_total_4dec = math.log(float(cap_lo4 / cap_hi4))
    shares_4dec = {k: v / L_total_4dec for k, v in L.items()}
    max_diff = max(abs(shares[k] - shares_4dec[k]) for k in FACTORS)
    return {
        "band_pair": [b1, b2 if b2 else 3],
        "L_total": L_total, "L_total_4dec_variant": L_total_4dec,
        "L_f": {k: L[k] for k in FACTORS},
        "s_f": {k: shares[k] for k in FACTORS},
        "s_resid": s_resid,
        "M_mechanism_side": shares["rate_exposed"] + shares["fired_benefit"],
        "H_world_side": shares["exposure_share"] + shares["denominator_dq2"],
        "disclosure_4dec_variant_max_share_diff": max_diff,
        "ratios_exact": {
            "cap_ratio": str(cap_lo / cap_hi),
            **{k: (str(Fraction(lo_band[k]["fraction"]) /
                    Fraction(hi_band[k]["fraction"]))
                   if k != "denominator_dq2" else
                   str(Fraction(hi_band[k]["fraction"]) /
                       Fraction(lo_band[k]["fraction"])))
               for k in FACTORS},
        },
    }


def separability(all_lives, fam):
    """Frozen docs/1049 s5 bootstrap; fresh default_rng(SEEDS[b]) per factor."""
    out = {}
    specs = {}
    for bidx in (1, 2, 3):
        lives = all_lives[bidx][fam]
        fired = [l for l in lives if l["fired"]]
        exposed = [l for l in lives if l["st"] >= STEPS_PER_PHASE + 1]
        specs.setdefault("fired_benefit", {})[bidx] = \
            [l["at"] - l["ac"] for l in fired]
        specs.setdefault("rate_exposed", {})[bidx] = \
            [1 if l["fired"] else 0 for l in exposed]
        specs.setdefault("exposure_share", {})[bidx] = \
            [1 if l["st"] >= STEPS_PER_PHASE + 1 else 0 for l in lives]
        specs.setdefault("denominator_dq2", {})[bidx] = \
            [l["ar"] - l["ac"] for l in lives]
    for fkey in FACTORS:
        draws = {}
        for bidx in (1, 2, 3):
            rng = np.random.default_rng(SEEDS[bidx])
            draws[bidx] = boot_means(np.array(specs[fkey][bidx], dtype=float),
                                     rng)
        diff = draws[1] - draws[3]
        lo, hi, lo4, hi4 = pct_ci(diff)
        out[fkey] = {
            "band_values_float": {
                "band1": r4(specs[fkey][1] and float(np.mean(specs[fkey][1]))),
                "band3": r4(float(np.mean(specs[fkey][3]))),
            },
            "diff_mean_band1_minus_band3": r4(float(np.mean(diff))),
            "ci95": [lo4, hi4],
            "ci95_float": [lo, hi],
            "real_movement": ci_excludes_0(lo4, hi4),
            "rng_seed_band1": SEEDS[1], "rng_seed_band3": SEEDS[3],
        }
    return out


def q2_slices(all_lives, fam):
    out = {}
    for bidx in (1, 2, 3):
        lives = all_lives[bidx][fam]
        fired = [l for l in lives if l["fired"]]
        bands = {"n_fired": len(fired)}
        for ph in (1, 2):
            grp = [l for l in fired
                   if l["ffs"] is not None and (l["ffs"] // STEPS_PER_PHASE) == ph]
            if grp:
                d = sum(l["at"] - l["ac"] for l in grp)
                bands["phase_%d" % ph] = {
                    "n": len(grp),
                    "benefit_fraction": str(Fraction(d, len(grp))),
                    "benefit_float": r4(Fraction(d, len(grp))),
                    "pos_neg_tie": [
                        sum(1 for l in grp if l["at"] - l["ac"] > 0),
                        sum(1 for l in grp if l["at"] - l["ac"] < 0),
                        sum(1 for l in grp if l["at"] == l["ac"])]
                }
            else:
                bands["phase_%d" % ph] = {"n": 0, "benefit": None}
        early = [l for l in fired if l["ffs"] is not None and l["ffs"] <= 100]
        bands["early_fire_le100"] = {"n": len(early)}
        for bname, lo, hi in LAG_BINS:
            grp = [l for l in fired
                   if l["ffs"] is not None and l["ffs"] > STEPS_PER_PHASE
                   and lo <= (l["ffs"] - (l["ffs"] // STEPS_PER_PHASE)
                              * STEPS_PER_PHASE)
                   and (hi is None or (l["ffs"] - (l["ffs"] // STEPS_PER_PHASE)
                                       * STEPS_PER_PHASE) <= hi)]
            if grp:
                d = sum(l["at"] - l["ac"] for l in grp)
                bands[bname] = {"n": len(grp),
                                "benefit_fraction": str(Fraction(d, len(grp))),
                                "benefit_float": r4(Fraction(d, len(grp)))}
            else:
                bands[bname] = {"n": 0, "benefit": None}
        out["band%d" % bidx] = bands
    # band1 -> band3 deltas per phase (descriptive localization)
    deltas = {}
    for ph in (1, 2):
        k = "phase_%d" % ph
        b1, b3 = out["band1"].get(k), out["band3"].get(k)
        if (b1 and b3 and b1.get("n") and b3.get("n")):
            d = (Fraction(b1["benefit_fraction"])
                 - Fraction(b3["benefit_fraction"]))
            deltas[k] = {"delta_band1_minus_band3": str(d),
                         "float": r4(d)}
    for bname, _lo, _hi in LAG_BINS:
        b1, b3 = out["band1"].get(bname), out["band3"].get(bname)
        if (b1 and b3 and b1.get("n") and b3.get("n")
                and b1.get("benefit_fraction") and b3.get("benefit_fraction")):
            d = (Fraction(b1["benefit_fraction"])
                 - Fraction(b3["benefit_fraction"]))
            deltas[bname] = {"delta_band1_minus_band3": str(d), "float": r4(d)}
    out["delta_band1_to_band3"] = deltas
    return out


def q3_difficulty(band_docs, fam):
    out = {}
    cells = ["v015_S", "v015r_S", "v015_T"]
    per_band = {}
    for bidx in (1, 2, 3):
        band = band_docs[bidx]
        n = band["n"]
        cellstats = {}
        for cell in cells:
            rows = [band["index"][(fam, s, cell)] for s in range(n)]
            p101 = Fraction(sum(1 for r in rows if int(r["steps"]) >= 101), n)
            p201 = Fraction(sum(1 for r in rows if int(r["steps"]) >= 201), n)
            p300 = Fraction(sum(1 for r in rows if int(bool(r["alive"]))), n)
            mp = [0, 0, 0]
            for r in rows:
                for ph in range(3):
                    mp[ph] += int(r["meals_per_phase"][ph])
            cellstats[cell] = {
                "p_steps_ge_101": {"fraction": str(p101), "float": r4(p101)},
                "p_steps_ge_201": {"fraction": str(p201), "float": r4(p201)},
                "p_alive_300": {"fraction": str(p300), "float": r4(p300)},
                "meals_per_phase_mean": [r4(Fraction(m, n)) for m in mp],
            }
        dq_b = {}
        for bnd, k in (("p_steps_ge_101", "d101"), ("p_steps_ge_201", "d201"),
                       ("p_alive_300", "d300")):
            d = (Fraction(cellstats["v015r_S"][bnd]["fraction"])
                 - Fraction(cellstats["v015_S"][bnd]["fraction"]))
            dq_b[k] = {"fraction": str(d), "float": r4(d)}
        ct_b = {}
        for bnd, k in (("p_steps_ge_201", "d201"), ("p_alive_300", "d300")):
            d = (Fraction(cellstats["v015_S"][bnd]["fraction"])
                 - Fraction(cellstats["v015_T"][bnd]["fraction"]))
            ct_b[k] = {"fraction": str(d), "float": r4(d)}
        ne_carry = sum(1 for s in range(n)
                       if int(band["index"][(fam, s, "v015_S")]["steps"]) >= 101)
        ne_trig = sum(1 for s in range(n)
                      if int(band["index"][(fam, s, "v015t_S")]["steps"]) >= 101)
        per_band["band%d" % bidx] = {
            "cells": cellstats,
            "dq2_boundary_diffs_reset_minus_carry": dq_b,
            "carry_minus_T_boundary_diffs": ct_b,
            "exposure_invariance_carry_vs_trigger": {
                "n_exposed_carry": ne_carry, "n_exposed_trigger": ne_trig,
                "equal": ne_carry == ne_trig},
        }
    out["per_band"] = per_band
    return out


def q4_extrapolation(ft, fam="sparse_8"):
    """Frozen docs/1049 s9: OLS on 3 points, zero crossing. Descriptive."""
    def ols_zero(ys):
        slope = (ys[2] - ys[0]) / 2.0
        ybar = sum(ys) / 3.0
        intercept = ybar - slope * 2.0
        if slope >= 0:
            return {"slope": r4(slope), "intercept": r4(intercept),
                    "zero_at_band": None, "note": "slope >= 0, no crossing"}
        t0 = -intercept / slope
        return {"slope": r4(slope), "intercept": r4(intercept),
                "zero_at_band": r4(t0), "zero_at_band_ceil": math.ceil(t0)}
    ys = [ft[b][fam]["D_trig"]["float4"] for b in (1, 2, 3)]
    caps = [ft[b][fam]["cap_judge_style"] for b in (1, 2, 3)]
    return {
        "family": fam,
        "D_trig_points": ys, "D_trig_fit": ols_zero(ys),
        "capture_points": caps, "capture_fit": ols_zero(caps),
        "disclaimer": ("frozen docs/1049 s9: three-point linear extrapolation, "
                       "descriptive ONLY, not a prediction, validity not "
                       "guaranteed; three bands are exchangeable seed blocks "
                       "with no mechanism forcing linearity; never an input "
                       "to adoption decisions"),
    }


def verdict_tree(shares_primary, sep, ft, identity_ok_band13):
    """Frozen docs/1049 s6 tree, sparse_8 only. Returns (word, trace)."""
    trace = {"thresholds": {"driver": str(TH_DRIVER), "second": str(TH_SECOND),
                            "impure_force": str(TH_IMPURE)},
             "side_mapping": {"mechanism": list(MECH_SIDE),
                              "world": list(WORLD_SIDE)}}
    # degenerate clause
    for b in (1, 3):
        ben = Fraction(ft[b][VERDICT_FAMILY]["fired_benefit"]["fraction"])
        dq = Fraction(ft[b][VERDICT_FAMILY]["denominator_dq2"]["fraction"])
        if ben <= 0 or dq <= 0:
            return "decomposition_underpowered", {
                **trace, "branch": "degenerate",
                "reason": "band %d fired_benefit<=0 or denominator_dq2<=0" % b}
    # impurity force-stop (docs/1049 s3/G1)
    for b in (1, 3):
        nfc = Fraction(ft[b][VERDICT_FAMILY]["nonfired_contribution"])
        if abs(nfc) > TH_IMPURE:
            return "decomposition_underpowered", {
                **trace, "branch": "impure",
                "reason": "band %d nonfired contribution %s exceeds 1/10"
                          % (b, nfc)}
    s = shares_primary["s_f"]
    pos = {k: v for k, v in s.items() if v > 0}
    order = {k: i for i, k in enumerate(FACTORS)}
    driver = max(pos, key=lambda k: (pos[k], -order[k]))
    trace["driver"] = driver
    trace["s_f"] = {k: r4(v) for k, v in s.items()}
    trace["driver_share"] = r4(s[driver])
    driver_real = sep[driver]["real_movement"]
    trace["driver_real_movement"] = driver_real
    trace["driver_ci95"] = sep[driver]["ci95"]
    if not driver_real:
        ws_real = [k for k in WORLD_SIDE
                   if s[k] >= float(TH_SECOND) and sep[k]["real_movement"]]
        trace["world_side_positive_real"] = ws_real
        if ws_real:
            trace["branch"] = "driver_not_real_world_side_real"
            return "decline_is_band_heterogeneity", trace
        trace["branch"] = "driver_not_real_no_world_side"
        return "decomposition_underpowered", {
            **trace,
            "reason": ("driver movement CI contains 0 and no world-side "
                       "factor with share >= 1/4 moves real; strict monotone "
                       "ordering over three exchangeable blocks has prior "
                       "probability 1/6 under luck alone (docs/1049 s3 note)")}
    others = {k: v for k, v in pos.items() if k != driver}
    second = (max(others, key=lambda k: (others[k], -order[k]))
              if others else None)
    trace["second"] = second
    trace["second_share"] = r4(s[second]) if second else None
    trace["second_ci95"] = sep[second]["ci95"] if second else None
    if s[driver] >= float(TH_DRIVER) and (
            second is None or s[second] < float(TH_SECOND)):
        if driver in MECH_SIDE:
            trace["branch"] = "single_mechanism_driver"
            return "decline_driven_by_%s" % driver, trace
        trace["branch"] = "single_world_driver"
        return "decline_is_band_heterogeneity", trace
    if (s[driver] >= float(TH_SECOND) and second is not None
            and s[second] >= float(TH_SECOND)):
        word = "decline_mixed_%s_%s" % (driver, second)
        if word in FROZEN_MIXED_WORDS:
            trace["branch"] = "mixed"
            return word, trace
        trace["branch"] = "mixed_out_of_frozen_word_list"
        return "decomposition_underpowered", {
            **trace, "reason": "mixed pair %s not in frozen word list" % word}
    trace["branch"] = "diffuse_fallback"
    return "decomposition_underpowered", trace


def main() -> int:
    for p in (OUT_DECOMP, OUT_JUDGE):
        if os.path.exists(p):
            print("REFUSE-OVERWRITE: %s exists" % p)
            return 1
    band_docs = {i + 1: load_band(e) for i, e in enumerate(BANDS)}
    judge_key = {"band1_1039": "StageB", "band2_blind": "StageB_blind",
                 "band3_arb1045": "StageB_third_band"}
    rates_key = {"band1_1039": "trigger_rates_stageB",
                 "band2_blind": "trigger_rates_blindband",
                 "band3_arb1045": "trigger_rates_thirdband"}
    cap_key = {"band1_1039": "capture_rate_trigger_over_reset",
               "band2_blind": "capture_rate_trigger_over_reset",
               "band3_arb1045": "capture_rate_third_band"}

    all_lives = {b: {fam: paired(band_docs[b], fam) for fam in FAMILIES}
                 for b in (1, 2, 3)}
    ft = {b: {fam: factor_table(band_docs[b], fam, all_lives[b][fam])
              for fam in FAMILIES} for b in (1, 2, 3)}

    # ---------------- G0 cross-check gate (docs/1049 s1) ----------------
    g0 = {"per_band_family": {}, "pass": True}
    for b in (1, 2, 3):
        name = band_docs[b]["name"]
        j = band_docs[b]["judge"]
        for fam in FAMILIES:
            checks = {}
            checks["D_trig_mean4"] = (
                ft[b][fam]["D_trig"]["float4"] == j[judge_key[name]][fam]["mean"])
            checks["D_q2_mean4"] = (
                ft[b][fam]["D_q2"]["float4"]
                == j["Q2_replication_readout"][fam]["mean"])
            checks["cap_judge_style"] = (
                ft[b][fam]["cap_judge_style"] == j[cap_key[name]][fam])
            jr = j[rates_key[name]][fam]
            checks["rate_exposed_fraction"] = (
                Fraction(ft[b][fam]["rate_exposed"]["fraction"])
                == Fraction(jr["rate_exposed_fraction"]))
            checks["rate_exposed_float"] = (
                ft[b][fam]["rate_exposed"]["float"] == jr["rate_exposed_float"])
            checks["n_fired"] = (
                ft[b][fam]["counts"]["n_fired"] == jr["n_fired"])
            checks["n_exposed"] = (
                ft[b][fam]["counts"]["n_exposed"] == jr["n_exposed"])
            ok = all(checks.values())
            g0["per_band_family"]["%s|%s" % (name, fam)] = {
                "checks": checks, "pass": ok}
            g0["pass"] = g0["pass"] and ok

    # ---------------- G1 identity gate (docs/1049 s3) ----------------
    g1 = {"per_band_family": {}, "pass": True}
    for b in (1, 2, 3):
        for fam in FAMILIES:
            cnt = ft[b][fam]["counts"]
            ok = cnt["nonfired_alive_violations"] == 0
            g1["per_band_family"]["band%d|%s" % (b, fam)] = {
                "violations": cnt["nonfired_alive_violations"],
                "n_nonfired": cnt["n_nonfired"],
                "nonfired_contribution":
                    ft[b][fam]["nonfired_contribution"],
                "identity_Dtrig_equals_rate_all_times_benefit": (
                    Fraction(ft[b][fam]["rate_all"]["fraction"])
                    * Fraction(ft[b][fam]["fired_benefit"]["fraction"])
                    == Fraction(ft[b][fam]["D_trig"]["fraction"])),
                "pass": ok}
            g1["pass"] = g1["pass"] and ok

    if not (g0["pass"] and g1["pass"]):
        out = {"gates": {"G0_crosscheck": g0, "G1_identity": g1},
               "verdict": None,
               "note": ("G0/G1 gate failure - STOP, no verdict word "
                        "(docs/1049 s1/s3: apparatus error, audit required)")}
        with open(OUT_JUDGE, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        with open(OUT_DECOMP, "w", encoding="utf-8") as f:
            json.dump({"factor_tables": ft}, f, ensure_ascii=False, indent=1)
        print("G0 pass:", g0["pass"], "| G1 pass:", g1["pass"])
        print("STOP - audit required, no verdict word")
        return 1

    # ---------------- shares (exact; primary band1->band3) ----------------
    shares = {}
    for fam in FAMILIES:
        shares[fam] = {
            "primary_band1_to_band3": log_shares(ft, fam, 1),
            "segment_band1_to_band2": log_shares(ft, fam, 1, 2),
            "segment_band2_to_band3": log_shares(ft, fam, 2, 3),
        }

    # ---------------- separability (frozen seeds) ----------------
    sep = {fam: separability(all_lives, fam) for fam in FAMILIES}

    # ---------------- verdict (sparse_8 only) ----------------
    word, trace = verdict_tree(shares[VERDICT_FAMILY]["primary_band1_to_band3"],
                               sep[VERDICT_FAMILY], ft, True)
    note = {
        "decline_is_band_heterogeneity":
            "world-side factor movement real and >= 1/4 share drives the "
            "decline (band difficulty pollution dominates)",
        "decomposition_underpowered":
            "driver movement not separable from 0 at current per_life "
            "granularity and no world-side factor with share >= 1/4 moves "
            "real; the strictly monotone ordering over three exchangeable "
            "seed blocks has prior probability 1/6 under luck alone; the "
            "capture_rate_declining_trend_warning (docs/1046 s5) stays "
            "exactly as recorded, neither strengthened nor falsified",
    }.get(word, "attribution per frozen tree (see trace)")
    verdict = {
        "family": VERDICT_FAMILY, "word": word, "trace": trace, "note": note,
        "prereg": "docs/1049 s6 (frozen tree; thresholds Fraction 3/5, 1/4)",
        "contrast_short6_no_verdict_reason":
            "short6 cross-band form already frozen as capture_rate_fluctuation "
            "(docs/1045 s6.5); identical decomposition run as contrast only",
    }

    # ---------------- judgement assembly ----------------
    judgement = {
        "registry": "docs/1049",
        "round_type": "offline attribution (zero new worlds, zero bands)",
        "inputs": {b: band_docs[b]["judge_path"] for b in (1, 2, 3)},
        "gates": {"G0_crosscheck": g0, "G1_identity": g1},
        "factor_tables": ft,
        "shares": shares,
        "separability": sep,
        "verdict": verdict,
        "bootstrap_record": {
            "B": BOOT, "chunk": CHUNK,
            "rng": "numpy.random.default_rng; fresh instance per (factor, "
                   "band) with frozen seeds 20261113/20261114/20261115",
            "percentile": "docs/1022 s5 0-based round",
            "gate": "4-decimal endpoints with Fraction sign test"},
        "trend_inputs_echo": {
            "cap_band1_from_judge":
                band_docs[1]["judge"]["capture_rate_trigger_over_reset"],
            "cap_band2_from_judge":
                band_docs[2]["judge"]["capture_rate_trigger_over_reset"],
            "cap_band3_from_judge":
                band_docs[3]["judge"]["capture_rate_third_band"],
        },
    }
    with open(OUT_JUDGE, "w", encoding="utf-8") as f:
        json.dump(judgement, f, ensure_ascii=False, indent=1)

    # ---------------- decomposition detail ----------------
    decomp = {
        "registry": "docs/1049",
        "factor_tables": ft,
        "shares": shares,
        "q2_phase_timing": {fam: q2_slices(all_lives, fam) for fam in FAMILIES},
        "q3_band_difficulty": {fam: q3_difficulty(band_docs, fam)
                               for fam in FAMILIES},
        "q4_extrapolation": q4_extrapolation(ft),
    }
    with open(OUT_DECOMP, "w", encoding="utf-8") as f:
        json.dump(decomp, f, ensure_ascii=False, indent=1)

    # ---------------- console summary ----------------
    for fam in FAMILIES:
        print("== %s" % fam)
        for b in (1, 2, 3):
            t = ft[b][fam]
            print("  band%d: rate_exp=%.4f exposure=%.4f benefit=%.4f "
                  "denom=%.4f | D_trig=%.4f D_q2=%.4f cap=%.4f "
                  "(fired %d/%d, nonfired viol %d)"
                  % (b, t["rate_exposed"]["float"],
                     t["exposure_share"]["float"],
                     t["fired_benefit"]["float"],
                     t["denominator_dq2"]["float"],
                     t["D_trig"]["float4"], t["D_q2"]["float4"],
                     t["cap_judge_style"], t["counts"]["n_fired"],
                     t["counts"]["n_exposed"],
                     t["counts"]["nonfired_alive_violations"]))
        sp = shares[fam]["primary_band1_to_band3"]
        print("  shares b1->b3: %s | resid %.2e | M=%.4f H=%.4f"
              % (" ".join("%s=%.4f" % (k, sp["s_f"][k]) for k in FACTORS),
                 sp["s_resid"], sp["M_mechanism_side"], sp["H_world_side"]))
        for k in FACTORS:
            e = sep[fam][k]
            print("    sep %-16s b1=%.4f b3=%.4f diff=%+.4f CI%s real=%s"
                  % (k, e["band_values_float"]["band1"],
                     e["band_values_float"]["band3"],
                     e["diff_mean_band1_minus_band3"], e["ci95"],
                     e["real_movement"]))
    print("G0 pass:", g0["pass"], "| G1 pass:", g1["pass"])
    print("verdict [%s]: %s" % (VERDICT_FAMILY, word))
    print("trace:", json.dumps({k: v for k, v in trace.items()
                                if k in ("driver", "driver_share",
                                         "driver_real_movement", "driver_ci95",
                                         "second", "second_share", "branch")},
                               ensure_ascii=False))
    q4 = decomp["q4_extrapolation"]
    print("Q4 D_trig fit: slope %.4f intercept %.4f zero at band %.2f "
          "(ceil %d)" % (q4["D_trig_fit"]["slope"],
                         q4["D_trig_fit"]["intercept"],
                         q4["D_trig_fit"]["zero_at_band"],
                         q4["D_trig_fit"]["zero_at_band_ceil"]))
    print("saved ->", os.path.relpath(OUT_DECOMP, ROOT), "&",
          os.path.relpath(OUT_JUDGE, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
