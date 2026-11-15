"""docs/1028 gate judge: P0/P1/P2/P3/P4 over the formal S2 products.

All threshold comparisons use fractions.Fraction on 4-decimal-rounded CI
endpoints (docs/1021 lesson 3); float readings are recorded alongside and the
verdict uses only the rational reading.  Bootstrap: paired over seeds,
B=10000, numpy.random.default_rng(20261113), percentile convention of
docs/1022 s5 (lo = sorted[int(round(0.025*(B-1)))], hi = 0.975 analogue).

output: results/s2formal1028_judgement.json
usage: .venv/Scripts/python.exe scripts/s2formal1028_judge.py --pytest-exit <int>
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from fractions import Fraction

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "results", "s2formal1028_main_r2.json")  # r1 kept on disk; citation is r2
C0 = os.path.join(ROOT, "results", "s2formal1028_c0.json")
OUT = os.path.join(ROOT, "results", "s2formal1028_judgement.json")

FAMILIES = ["sparse_8", "sparse_short6"]
SEEDS = 200
BOOT = 10000
RNG_SEED = 20261113
BAND_BASE = 2_163_000
RESOLUTION = Fraction(1, 25)     # docs/1028 s6 (empirical paired MDE ~0.04)
HEADROOM = Fraction(1, 20)       # hard rule 10 (5pp)


def boot_ci(diffs: np.ndarray, rng: np.random.Generator) -> dict:
    n = len(diffs)
    idx = rng.integers(0, n, size=(BOOT, n))
    m = diffs[idx].mean(axis=1)
    s = np.sort(m)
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
            "blocks": len(blocks), "block_values": blocks}


def frac(x) -> Fraction:
    return Fraction(str(x))


def gate_word(lo4: float, hi4: float, mean: float) -> str:
    """Direction word for a difference gate, per docs/1028 s5."""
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
    index = {(r["family"], r["seed"], r["cell"]): r for r in rows}

    # P0.8 oracle faithfulness: computed here, not assumed (r1 of this judgement
    # hardcoded True - fixed before any citation; everything else is unchanged
    # because the bootstrap rng is seeded)
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import s2formal1028_device as D
    of = D.oracle_faithfulness()

    # ---------------- P0 ----------------
    lc = main_doc["leak_checks"]
    p0_leaks = {k: lc[k] for k in ("L1_schedule_hidden", "L2_mirror_per_switch",
                                   "L3_obs_fields_pinned", "L4_rerun_bit_identical",
                                   "L5_info_keys_clean", "L6_first100_digest_identical",
                                   "L7_generator_fidelity")}
    leaks_pass = all(p0_leaks.values())
    wiring_pass = (main_doc["wiring"]["blocks_v015_S_total"] > 0
                   and main_doc["wiring"]["blocks_v014_S_total"] == 0)
    legality_pass = not main_doc["life_legality_bad"]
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
          "C0d_pytest_exit": args.pytest_exit, "C0d_pytest_pass": pytest_pass,
          "c0_pass": c0_pass}
    p0_pass = leaks_pass and wiring_pass and legality_pass and c0_pass and pytest_pass
    p0_word = None
    if not p0_pass:
        p0_word = ("generator_fails_leak_check" if not leaks_pass
                   else "apparatus_not_ready")

    # ---------------- paired differences ----------------
    def paired_vec(cell_a: str, cell_b: str, field: str):
        """Per-family paired difference vectors a-b (same seed, same phase-0 world)."""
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

    def gate(dv: dict, delta_def: str, field: str) -> dict:
        res = {}
        for fam, vec in dv.items():
            b = boot_ci(vec, rng)
            w = gate_word(b["ci95"][0], b["ci95"][1], b["mean"])
            mean_f = Fraction(str(round(b["mean"], 4)))
            under = (w == "undecided" and abs(mean_f) < RESOLUTION)
            res[fam] = {"delta_definition": delta_def,
                        "field": field, **b, "word": w,
                        "underpowered_not_refuted": bool(under)}
        return res

    # P1: device teeth on the v0.14 arm (delta meals, S - T)
    dv, dd = paired_vec("v014_S", "v014_T", "meals_total")
    p1 = gate(dv, dd, "meals_total")
    p1_any = any(p1[f]["ci95"][0] > 0 or p1[f]["ci95"][1] < 0 for f in FAMILIES)

    # P2: headline - v0.15 vs v0.14 under drift (survival)
    dv, dd = paired_vec("v015_S", "v014_S", "alive")
    p2 = gate(dv, dd, "alive")
    p2_words = [p2[f]["word"] for f in FAMILIES]
    if "negative" in p2_words and "positive" not in p2_words:
        p2_word = "v015_advantage_collapses_under_drift"
    elif "positive" in p2_words and "negative" not in p2_words:
        p2_word = "v015_advantage_survives_drift"
    elif "positive" in p2_words and "negative" in p2_words:
        p2_word = "v015_v014_mixed_under_drift"
    else:
        p2_word = "v015_v014_undecided_under_drift"

    # P3: absolute drift effect per arm
    dv, dd = paired_vec("v015_S", "v015_T", "alive")
    p3_v015 = gate(dv, dd, "alive")
    dv, dd = paired_vec("v014_S", "v014_T", "alive")
    p3_v014 = gate(dv, dd, "alive")
    p3 = {"v015": p3_v015, "v014": p3_v014}
    p3_word = {}
    for arm in ("v015", "v014"):
        ws = [p3[arm][f]["word"] for f in FAMILIES]
        p3_word[arm] = (f"drift_feeds_{arm}" if "positive" in ws and "negative" not in ws
                        else f"drift_bites_{arm}" if "negative" in ws and "positive" not in ws
                        else f"drift_effect_undecided_{arm}")

    # P4: adaptation headroom vs oracle (hard rule 10: mean >= 1/20 AND ci_lo > 0)
    dv, dd = paired_vec("oracle_S", "v015_S", "alive")
    p4 = gate(dv, dd, "alive")
    dv, dd = paired_vec("oracle_S", "v014_S", "alive")
    p4_sec = gate(dv, dd, "alive")
    p4_words = []
    for fam in FAMILIES:
        e = p4[fam]
        mean_f, lo_f, hi_f = frac(e["mean"]), frac(e["ci95"][0]), frac(e["ci95"][1])
        if mean_f >= HEADROOM and lo_f > 0:
            e["word"] = "present"
            p4_words.append("present")
        elif hi_f < HEADROOM:
            e["word"] = "absent"
            p4_words.append("absent")
        else:
            e["word"] = "undecided"
            p4_words.append("undecided")
        e["underpowered_not_refuted"] = bool(
            e["word"] == "undecided" and abs(mean_f) < RESOLUTION)
    for fam in FAMILIES:
        e = p4_sec[fam]
        e["word"] = gate_word(e["ci95"][0], e["ci95"][1], e["mean"])
    if "present" in p4_words and "absent" not in p4_words:
        p4_word = "adaptation_headroom_present"
    elif "absent" in p4_words and "present" not in p4_words:
        p4_word = "no_adaptation_headroom"
    elif "present" in p4_words and "absent" in p4_words:
        p4_word = "headroom_mixed"
    else:
        p4_word = "headroom_undecided"

    # P5 descriptive: T-side advantage (static reference for P2)
    dv, dd = paired_vec("v015_T", "v014_T", "alive")
    p5_adv_T = gate(dv, dd, "alive")

    # ---------------- floor clause ----------------
    summary = main_doc["summary"]
    floor_cells = sorted(k for k, v in summary.items() if v["survival"] <= 0.05)
    floor_hit = bool(floor_cells)

    # ---------------- verdict assembly ----------------
    if not p0_pass:
        round_verdict = p0_word
        gates_binding = False
    elif not p1_any:
        round_verdict = "shift_not_measurable"
        gates_binding = False
    else:
        round_verdict = p2_word
        gates_binding = True

    out = {
        "registry": "docs/1028",
        "bootstrap": {"B": BOOT, "rng": "numpy.random.default_rng(20261113)",
                      "percentile_convention": "docs/1022 s5 (0-based round)",
                      "paired_over": "seed (same phase-0 world)"},
        "thresholds": {"resolution": str(RESOLUTION), "headroom": str(HEADROOM)},
        "pytest_exit": args.pytest_exit,
        "P0": {**p0, "pass": p0_pass, "word": p0_word},
        "P1": {**p1, "any_family_measurable": p1_any},
        "P2": {**p2, "word": p2_word, "headline": True},
        "P3": {arm: {**p3[arm], "word": p3_word[arm]} for arm in ("v015", "v014")},
        "P4": {"primary": {**p4, "word": p4_word},
               "secondary_vs_v014": p4_sec},
        "P5_descriptive": {"advantage_static_T": p5_adv_T},
        "floor_cells": floor_cells,
        "floor_hit": floor_hit,
        "gates_binding": gates_binding,
        "round_verdict": round_verdict,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print("P0 pass:", p0_pass, "" if p0_pass else f"({p0_word})")
    for fam in FAMILIES:
        e1, e2, e3 = p1[fam], p2[fam], p4[fam]
        print(f"[{fam}] P1 dMeals {e1['mean']:+.4f} CI{e1['ci95']} | "
              f"P2 dAdv {e2['mean']:+.4f} CI{e2['ci95']} {e2['word']} | "
              f"P4 headroom {e3['mean']:+.4f} CI{e3['ci95']} {e3['word']}")
    for arm in ("v015", "v014"):
        e = p3[arm]
        print(f"P3 {arm}: " + " | ".join(
            f"{f} {e[f]['mean']:+.4f} CI{e[f]['ci95']} {e[f]['word']}" for f in FAMILIES))
    print("round verdict:", round_verdict)
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
