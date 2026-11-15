"""docs/1039 gate judge: P0 / G1-G2 consistency / Stage B headline
(trigger-carry) / first-class readouts (carry-reset Q2 replication + capture
rate + A/B channel attribution) / descriptive oracle headroom.

All threshold comparisons use fractions.Fraction on 4-decimal-rounded CI
endpoints (docs/1021 lesson 3); float readings are recorded alongside and the
verdict uses only the rational reading.  Bootstrap: paired over seeds,
B=10000, numpy.random.default_rng(20261113), percentile convention of
docs/1022 s5 (lo = sorted[int(round(0.025*(B-1)))], hi = 0.975 analogue);
the resampling is generated in fixed 2000-rep chunks (deterministic; recorded
here so the convention is reproducible).

Verdict words (frozen docs/1039 s8): apparatus_not_ready |
generator_fails_leak_check | candidate_fails_exit | trigger_rate_too_low |
multi_signal_fails_dose | false_positive_rate_exceeded |
candidate_established_single_band | candidate_not_established_stage_b |
floor_not_evaluable | partial_single_family (suffix) |
underpowered_not_refuted (annotation).

output: results/multitrig1039_judgement.json
usage: .venv/Scripts/python.exe scripts/multitrig1039_judge.py --pytest-exit <int>
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from fractions import Fraction

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "results", "multitrig1039_main.json")
C0 = os.path.join(ROOT, "results", "multitrig1039_c0.json")
OUT = os.path.join(ROOT, "results", "multitrig1039_judgement.json")

FAMILIES = ["sparse_8", "sparse_short6"]
SEEDS = 400
STEPS_PER_PHASE = 100   # device constant (kept local to avoid import cycle)
BOOT = 10000
CHUNK = 2000
RNG_SEED = 20261113
RESOLUTION = Fraction(1, 25)     # docs/1028 s6 convention, kept for comparability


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
    smoke = json.load(open(os.path.join(ROOT, "results", "multitrig1039_smoke.json"),
                           encoding="utf-8"))
    g2 = json.load(open(os.path.join(ROOT, "results", "multitrig1039_g2_r2.json"),
                        encoding="utf-8"))
    rows = main_doc["seed_rows"]
    index = {(r["family"], r["seed"], r["cell"]): r for r in rows}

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
    p0_leaks["L6r_reset_carry_digest100"] = l6["reset_carry_digest100_pairs"] > 0 \
        and l6["bad_a"] == 0
    leaks_pass = all(p0_leaks.values())
    wiring_pass = (main_doc["wiring"]["blocks_v015_S_total"] > 0
                   and main_doc["wiring"]["blocks_v015t_S_total"] > 0
                   and main_doc["wiring"]["fires_total"] >= 1)
    legality_pass = not main_doc["life_legality_bad"]
    c0_pass = bool(c0["pass"])
    smoke_pass = bool(smoke["pass"])
    g2_pass = bool(g2["gate"]["pass"])
    pytest_pass = args.pytest_exit == 0
    p0 = {"leaks": p0_leaks, "leaks_pass": leaks_pass,
          "oracle_faithful": bool(of["pass"]),
          "oracle_faithfulness": {"checked": of["checked"],
                                  "mismatch_count": len(of["mismatches"])},
          "wiring": main_doc["wiring"], "wiring_pass": wiring_pass,
          "life_legality_pass": legality_pass,
          "smoke_pass": smoke_pass, "g2_pass": g2_pass,
          "C0a_v014_pass": c0["C0a_v014"]["pass"],
          "C0b_v015_pass": c0["C0b_v015"]["pass"],
          "C0c_v011_pass": c0["C0c_v011"]["pass"],
          "C0d_pytest_exit": args.pytest_exit, "C0d_pytest_pass": pytest_pass,
          "c0_pass": c0_pass}
    p0_pass = (leaks_pass and wiring_pass and legality_pass and c0_pass
               and pytest_pass and smoke_pass and g2_pass)
    p0_word = None
    if not p0_pass:
        p0_word = ("generator_fails_leak_check" if not leaks_pass
                   else "apparatus_not_ready")

    # ---------------- paired differences ----------------
    def paired_vec(cell_a: str, cell_b: str, field: str):
        out = {}
        for fam in FAMILIES:
            vec = []
            for s in range(SEEDS):
                ra = index[(fam, s, cell_a)]
                rb = index[(fam, s, cell_b)]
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

    # ---------------- headline: trigger vs carry ----------------
    dv, dd = paired_vec("v015t_S", "v015_S", "alive")
    q1 = gate(dv, dd, "alive")
    q1_meals = gate(paired_vec("v015t_S", "v015_S", "meals_total")[0],
                    paired_vec("v015t_S", "v015_S", "meals_total")[1],
                    "meals_total", with_word=False)
    q1_words = [q1[f]["word"] for f in FAMILIES]
    if "negative" in q1_words and "positive" not in q1_words:
        stageb_word = "candidate_not_established_stage_b"
        stageb_note = "trigger_hurts_only"
    elif "positive" in q1_words and "negative" not in q1_words:
        stageb_word = "candidate_established_single_band"
        stageb_note = ("single-band hit, honestly weak: docs/1039 s8/s12 - not an "
                       "establishment (hard rule 3); confirmation needs an "
                       "independent blind band by another agent")
    else:
        stageb_word = "candidate_not_established_stage_b"
        stageb_note = ("mixed" if "positive" in q1_words and "negative" in q1_words
                       else "undecided")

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
        capture[fam] = (round(q1[fam]["mean"] / den, 4) if den > 0 else None)

    # ---------------- descriptive: oracle headroom (no gates) ----------------
    q3 = gate(paired_vec("oracle_S", "v015_S", "alive")[0],
              paired_vec("oracle_S", "v015_S", "alive")[1],
              "alive", with_word=False)

    # ---------------- trigger-rate readouts on the Stage B block -------------
    rates = {}
    for fam in FAMILIES:
        ts = [index[(fam, s, "v015t_S")] for s in range(SEEDS)]
        exposed = [r for r in ts if r["steps"] >= STEPS_PER_PHASE + 1]
        fired = [r for r in exposed if r["trig_fired_total"] > 0]
        rates[fam] = {
            "rate_exposed_fraction": str(Fraction(len(fired), len(exposed))),
            "rate_exposed_float": round(len(fired) / len(exposed), 4),
            "n_exposed": len(exposed), "n_fired": len(fired),
            "rate_all_float": round(sum(1 for r in ts if r["trig_fired_total"] > 0)
                                    / len(ts), 4),
        }

    # ---------------- quiet-zone false-fire on the Stage B T cells ------------
    quiet = {}
    for fam in FAMILIES:
        qt = [index[(fam, s, "v015t_T")] for s in range(SEEDS)]
        quiet[fam] = {
            "fired_lives": sum(1 for r in qt if r["trig_fired_total"] > 0),
            "fires_total": sum(r["trig_fired_total"] for r in qt),
            "n": len(qt),
        }

    # ---------------- floor clause ----------------
    summary = main_doc["summary"]
    floor_cells = sorted(k for k, v in summary.items() if v["survival"] <= 0.05)
    floor_hit = bool(floor_cells)
    if floor_hit and stageb_word == "candidate_established_single_band":
        stageb_word += "_partial_single_family"

    # ---------------- verdict assembly ----------------
    if not p0_pass:
        round_verdict = p0_word
        gates_binding = False
    else:
        round_verdict = stageb_word
        gates_binding = True

    out = {
        "registry": "docs/1039",
        "bootstrap": {"B": BOOT, "rng": "numpy.random.default_rng(20261113)",
                      "chunking": f"resampling generated in fixed {CHUNK}-rep chunks",
                      "percentile_convention": "docs/1022 s5 (0-based round)",
                      "paired_over": "seed (same phase-0 world)"},
        "thresholds": {"resolution": str(RESOLUTION),
                       "g2_dose": "1/2 (exposed)", "g2_floor": "1/5 (exposed)",
                       "quiet_false_fire_bound": "5/400 (docs/1039 s7)"},
        "pytest_exit": args.pytest_exit,
        "P0": {**p0, "pass": p0_pass, "word": p0_word},
        "G1_smoke_word": "g1_pass" if smoke_pass else "candidate_fails_exit",
        "G2_word": g2["gate"]["word"],
        "G2_rates": g2["summary"],
        "StageB": {**q1, "meals_descriptive": q1_meals,
                   "word": stageb_word, "note": stageb_note, "headline": True},
        "Q2_replication_readout": {**q2, "meals_descriptive": q2_meals,
                                   "word": q2_word,
                                   "reference_docs1034": {
                                       "sparse_8": [0.225, 0.2, 0.25],
                                       "sparse_short6": [0.1187, 0.0994, 0.1381]}},
        "capture_rate_trigger_over_reset": capture,
        "trigger_rates_stageB": rates,
        "quiet_false_fire_stageB": quiet,
        "oracle_descriptive_no_gate": q3,
        "floor_cells": floor_cells,
        "floor_hit": floor_hit,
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
              f"D_q2 {e2['mean']:+.4f} CI{e2['ci95']} {e2['word']} | "
              f"capture {capture[fam]}")
        print(f"        meals trig {q1_meals[fam]['mean']:+.4f} "
              f"CI{q1_meals[fam]['ci95']} | meals reset "
              f"{q2_meals[fam]['mean']:+.4f} CI{q2_meals[fam]['ci95']}")
    for fam in FAMILIES:
        print(f"rate_exposed[{fam}] {rates[fam]['rate_exposed_fraction']} "
              f"({rates[fam]['n_fired']}/{rates[fam]['n_exposed']}) "
              f"| quiet stageB {quiet[fam]['fired_lives']}/{quiet[fam]['n']} "
              f"| quiet/g2 {g2['summary'][fam]['quiet_fire_rate_float']}")
    for fam in FAMILIES:
        e = q3[fam]
        print(f"oracle-v015 [{fam}] {e['mean']:+.4f} CI{e['ci95']}")
    print("round verdict:", round_verdict)
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
