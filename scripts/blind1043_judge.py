"""docs/1043 blind-band gate judge: P0 apparatus / frozen headline gate
(two families D_trig paired CI exclude 0 positive => confirmed_two_bands;
any family not positive => confirmation_collapsed with honest collapse form)
/ first-class readouts (trigger rates, quiet-zone false-fire, Q2 replication,
capture rate, A/B channel attribution) / pooled two-band record (descriptive)
/ S1 mechanism slices (trigger timing distribution, fired-lives in-life
pairing).

All threshold comparisons use fractions.Fraction on 4-decimal-rounded CI
endpoints (docs/1021 lesson 3); bootstrap: paired over seeds, B=10000,
numpy.random.default_rng(20261113) (frozen in docs/1043 s1 per the task
brief), percentile convention of docs/1022 s5; resampling generated in fixed
2000-rep chunks (deterministic; recorded so the convention is reproducible).
The pooled two-band record uses a FRESH default_rng(20261113) instance and is
DESCRIPTIVE ONLY (docs/1043 s8: never used for establishment).

Verdict words (frozen docs/1043 s7): confirmed_two_bands |
confirmation_collapsed (forms: both_families_collapse / single_family_collapse;
failure modes: undecided / reversed / dose_zero_fires) | apparatus_not_ready |
generator_fails_leak_check | floor_not_evaluable | partial_single_family
(suffix) | underpowered_not_refuted (annotation).

output: results/blind1043_judgement.json
usage: .venv/Scripts/python.exe scripts/blind1043_judge.py --pytest-exit <int>
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from fractions import Fraction

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "results", "blind1043_main.json")
C0 = os.path.join(ROOT, "results", "blind1043_c0.json")
MAIN_1039 = os.path.join(ROOT, "results", "multitrig1039_main.json")
OUT = os.path.join(ROOT, "results", "blind1043_judgement.json")

FAMILIES = ["sparse_8", "sparse_short6"]
SEEDS = 352                 # global s in [0,352) (docs/1043 s4)
STEPS_PER_PHASE = 100
BOOT = 10000
CHUNK = 2000
RNG_SEED = 20261113
RESOLUTION = Fraction(1, 25)     # docs/1028 s6 convention, kept for comparability
# prereg-registered predicted 95% CI half-widths (docs/1043 s4, honest downgrade)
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

    # ---------------- headline: trigger vs carry (frozen blind-band gate) ----
    dv, dd = paired_vec("v015t_S", "v015_S", "alive")
    q1 = gate(dv, dd, "alive")
    q1_meals = gate(paired_vec("v015t_S", "v015_S", "meals_total")[0],
                    paired_vec("v015t_S", "v015_S", "meals_total")[1],
                    "meals_total", with_word=False)
    q1_words = [q1[f]["word"] for f in FAMILIES]

    # ---------------- floor clause (docs/1043 s1, verbatim docs/1039 s8) ------
    summary = main_doc["summary"]
    floor_cells = sorted(k for k, v in summary.items() if v["survival"] <= 0.05)
    floor_hit = bool(floor_cells)
    floor_families = sorted({k.split("|")[1] for k in floor_cells})
    evaluable = [f for f in FAMILIES if f not in floor_families]
    suffix = "_partial_single_family" if floor_hit else ""

    if not p0_pass:
        round_verdict = p0_word
        gates_binding = False
        collapse_form = collapse_modes = None
        note = "P0 failed - no directional reading"
    else:
        gates_binding = True
        judged = {f: q1[f]["word"] for f in evaluable} if evaluable else {}
        fires_total = main_doc["wiring"]["fires_total"]
        if not evaluable:
            round_verdict = "floor_not_evaluable"
            collapse_form = collapse_modes = None
            note = "both families floor-censored (survival <= 1/20)"
        elif all(w == "positive" for w in judged.values()):
            round_verdict = "confirmed_two_bands" + suffix
            collapse_form = collapse_modes = None
            note = ("both families D_trig CI exclude 0 positive" + 
                    (" (floor-censored: judged on evaluable family only)"
                     if suffix else ""))
        else:
            round_verdict = "confirmation_collapsed" + suffix
            n_pos = sum(1 for w in judged.values() if w == "positive")
            collapse_form = ("single_family_collapse" if n_pos == 1
                             else "both_families_collapse")
            collapse_modes = {}
            for f, w in judged.items():
                if w == "positive":
                    continue
                if fires_total == 0:
                    mode = "dose_zero_fires"
                elif w == "negative":
                    mode = "reversed"
                else:
                    mode = "undecided"
                collapse_modes[f] = mode
            note = ("collapse form %s, per-family modes %s; honest collapse, "
                    "no merging into a positive story (docs/1029/1032 precedent)"
                    % (collapse_form, json.dumps(collapse_modes)))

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

    capture = {}
    for fam in FAMILIES:
        den = q2[fam]["mean"]
        capture[fam] = (round(q1[fam]["mean"] / den, 4)
                        if den > 0 and q1[fam]["word"] is not None else None)

    # ---------------- pooled two-band record (DESCRIPTIVE, docs/1043 s6.5) ---
    main_1039 = json.load(open(MAIN_1039, encoding="utf-8"))
    idx1039 = {(r["family"], r["seed"], r["cell"]): r for r in main_1039["seed_rows"]}
    pooled = {}
    rng2 = np.random.default_rng(RNG_SEED)   # fresh instance, deterministic
    for fam in FAMILIES:
        v_old = [int(bool(idx1039[(fam, s, "v015t_S")]["alive"]))
                 - int(bool(idx1039[(fam, s, "v015_S")]["alive"]))
                 for s in range(400)]
        v_new = [int(bool(index[(fam, gs, "v015t_S")]["alive"]))
                 - int(bool(index[(fam, gs, "v015_S")]["alive"]))
                 for gs in range(SEEDS)]
        vec = np.array(v_old + v_new, dtype=float)
        b = boot_ci(vec, rng2)
        pooled[fam] = {"delta_definition": "v015t_S_minus_v015_S_alive_pooled_1039_plus_blind",
                       "n_1039": 400, "n_blind": SEEDS, "n_total": len(vec),
                       **b,
                       "word_descriptive_only": gate_word(b["ci95"][0], b["ci95"][1]),
                       "note": "additional record only - never used for "
                               "establishment (docs/1043 s8)"}

    # ---------------- descriptive: oracle headroom (no gates) ----------------
    q3 = gate(paired_vec("oracle_S", "v015_S", "alive")[0],
              paired_vec("oracle_S", "v015_S", "alive")[1],
              "alive", with_word=False)

    # ---------------- trigger-rate readouts on the blind band ---------------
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

    # ---------------- quiet-zone false-fire on the blind band T cells --------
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
        "registry": "docs/1043",
        "bootstrap": {"B": BOOT, "rng": "numpy.random.default_rng(20261113)",
                      "chunking": f"resampling generated in fixed {CHUNK}-rep chunks",
                      "percentile_convention": "docs/1022 s5 (0-based round)",
                      "paired_over": "global_s (same phase-0 world); two-band "
                                     "pooled record uses a fresh default_rng(20261113)"},
        "thresholds": {"resolution": str(RESOLUTION),
                       "predicted_hw95_from_prereg": PRED_HW95,
                       "gate": "both families D_trig CI exclude 0 positive "
                               "=> confirmed_two_bands; any family not positive "
                               "=> confirmation_collapsed (docs/1043 s1)"},
        "pytest_exit": args.pytest_exit,
        "P0": {**p0, "pass": p0_pass, "word": p0_word},
        "StageB_blind": {**q1, "meals_descriptive": q1_meals,
                         "word": round_verdict, "collapse_form": collapse_form,
                         "collapse_modes": collapse_modes,
                         "note": note, "headline": True},
        "Q2_replication_readout": {**q2, "meals_descriptive": q2_meals,
                                   "word": q2_word,
                                   "reference_docs1034": {
                                       "sparse_8": [0.225, 0.2, 0.25],
                                       "sparse_short6": [0.1187, 0.0994, 0.1381]},
                                   "reference_docs1040": {
                                       "sparse_8": [0.2275, 0.175, 0.2775],
                                       "sparse_short6": [0.0825, 0.0475, 0.1175]}},
        "capture_rate_trigger_over_reset": capture,
        "pooled_two_bands_descriptive": pooled,
        "trigger_rates_blindband": rates,
        "quiet_false_fire_blindband": quiet,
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
        print(f"        pooled(1039+blind, {pooled[fam]['n_total']} pairs) "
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
    print("floor:", floor_cells, "| collapse form:", collapse_form,
          "| modes:", collapse_modes)
    print("round verdict:", round_verdict)
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
