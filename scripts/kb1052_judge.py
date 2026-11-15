"""docs/1052 judge.  Implements the FROZEN verdict tree (docs/1052 s5.3) with no
post-hoc freedom: gates first, then the paired McNemar endpoint, then the first
matching verdict word.  SE uses the prereg's frozen formula sqrt(d/n) with
d = discordant rate.  capture is DESCRIPTIVE ONLY (docs/1050 judged the ratio
underpowered); it divides already-4dp-rounded means, the project's judge convention.
"""
from __future__ import annotations

import io
import json
import math
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "results", "kb1052_main.json")
OUT = os.path.join(ROOT, "results", "kb1052_judgement.json")
Z = 1.959963984540054
Z_POWER = 0.8416212335729143


def mcnemar(pairs):
    """pairs = [(alive_candidate, alive_reference)] aligned by seed."""
    n = len(pairs)
    b = sum(1 for x, y in pairs if x == 1 and y == 0)   # candidate saves
    c = sum(1 for x, y in pairs if x == 0 and y == 1)   # candidate kills
    delta = (b - c) / n
    disc = (b + c) / n
    se = math.sqrt(disc / n)
    return {"n": n, "b_only_candidate_alive": b, "c_only_reference_alive": c,
            "n_discordant": b + c, "discordant_rate": round(disc, 6),
            "delta_pp": round(delta * 100, 4),
            "se_pp": round(se * 100, 4),
            "ci95_pp": [round((delta - Z * se) * 100, 4),
                        round((delta + Z * se) * 100, 4)],
            "mde50_pp": round(Z * se * 100, 4),
            "mde80_pp": round((Z + Z_POWER) * se * 100, 4),
            "ci_excludes_zero": bool((delta - Z * se) > 0 or (delta + Z * se) < 0)}


