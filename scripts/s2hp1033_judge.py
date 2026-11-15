"""docs/1033 gate judge: P0 / Q1 (headline) / Q2 (mechanism) / Q3 (no-gate
re-estimate) / R0 (recording only) over the high-power retest products.

All threshold comparisons use fractions.Fraction on 4-decimal-rounded CI
endpoints (docs/1021 lesson 3); float readings are recorded alongside and the
verdict uses only the rational reading.  Bootstrap: paired over seeds,
B=10000, numpy.random.default_rng(20261113), percentile convention of
docs/1022 s5 (lo = sorted[int(round(0.025*(B-1)))], hi = 0.975 analogue);
the resampling is generated in fixed 2000-rep chunks (deterministic; recorded
here so the convention is reproducible).

output: results/s2hp1033_judgement.json
usage: .venv/Scripts/python.exe scripts/s2hp1033_judge.py --pytest-exit <int>
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from fractions import Fraction

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "results", "s2hp1033_main_r2.json")
C0 = os.path.join(ROOT, "results", "s2hp1033_c0.json")
OUT = os.path.join(ROOT, "results", "s2hp1033_judgement.json")

FAMILIES = ["sparse_8", "sparse_short6"]
SEEDS = 1600
BOOT = 10000
CHUNK = 2000
RNG_SEED = 20261113
RESOLUTION = Fraction(1, 25)     # docs/1028 s6 convention, kept for cross-round comparability
# docs/1031 point estimates (for the Q3 consistency description only, no gates)
Q3_1031 = {"oracle_minus_v015": {"sparse_8": 0.285, "sparse_short6": -0.115},
           "oracle_minus_v014": {"sparse_8": 0.295, "sparse_short6": -0.135}}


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
    index = {(r["family"], r["seed"], r["cell"]): r for r in rows}

    # P0.8 oracle faithfulness: computed here, not assumed (docs/1031 s8 lesson)
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import s2hp1033_device as D
    of = D.oracle_faithfulness()

    # ---------------- P0 ----------------
    lc = main_doc["leak_checks"]
    p0_leaks = {k: lc[k] for k in ("L1_schedule_hidden", "L2_mirror_per_switch",
                                   "L3_obs_fields_pinned", "L4_rerun_bit_identical",
                                   "L5_info_keys_clean",
                                   "L6r_reset_carry_digest_identical",
                                   "L6R_replen_carry_digest_identical",
                                   "L7_generator_fidelity")}
    leaks_pass = all(p0_leaks.values())
    wiring_pass = (main_doc["wiring"]["blocks_v015_S_total"] > 0
                   and main_doc["wiring"]["blocks_v014_S_total"] == 0)
    legality_pass = not main_doc["life_legality_bad"]
    c0_pass = bool(c0["pass"])
    smoke = json.load(open(os.path.join(ROOT, "results", "s2hp1033_smoke.json"),
                           encoding="utf-8"))
    smoke_pass = bool(smoke["pass"])
    pytest_pass = args.pytest_exit == 0
    p0 = {"leaks": p0_leaks, "leaks_pass": leaks_pass,
          "oracle_faithful": bool(of["pass"]),
          "oracle_faithfulness": {"checked": of["checked"],
                                  "mismatch_count": len(of["mismatches"])},
          "wiring": main_doc["wiring"], "wiring_pass": wiring_pass,
          "life_legality_pass": legality_pass,
          "smoke_pass": smoke_pass,
          "C0a_v014_pass": c0["C0a_v014"]["pass"],
          "C0b_v015_pass": c0["C0b_v015"]["pass"],
          "C0c_v011_pass": c0["C0c_v011"]["pass"],
          "C0d_pytest_exit": args.pytest_exit, "C0d_pytest_pass": pytest_pass,
          "c0_pass": c0_pass}
    p0_pass = (leaks_pass and wiring_pass and legality_pass and c0_pass
               and pytest_pass and smoke_pass)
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

    # ---------------- Q1: headline, v0.15 vs v0.14 under drift ----------------
    dv, dd = paired_vec("v015_S", "v014_S", "alive")
    q1 = gate(dv, dd, "alive")
    q1_meals = gate(paired_vec("v015_S", "v014_S", "meals_total")[0],
                    paired_vec("v015_S", "v014_S", "meals_total")[1],
                    "meals_total", with_word=False)
    q1_words = [q1[f]["word"] for f in FAMILIES]
    if "negative" in q1_words and "positive" not in q1_words:
        q1_word = "v015_advantage_collapses_under_drift"
    elif "positive" in q1_words and "negative" not in q1_words:
        q1_word = "v015_advantage_survives_drift"
    elif "positive" in q1_words and "negative" in q1_words:
        q1_word = "v015_v014_mixed_under_drift"
    else:
        all_below = all(abs(frac(q1[f]["mean"])) < RESOLUTION for f in FAMILIES)
        q1_word = ("v015_v014_undecided_again_underpowered" if all_below
                   else "v015_v014_undecided_under_drift")

    # ---------------- Q2: reset-per-phase vs carry ----------------
    dv, dd = paired_vec("v015r_S", "v015_S", "alive")
    q2 = gate(dv, dd, "alive")
    q2_meals = gate(paired_vec("v015r_S", "v015_S", "meals_total")[0],
                    paired_vec("v015r_S", "v015_S", "meals_total")[1],
                    "meals_total", with_word=False)
    q2_words = [q2[f]["word"] for f in FAMILIES]
    if "negative" in q2_words and "positive" not in q2_words:
        q2_word = "belief_reset_hurts"          # carrying is an asset
    elif "positive" in q2_words and "negative" not in q2_words:
        q2_word = "belief_reset_helps"          # carrying is a liability
    elif "positive" in q2_words and "negative" in q2_words:
        q2_word = "belief_reset_mixed_underdrift"
    else:
        all_below = all(abs(frac(q2[f]["mean"])) < RESOLUTION for f in FAMILIES)
        q2_word = ("belief_reset_undecided_underpowered" if all_below
                   else "belief_neutral_underdrift")

    # ---------------- Q3: oracle headroom re-estimate (NO gates) ----------------
    q3 = {}
    for key, (a, b) in {"oracle_minus_v015": ("oracle_S", "v015_S"),
                        "oracle_minus_v014": ("oracle_S", "v014_S")}.items():
        dv, dd = paired_vec(a, b, "alive")
        g = gate(dv, dd, "alive", with_word=False)
        for fam in FAMILIES:
            lo, hi = g[fam]["ci95"]
            g[fam]["ci1031_contains_1031_point"] = bool(
                lo <= Q3_1031[key][fam] <= hi)
            g[fam]["point_1031"] = Q3_1031[key][fam]
        q3[key] = g

    # ---------------- R0: fresh vs replenishment (recording only, no words) --
    r0 = {}
    for arm in ("v015", "v014"):
        dv, dd = paired_vec(f"{arm}_S", f"{arm}_R", "alive")
        r0[f"{arm}_alive"] = gate(dv, dd, "alive", with_word=False)
        dv, dd = paired_vec(f"{arm}_S", f"{arm}_R", "meals_total")
        r0[f"{arm}_meals"] = gate(dv, dd, "meals_total", with_word=False)
    r0["note"] = ("recording only, no gates, no verdict words (docs/1033 s2.3); "
                  "S minus R on the same phase-0 worlds = the layout-replacement "
                  "effect on top of restocking, for the owner's docs/874-875 disposition")

    # ---------------- floor clause ----------------
    summary = main_doc["summary"]
    floor_cells = sorted(k for k, v in summary.items() if v["survival"] <= 0.05)
    floor_hit = bool(floor_cells)

    # ---------------- verdict assembly ----------------
    if not p0_pass:
        round_verdict = p0_word
        gates_binding = False
    else:
        round_verdict = q1_word
        gates_binding = True

    out = {
        "registry": "docs/1033",
        "bootstrap": {"B": BOOT, "rng": "numpy.random.default_rng(20261113)",
                      "chunking": f"resampling generated in fixed {CHUNK}-rep chunks",
                      "percentile_convention": "docs/1022 s5 (0-based round)",
                      "paired_over": "seed (same phase-0 world)"},
        "thresholds": {"resolution": str(RESOLUTION)},
        "pytest_exit": args.pytest_exit,
        "P0": {**p0, "pass": p0_pass, "word": p0_word},
        "Q1": {**q1, "meals_descriptive": q1_meals, "word": q1_word, "headline": True},
        "Q2": {**q2, "meals_descriptive": q2_meals, "word": q2_word},
        "Q3_no_gate": q3,
        "R0_recording_only": r0,
        "floor_cells": floor_cells,
        "floor_hit": floor_hit,
        "gates_binding": gates_binding,
        "round_verdict": round_verdict,
        "q2_verdict": q2_word,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print("P0 pass:", p0_pass, "" if p0_pass else f"({p0_word})")
    for fam in FAMILIES:
        e1, e2 = q1[fam], q2[fam]
        print(f"[{fam}] Q1 dAdv {e1['mean']:+.4f} CI{e1['ci95']} hw={e1['ci95_halfwidth']:.4f} {e1['word']} | "
              f"Q2 dReset {e2['mean']:+.4f} CI{e2['ci95']} hw={e2['ci95_halfwidth']:.4f} {e2['word']}")
        print(f"        Q1 meals {q1_meals[fam]['mean']:+.4f} CI{q1_meals[fam]['ci95']} | "
              f"Q2 meals {q2_meals[fam]['mean']:+.4f} CI{q2_meals[fam]['ci95']}")
    for key in q3:
        print(f"Q3 {key}: " + " | ".join(
            f"{f} {q3[key][f]['mean']:+.4f} CI{q3[key][f]['ci95']}" for f in FAMILIES))
    for arm in ("v015", "v014"):
        print(f"R0 {arm} S-R alive: " + " | ".join(
            f"{f} {r0[f'{arm}_alive'][f]['mean']:+.4f} CI{r0[f'{arm}_alive'][f]['ci95']}"
            for f in FAMILIES))
    print("round verdict:", round_verdict, "| q2:", q2_word)
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
