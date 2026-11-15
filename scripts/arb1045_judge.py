"""docs/1045 third-arbitration-band gate judge: P0 apparatus / frozen headline
gate (both families D_trig paired CI exclude 0 positive => confirmed_three_bands;
any family CI all-negative => third_band_reversal (reversal outranks undecided,
docs/1032 lesson); no reversal but any family undecided =>
third_band_undecided_<family>) / first-class readouts (trigger rates,
quiet-zone false-fire, Q2 replication, in-band capture rate) / FROZEN
capture-rate cross-band trend rule (docs/1045 s6.5: fluctuation vs declining
trend warning vs above-range excursion; readings only, never a gate) /
three-band pooled D_trig record (descriptive) / S1 mechanism slices.

All threshold comparisons use fractions.Fraction on 4-decimal-rounded CI
endpoints (docs/1021 lesson 3); bootstrap: paired over seeds, B=10000,
numpy.random.default_rng(20261113) (frozen in docs/1045 s1), percentile
convention of docs/1022 s5; resampling generated in fixed 2000-rep chunks
(deterministic; recorded so the convention is reproducible).  The three-band
pooled record uses a FRESH default_rng(20261113) instance and is DESCRIPTIVE
ONLY (docs/1045 s8: never used for establishment).

Capture-rate trend inputs are READ FROM PRODUCTS, not hand-copied:
cap1 = capture_rate_trigger_over_reset in results/multitrig1039_judgement.json
(band 1), cap2 = same in results/blind1043_judgement.json (band 2),
cap3 = recomputed in-band here (band 3).  Frozen rule (docs/1045 s6.5),
per family, band order 1039 -> blind -> arb1045:
  cap3 null                       => capture_rate_not_evaluable
  |cap3 - mean2| < range2         => capture_rate_fluctuation
  elif cap1 > cap2 > cap3 (strict) and cap3 < mean2 - range2
                                  => capture_rate_declining_trend_warning
  else                            => capture_rate_above_range_excursion
Trend words never enter the headline (docs/1045 s6.5/s8).

Verdict words (frozen docs/1045 s1): confirmed_three_bands |
third_band_reversal (forms: single_family_reversed_sparse_8 /
single_family_reversed_sparse_short6 / both_families_reversed) |
third_band_undecided_sparse_8 | third_band_undecided_sparse_short6 |
third_band_undecided_both | apparatus_not_ready |
generator_fails_leak_check | floor_not_evaluable | partial_single_family
(suffix) | underpowered_not_refuted (annotation).

output: results/arb1045_judgement.json
usage: .venv/Scripts/python.exe scripts/arb1045_judge.py --pytest-exit <int>
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from fractions import Fraction

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "results", "arb1045_main.json")
C0 = os.path.join(ROOT, "results", "arb1045_c0.json")
MAIN_1039 = os.path.join(ROOT, "results", "multitrig1039_main.json")
JUDGE_1039 = os.path.join(ROOT, "results", "multitrig1039_judgement.json")
MAIN_1043 = os.path.join(ROOT, "results", "blind1043_main.json")
JUDGE_1043 = os.path.join(ROOT, "results", "blind1043_judgement.json")
OUT = os.path.join(ROOT, "results", "arb1045_judgement.json")

FAMILIES = ["sparse_8", "sparse_short6"]
SEEDS = 352                 # global s in [0,352) (docs/1045 s4)
STEPS_PER_PHASE = 100
BOOT = 10000
CHUNK = 2000
RNG_SEED = 20261113
RESOLUTION = Fraction(1, 25)     # docs/1028 s6 convention, kept for comparability
# prereg-registered predicted 95% CI half-widths (docs/1045 s4; same n=352 as 1043)
PRED_HW95 = {"sparse_8": 0.0414, "sparse_short6": 0.0346}


def boot_ci(diffs: np.ndarray, rng: np.random.Generator) -> dict:
    n = len(diffs)
    means = []
    for _ in range(0, BOOT, CHUNK):
        b = min(CHUNK, BOOT - len(means))
        idx = rng.integers(0, n, size=(b, n))
        means.extend(diffs[idx].mean(axis=1).tolist())
    s = np.sort(np.array(means))
    lo = float(s[int(round(0.025 * (BOOT - 1)))])
    hi = float(s[int(round(0.975 * (BOOT - 1)))])
    lo4, hi4 = round(lo, 4), round(hi, 4)
    blocks = [round(float(diffs[i:i + 8].mean()), 4) for i in range(0, n, 8)]
    mean4 = round(float(diffs.mean()), 4)
    return {"mean": mean4,
            "mean_fraction": str(Fraction(str(mean4))),
            "ci95_float": [lo, hi],
            "ci95": [lo4, hi4],
            "ci95_fraction": [str(Fraction(str(lo4))), str(Fraction(str(hi4)))],
            "ci95_halfwidth": round((hi4 - lo4) / 2.0, 4),
            "n": n,
            "blocks": len(blocks), "block_values": blocks}


def frac(x) -> Fraction:
    return Fraction(str(x))


def gate_word(lo4: float, hi4: float) -> str:
    lo, hi = frac(lo4), frac(hi4)
    if lo > 0:
        return "positive"
    if hi < 0:
        return "negative"
    return "undecided"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pytest-exit", type=int, default=1)
    args = ap.parse_args()
    rng = np.random.default_rng(RNG_SEED)

    main_doc = json.load(open(MAIN, encoding="utf-8"))
    c0 = json.load(open(C0, encoding="utf-8"))
    rows = main_doc["seed_rows"]
    index = {(r["family"], r["global_s"], r["cell"]): r for r in rows}

    # P0.8 oracle faithfulness: computed here, not assumed (docs/1031 s8 lesson)
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import multitrig1039_device as D
    of = D.oracle_faithfulness()

    # ---------------- P0 ----------------
    lc = main_doc["leak_checks"]
    l6 = lc["L6r_trigger_carry"]
    p0_leaks = {k: lc[k] for k in ("L1_schedule_hidden", "L2_mirror_per_switch",
                                   "L3_obs_fields_pinned", "L4_rerun_bit_identical",
                                   "L5_info_keys_clean",
                                   "L7_generator_fidelity")}
    p0_leaks["L6r_digest100_nonfired_identical"] = l6["digest100_nonfired_identical"]
    p0_leaks["L6r_prefix_to_fire_identical"] = l6["prefix_to_fire_identical_bad"] == 0
    p0_leaks["L6r_post_fire_divergence_population"] = bool(
        l6["post_fire_population_ok"])
    leaks_pass = all(p0_leaks.values())
    wiring_pass = (main_doc["wiring"]["blocks_v015_S_total"] > 0
                   and main_doc["wiring"]["blocks_v015t_S_total"] > 0)
    legality_pass = bool(main_doc.get("legality_pass"))
    c0_pass = bool(c0["pass"])
    pytest_pass = args.pytest_exit == 0
    p0 = {"leaks": p0_leaks, "leaks_pass": leaks_pass,
          "oracle_faithful": bool(of["pass"]),
          "oracle_faithfulness": {"checked": of["checked"],
                                  "mismatch_count": len(of["mismatches"])},
          "wiring": main_doc["wiring"], "wiring_pass": wiring_pass,
          "life_legality_pass": legality_pass,
          "C0a_v014_pass": c0["C0a_v014"]["pass"],
          "C0b_v015_pass": c0["C0b_v015"]["pass"],
          "C0c_v011_pass": c0["C0c_v011"]["pass"],
          "C0d_l6d_triple_pass": c0["C0d_l6d_triple"]["pass"],
          "C0e_oracle_faithfulness_pass": c0["C0e_oracle_faithfulness"]["pass"],
          "C0f_pytest_exit": args.pytest_exit, "C0f_pytest_pass": pytest_pass,
          "c0_pass": c0_pass}
    p0_pass = (leaks_pass and wiring_pass and legality_pass and c0_pass
               and pytest_pass and bool(of["pass"]))
    p0_word = None
    if not p0_pass:
        p0_word = ("generator_fails_leak_check" if not leaks_pass
                   else "apparatus_not_ready")

    # ---------------- paired differences ----------------
    def paired_vec(cell_a: str, cell_b: str, field: str):
        out = {}
        for fam in FAMILIES:
            vec = []
            for gs in range(SEEDS):
                ra = index[(fam, gs, cell_a)]
                rb = index[(fam, gs, cell_b)]
                va, vb = ra[field], rb[field]
                if field == "alive":
                    vec.append(int(bool(va)) - int(bool(vb)))
                else:
                    vec.append(float(va) - float(vb))
            out[fam] = np.array(vec, dtype=float)
        return out, f"{cell_a}_minus_{cell_b}"

    def gate(dv: dict, delta_def: str, field: str, with_word: bool = True) -> dict:
        res = {}
        for fam, vec in dv.items():
            b = boot_ci(vec, rng)
            w = gate_word(b["ci95"][0], b["ci95"][1]) if with_word else None
            mean_f = Fraction(str(round(b["mean"], 4)))
            under = bool(w == "undecided" and abs(mean_f) < RESOLUTION) if w else None
            res[fam] = {"delta_definition": delta_def,
                        "field": field, **b, "word": w,
                        "underpowered_not_refuted": under}
        return res

    # ---------------- headline: trigger vs carry (frozen third-band gate) ----
    dv, dd = paired_vec("v015t_S", "v015_S", "alive")
    q1 = gate(dv, dd, "alive")
    q1_meals = gate(paired_vec("v015t_S", "v015_S", "meals_total")[0],
                    paired_vec("v015t_S", "v015_S", "meals_total")[1],
                    "meals_total", with_word=False)
    q1_words = [q1[f]["word"] for f in FAMILIES]

    # ---------------- floor clause (docs/1045 s1, verbatim docs/1043 s1) ------
    summary = main_doc["summary"]
    floor_cells = sorted(k for k, v in summary.items() if v["survival"] <= 0.05)
    floor_hit = bool(floor_cells)
    floor_families = sorted({k.split("|")[1] for k in floor_cells})
    evaluable = [f for f in FAMILIES if f not in floor_families]
    suffix = "_partial_single_family" if floor_hit else ""

    fires_total = main_doc["wiring"]["fires_total"]
    if not p0_pass:
        round_verdict = p0_word
        gates_binding = False
        verdict_form = verdict_modes = None
        note = "P0 failed - no directional reading"
    else:
        gates_binding = True
        judged = {f: q1[f]["word"] for f in evaluable} if evaluable else {}
        if not evaluable:
            round_verdict = "floor_not_evaluable"
            verdict_form = verdict_modes = None
            note = "both families floor-censored (survival <= 1/20)"
        elif all(w == "positive" for w in judged.values()):
            round_verdict = "confirmed_three_bands" + suffix
            verdict_form = verdict_modes = None
            note = ("both families D_trig CI exclude 0 positive on the third "
                    "independent band; two-band verdict docs/1044 "
                    "confirmed_two_bands stands unchanged (hard rule 4)"
                    + (" (floor-censored: judged on evaluable family only)"
                       if suffix else ""))
        elif any(w == "negative" for w in judged.values()):
            # reversal outranks undecided (docs/1032 lesson: direction reversal
            # gets its own word and triggers a mechanism re-audit request)
            round_verdict = "third_band_reversal" + suffix
            reversed_fams = [f for f, w in judged.items() if w == "negative"]
            verdict_form = ("both_families_reversed" if len(reversed_fams) == 2
                            else "single_family_reversed_%s" % reversed_fams[0])
            verdict_modes = {}
            for f, w in judged.items():
                if w == "negative":
                    verdict_modes[f] = "reversed"
                elif w == "undecided":
                    verdict_modes[f] = "undecided"
                else:
                    verdict_modes[f] = "positive"
            note = ("third-band direction reversal on families %s; two-band "
                    "verdict docs/1044 confirmed_two_bands stands unchanged "
                    "(hard rule 4); MECHANISM RE-AUDIT REQUEST filed to "
                    "owner via agentG1_handoff (this round does not perform "
                    "the re-audit); honest reporting, no merging into a "
                    "positive story (docs/1032 precedent)"
                    % json.dumps(reversed_fams))
        else:
            undone = [f for f, w in judged.items() if w == "undecided"]
            round_verdict = {
                1: "third_band_undecided_%s" % undone[0],
                2: "third_band_undecided_both",
            }[len(undone)] + suffix
            verdict_form = None
            verdict_modes = {f: w for f, w in judged.items() if w != "positive"}
            note = ("third band did not establish on families %s (undecided "
                    "mode); two-band verdict docs/1044 confirmed_two_bands "
                    "stands unchanged (hard rule 4); no additional band, no "
                    "threshold change (docs/1029/1032/1043 discipline)"
                    % json.dumps(undone))
            if fires_total == 0:
                note += "; dose_zero_fires form (zero fires on the whole band)"
                verdict_modes = {f: "dose_zero_fires" for f in undone}

    # ---------------- first-class readout: carry vs reset (Q2 replication) ----
    dv, dd = paired_vec("v015r_S", "v015_S", "alive")
    q2 = gate(dv, dd, "alive")
    q2_meals = gate(paired_vec("v015r_S", "v015_S", "meals_total")[0],
                    paired_vec("v015r_S", "v015_S", "meals_total")[1],
                    "meals_total", with_word=False)
    q2_words = [q2[f]["word"] for f in FAMILIES]
    if "negative" in q2_words and "positive" not in q2_words:
        q2_word = "reset_hurts"
    elif "positive" in q2_words and "negative" not in q2_words:
        q2_word = "reset_helps"
    elif "positive" in q2_words and "negative" in q2_words:
        q2_word = "reset_mixed_underdrift"
    else:
        q2_word = "reset_undecided"

    # capture rate recomputed IN-BAND (denominator = this band's D_q2)
    capture = {}
    for fam in FAMILIES:
        den = q2[fam]["mean"]
        capture[fam] = (round(q1[fam]["mean"] / den, 4)
                        if den > 0 and q1[fam]["word"] is not None else None)

    # ---------------- FROZEN capture-rate trend rule (docs/1045 s6.5) --------
    cap1 = json.load(open(JUDGE_1039, encoding="utf-8"))["capture_rate_trigger_over_reset"]
    cap2 = json.load(open(JUDGE_1043, encoding="utf-8"))["capture_rate_trigger_over_reset"]
    trend = {}
    for fam in FAMILIES:
        c1, c2, c3 = cap1[fam], cap2[fam], capture[fam]
        entry = {"cap_band1_1039": c1, "cap_band2_blind": c2, "cap_band3_arb1045": c3,
                 "inputs_source": ("capture_rate_trigger_over_reset fields of "
                                   "results/multitrig1039_judgement.json, "
                                   "results/blind1043_judgement.json; band 3 "
                                   "recomputed in-band"),
                 "delta_definition": ("capture = mean(D_trig)/mean(D_q2) within "
                                      "each band; band order 1039 -> blind -> "
                                      "arb1045")}
        if c3 is None:
            entry["trend_word"] = "capture_rate_not_evaluable"
            entry["note"] = "band-3 capture null (D_q2 <= 0 or no gate word)"
        else:
            mean2 = frac(round((frac(c1) + frac(c2)) / 2, 4))
            range2 = abs(frac(c1) - frac(c2))
            entry["mean_two_bands"] = str(mean2)
            entry["range_two_bands"] = str(range2)
            c3f = frac(c3)
            if abs(c3f - mean2) < range2:
                entry["trend_word"] = "capture_rate_fluctuation"
                entry["note"] = ("|cap3 - two-band mean| < two-band range "
                                 "(docs/1045 s6.5 branch 1); reading only, "
                                 "never a gate")
            elif frac(c1) > frac(c2) > c3f and c3f < mean2 - range2:
                entry["trend_word"] = "capture_rate_declining_trend_warning"
                entry["note"] = ("strictly monotone decreasing over band order "
                                 "and cap3 < two-band mean - two-band range "
                                 "(docs/1045 s6.5 branch 2); WARNING ONLY - "
                                 "recording, never a gate, never an input to "
                                 "the headline")
            else:
                entry["trend_word"] = "capture_rate_above_range_excursion"
                entry["note"] = ("band-3 capture beyond two-band range from the "
                                 "mean without the monotone-decline form "
                                 "(docs/1045 s6.5 branch 3); reading only")
        trend[fam] = entry

    # ---------------- three-band pooled record (DESCRIPTIVE, docs/1045 s6.6) --
    main_1039 = json.load(open(MAIN_1039, encoding="utf-8"))
    idx1039 = {(r["family"], r["seed"], r["cell"]): r for r in main_1039["seed_rows"]}
    main_1043 = json.load(open(MAIN_1043, encoding="utf-8"))
    idx1043 = {(r["family"], r["global_s"], r["cell"]): r for r in main_1043["seed_rows"]}
    pooled = {}
    rng2 = np.random.default_rng(RNG_SEED)   # fresh instance, deterministic
    for fam in FAMILIES:
        v_1039 = [int(bool(idx1039[(fam, s, "v015t_S")]["alive"]))
                  - int(bool(idx1039[(fam, s, "v015_S")]["alive"]))
                  for s in range(400)]
        v_1043 = [int(bool(idx1043[(fam, gs, "v015t_S")]["alive"]))
                  - int(bool(idx1043[(fam, gs, "v015_S")]["alive"]))
                  for gs in range(SEEDS)]
        v_1045 = [int(bool(index[(fam, gs, "v015t_S")]["alive"]))
                  - int(bool(index[(fam, gs, "v015_S")]["alive"]))
                  for gs in range(SEEDS)]
        vec = np.array(v_1039 + v_1043 + v_1045, dtype=float)
        b = boot_ci(vec, rng2)
        pooled[fam] = {"delta_definition": "v015t_S_minus_v015_S_alive_pooled_1039_plus_blind_plus_arb1045",
                       "n_1039": 400, "n_blind": SEEDS, "n_arb1045": SEEDS,
                       "n_total": len(vec),
                       **b,
                       "word_descriptive_only": gate_word(b["ci95"][0], b["ci95"][1]),
                       "note": "additional record only - never used for "
                               "establishment (docs/1045 s6.6/s8)"}

    # ---------------- descriptive: oracle headroom (no gates) ----------------
    q3 = gate(paired_vec("oracle_S", "v015_S", "alive")[0],
              paired_vec("oracle_S", "v015_S", "alive")[1],
              "alive", with_word=False)

    # ---------------- trigger-rate readouts on the third band ---------------
    rates = {}
    for fam in FAMILIES:
        ts = [index[(fam, gs, "v015t_S")] for gs in range(SEEDS)]
        exposed = [r for r in ts if r["steps"] >= STEPS_PER_PHASE + 1]
        fired = [r for r in exposed if r["trig_fired_total"] > 0]
        rates[fam] = {
            "rate_exposed_fraction": str(Fraction(len(fired), len(exposed))),
            "rate_exposed_float": round(len(fired) / len(exposed), 4),
            "n_exposed": len(exposed), "n_fired": len(fired),
            "rate_all_float": round(sum(1 for r in ts if r["trig_fired_total"] > 0)
                                    / len(ts), 4),
        }

    # ---------------- quiet-zone false-fire on the third band T cells --------
    quiet = {}
    for fam in FAMILIES:
        qt = [index[(fam, gs, "v015t_T")] for gs in range(SEEDS)]
        quiet[fam] = {
            "fired_lives": sum(1 for r in qt if r["trig_fired_total"] > 0),
            "fires_total": sum(r["trig_fired_total"] for r in qt),
            "n": len(qt),
            "expected": "0 (reading, not a gate this round; gate <=5/400 passed on the 1039 band)",
        }

    # ---------------- S1 mechanism slices (descriptive) ----------------------
    slices = {}
    for fam in FAMILIES:
        ts = [index[(fam, gs, "v015t_S")] for gs in range(SEEDS)]
        cs = [index[(fam, gs, "v015_S")] for gs in range(SEEDS)]
        fired_rows = [(t, c) for t, c in zip(ts, cs) if t["trig_fired_total"] > 0]
        lags = {}
        phases = {}
        for t, _c in fired_rows:
            f0 = t["first_fire_step"]
            lag = f0 - (f0 // STEPS_PER_PHASE) * STEPS_PER_PHASE
            lags[lag] = lags.get(lag, 0) + 1
            ph = f0 // STEPS_PER_PHASE
            phases[ph] = phases.get(ph, 0) + 1
        fires_per_life = {}
        for t in ts:
            fires_per_life[t["trig_fired_total"]] = \
                fires_per_life.get(t["trig_fired_total"], 0) + 1
        pos = neg = tie = 0
        meal_deltas = []
        for t, c in fired_rows:
            d = int(bool(t["alive"])) - int(bool(c["alive"]))
            if d > 0:
                pos += 1
            elif d < 0:
                neg += 1
            else:
                tie += 1
            meal_deltas.append(t["meals_total"] - c["meals_total"])
        slices[fam] = {
            "fired_lives": len(fired_rows),
            "first_fire_lag_distribution": {str(k): v for k, v in sorted(lags.items())},
            "first_fire_phase_distribution": {str(k): v for k, v in sorted(phases.items())},
            "fires_per_life_distribution": {str(k): v for k, v in sorted(fires_per_life.items())},
            "fired_lives_paired_alive": {"trigger_survives": pos, "carry_survives": neg,
                                          "tie": tie},
            "fired_lives_meal_delta_mean": (round(sum(meal_deltas) / len(meal_deltas), 4)
                                            if meal_deltas else None),
        }

    # ---------------- verdict assembly ----------------
    out = {
        "registry": "docs/1045",
        "bootstrap": {"B": BOOT, "rng": "numpy.random.default_rng(20261113)",
                      "chunking": f"resampling generated in fixed {CHUNK}-rep chunks",
                      "percentile_convention": "docs/1022 s5 (0-based round)",
                      "paired_over": "global_s (same phase-0 world); three-band "
                                     "pooled record uses a fresh default_rng(20261113)"},
        "thresholds": {"resolution": str(RESOLUTION),
                       "predicted_hw95_from_prereg": PRED_HW95,
                       "gate": "both families D_trig CI exclude 0 positive "
                               "=> confirmed_three_bands; any family CI "
                               "all-negative => third_band_reversal (outranks "
                               "undecided); no reversal but any family "
                               "undecided => third_band_undecided_<family>; "
                               "two-band verdict docs/1044 stands unchanged "
                               "(docs/1045 s1)"},
        "pytest_exit": args.pytest_exit,
        "P0": {**p0, "pass": p0_pass, "word": p0_word},
        "StageB_third_band": {**q1, "meals_descriptive": q1_meals,
                              "word": round_verdict, "verdict_form": verdict_form,
                              "verdict_modes": verdict_modes,
                              "note": note, "headline": True,
                              "standing_two_band_verdict": "confirmed_two_bands "
                                                           "(docs/1044, unchanged)"},
        "Q2_replication_readout": {**q2, "meals_descriptive": q2_meals,
                                   "word": q2_word,
                                   "reference_docs1034": {
                                       "sparse_8": [0.225, 0.2, 0.25],
                                       "sparse_short6": [0.1187, 0.0994, 0.1381]},
                                   "reference_docs1040": {
                                       "sparse_8": [0.2275, 0.175, 0.2775],
                                       "sparse_short6": [0.0825, 0.0475, 0.1175]},
                                   "reference_docs1044": {
                                       "sparse_8": [0.2188, 0.1648, 0.2756],
                                       "sparse_short6": [0.108, 0.0682, 0.1506]}},
        "capture_rate_third_band": capture,
        "capture_rate_trend_frozen_rule": trend,
        "pooled_three_bands_descriptive": pooled,
        "trigger_rates_thirdband": rates,
        "quiet_false_fire_thirdband": quiet,
        "oracle_descriptive_no_gate": q3,
        "floor_cells": floor_cells,
        "floor_hit": floor_hit,
        "S1_slices": slices,
        "gates_binding": gates_binding,
        "round_verdict": round_verdict,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print("P0 pass:", p0_pass, "" if p0_pass else f"({p0_word})")
    for fam in FAMILIES:
        e1, e2 = q1[fam], q2[fam]
        print(f"[{fam}] D_trig {e1['mean']:+.4f} CI{e1['ci95']} "
              f"hw={e1['ci95_halfwidth']:.4f} {e1['word']} | "
              f"D_q2 {e2['mean']:+.4f} CI{e2['ci95']} {q2[fam]['word']} | "
              f"capture {capture[fam]}")
        tr = trend[fam]
        print(f"        capture trend: cap1={tr['cap_band1_1039']} "
              f"cap2={tr['cap_band2_blind']} cap3={tr['cap_band3_arb1045']} "
              f"mean2={tr.get('mean_two_bands')} range2={tr.get('range_two_bands')} "
              f"-> {tr['trend_word']}")
        print(f"        pooled(1039+blind+arb1045, {pooled[fam]['n_total']} pairs) "
              f"{pooled[fam]['mean']:+.4f} CI{pooled[fam]['ci95']} "
              f"{pooled[fam]['word_descriptive_only']}")
        print(f"        meals trig {q1_meals[fam]['mean']:+.4f} "
              f"CI{q1_meals[fam]['ci95']} | meals reset "
              f"{q2_meals[fam]['mean']:+.4f} CI{q2_meals[fam]['ci95']}")
    for fam in FAMILIES:
        print(f"rate_exposed[{fam}] {rates[fam]['rate_exposed_fraction']} "
              f"({rates[fam]['n_fired']}/{rates[fam]['n_exposed']}) "
              f"| quiet {quiet[fam]['fired_lives']}/{quiet[fam]['n']}")
    for fam in FAMILIES:
        e = q3[fam]
        print(f"oracle-v015 [{fam}] {e['mean']:+.4f} CI{e['ci95']}")
    print("floor:", floor_cells, "| verdict form:", verdict_form,
          "| modes:", verdict_modes)
    print("round verdict:", round_verdict)
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