def mean4(xs):
    return round(sum(xs) / len(xs), 4)


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    m = json.load(open(MAIN, encoding="utf-8"))
    rows = m["seed_rows"]
    by = {}
    for r in rows:
        by[(r["cell"], r["family"], r["global_s"])] = r
    fams = m["families"]
    n = m["band_segment"]["n"]
    S = list(range(n))

    def alive(cell, fam, s):
        return by[(cell, fam, s)]["alive"]

    # ---- gates (hard, before the endpoint) -----------------------------------
    gates = {"Q1_b_driven_zero": m["Q1_b_driven_zero"],
             "Q2_quiet_budget": m["Q2_budget"],
             "Q3_c0": json.load(open(os.path.join(ROOT, "results", "kb1052_c0.json"),
                                     encoding="utf-8"))["pass"],
             "Q4_static_b_driven_zero": m["Q4_static_b_driven_zero"],
             "zero_drift": m["zero_drift"]["pass"],
             "leak": m["leak_check"]["pass"]}

    # ---- primary endpoint: ΔΔ = D_kb1 - D_kb3 (v015_S cancels) ---------------
    endpoint, D = {}, {}
    for fam in fams:
        base = mean4([alive("v015_S", fam, s) for s in S])
        reset = mean4([alive("v015r_S", fam, s) for s in S])
        D[fam] = {"v015_S": base, "v015r_S": reset}
        for kb in ("kb3", "kb2", "kb1"):
            a = mean4([alive(f"{kb}_S", fam, s) for s in S])
            D[fam][kb] = a
            D[fam][f"D_{kb}"] = round(a - base, 4)
            D[fam][f"capture_{kb}"] = (round((a - base) / (reset - base), 4)
                                       if reset != base else None)
        endpoint[fam] = {
            "kb1_vs_kb3": mcnemar([(alive("kb1_S", fam, s), alive("kb3_S", fam, s))
                                   for s in S]),
            "kb2_vs_kb3": mcnemar([(alive("kb2_S", fam, s), alive("kb3_S", fam, s))
                                   for s in S]),
            "kb1_vs_v015": mcnemar([(alive("kb1_S", fam, s), alive("v015_S", fam, s))
                                    for s in S]),
            "kb3_vs_v015": mcnemar([(alive("kb3_S", fam, s), alive("v015_S", fam, s))
                                    for s in S]),
        }

    lo = {f: endpoint[f]["kb1_vs_kb3"]["ci95_pp"][0] for f in fams}
    hi = {f: endpoint[f]["kb1_vs_kb3"]["ci95_pp"][1] for f in fams}
    dd = {f: endpoint[f]["kb1_vs_kb3"]["delta_pp"] for f in fams}
    mde = {f: endpoint[f]["kb1_vs_kb3"]["mde80_pp"] for f in fams}

    # ---- frozen verdict tree, first match wins -------------------------------
    if not gates["Q1_b_driven_zero"]:
        verdict = "quiet_safety_refuted"
    elif not gates["Q2_quiet_budget"]:
        verdict = "quiet_budget_exceeded"
    elif all(lo[f] > 0 for f in fams):
        verdict = "kb1_positive_single_band_replication_required"
    elif lo["sparse_8"] > 0 and lo["sparse_short6"] <= 0 <= hi["sparse_short6"]:
        verdict = "kb1_positive_sparse8_only_recorded"
    elif any(hi[f] < 0 for f in fams):
        verdict = "kb1_harms"
    elif all(lo[f] <= 0 <= hi[f] for f in fams) and all(
            mde[f] <= abs(dd[f]) for f in fams):
        verdict = "kb1_no_effect"
    else:
        verdict = "underpowered"

    # ---- secondary, descriptive (no gate) ------------------------------------
    # G2 = exposed to the switch but the CURRENT trigger (kb3) never fired.
    g2 = {}
    for fam in fams:
        ids = [s for s in S if by[("v015_S", fam, s)]["steps"] >= 101
               and by[("kb3_S", fam, s)]["trig_fired_total"] == 0]
        rec = {"n_G2": len(ids)}
        for kb in ("kb1", "kb2"):
            fired = [s for s in ids if by[(f"{kb}_S", fam, s)]["trig_fired_total"] > 0]
            saved = [s for s in fired
                     if by[(f"{kb}_S", fam, s)]["alive"] == 1
                     and by[("kb3_S", fam, s)]["alive"] == 0]
            lost = [s for s in fired
                    if by[(f"{kb}_S", fam, s)]["alive"] == 0
                    and by[("kb3_S", fam, s)]["alive"] == 1]
            rec[kb] = {"n_newly_fired": len(fired),
                       "n_alive_kb": sum(by[(f"{kb}_S", fam, s)]["alive"] for s in ids),
                       "n_alive_kb3": sum(by[("kb3_S", fam, s)]["alive"] for s in ids),
                       "n_saved": len(saved), "n_lost": len(lost),
                       "net": len(saved) - len(lost)}
        g2[fam] = rec

    # fire timing / hysteresis accounting
    timing = {}
    for fam in fams:
        for kb in ("kb3", "kb2", "kb1"):
            g = [by[(f"{kb}_S", fam, s)] for s in S]
            fires = [t for r in g for t in r["triggers"]]
            first = [r["first_fire_step"] for r in g if r["first_fire_step"] is not None]
            post = [t for t in fires if t["step"] >= 100]
            timing[f"{kb}_S|{fam}"] = {
                "n_fires": len(fires), "n_fires_post_switch": len(post),
                "n_b_driven_fires": sum(1 for t in fires if t["b_satisfied"]),
                "n_both_satisfied": sum(1 for t in fires
                                        if t["a_satisfied"] and t["b_satisfied"]),
                "median_first_fire_step": (sorted(first)[len(first) // 2]
                                           if first else None),
                "n_lives_fired": sum(1 for r in g if r["trig_fired_total"] > 0),
            }

    out = {"doc": "docs/1052 judgement", "prereg": m["prereg"],
           "verdict": verdict, "verdict_tree": "docs/1052 s5.3, first match, frozen",
           "gates": gates, "n_per_family": n, "band": m["band_segment"],
           "means_and_capture_descriptive": D,
           "endpoint_paired_mcnemar": endpoint,
           "delta_delta_pp": dd, "ci95_lower_pp": lo, "ci95_upper_pp": hi,
           "mde80_pp": mde,
           "G2_descriptive": g2, "fire_timing_descriptive": timing,
           "capture_is_descriptive_only": True,
           "single_band_cap": ("hard rule 3: one new band only; any positive verdict "
                               "is capped at candidate, establishment needs an "
                               "independent replication band"),
           "hard_floor Reminder": ("docs/1051: 42/58 = 72.41% of G2 unreachable by any "
                                   "observation-based trigger; this round can only "
                                   "partially repair, never 'close the gap'"),
           "no_adoption": "v0.15 ratification still pending owner D-2026-11-12-04"}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("gates:", json.dumps(gates))
    for fam in fams:
        e = endpoint[fam]["kb1_vs_kb3"]
        print(f"\n{fam}: D_kb3 {D[fam]['D_kb3']}  D_kb2 {D[fam]['D_kb2']}  "
              f"D_kb1 {D[fam]['D_kb1']}  (reset {D[fam]['v015r_S']})")
        print(f"  ΔΔ(kb1-kb3) = {e['delta_pp']}pp  CI95 {e['ci95_pp']}  "
              f"b={e['b_only_candidate_alive']} c={e['c_only_reference_alive']} "
              f"MDE80 {e['mde80_pp']}pp")
        e2 = endpoint[fam]["kb2_vs_kb3"]
        print(f"  ΔΔ(kb2-kb3) = {e2['delta_pp']}pp  CI95 {e2['ci95_pp']}")
        print(f"  capture kb3 {D[fam]['capture_kb3']} kb2 {D[fam]['capture_kb2']} "
              f"kb1 {D[fam]['capture_kb1']}  (descriptive)")
        print(f"  G2: {json.dumps(g2[fam], ensure_ascii=False)}")
    print("\nVERDICT:", verdict)
    print("wrote", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())