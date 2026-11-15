"""docs/1066 judge.  Frozen THREE-BAND verdict tree (docs/1066 s5), first match.
Band-1 numbers READ-ONLY from results/kb1052_judgement.json; band-2 READ-ONLY
from results/kb1054_judgement.json (never modified).  SE formula sqrt(d/n) with
z=1.959963984540054, identical to kb1052/1054_judge.py.  Pooled: per family,
b/c summed across the three independent bands, n=4500.
"""
from __future__ import annotations

import io
import json
import math
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "results", "kb1066_main.json")
BAND1 = os.path.join(ROOT, "results", "kb1052_judgement.json")
BAND2 = os.path.join(ROOT, "results", "kb1054_judgement.json")
OUT = os.path.join(ROOT, "results", "kb1066_judgement.json")
Z = 1.959963984540054
Z_POWER = 0.8416212335729143


def mcnemar(pairs):
    n = len(pairs)
    b = sum(1 for x, y in pairs if x == 1 and y == 0)
    c = sum(1 for x, y in pairs if x == 0 and y == 1)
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
    b1 = json.load(open(BAND1, encoding="utf-8"))
    b2 = json.load(open(BAND2, encoding="utf-8"))
    rows = m["seed_rows"]
    by = {}
    for r in rows:
        by[(r["cell"], r["family"], r["global_s"])] = r
    fams = m["families"]
    n = m["band_segment"]["n"]
    S = list(range(n))

    def alive(cell, fam, s):
        return by[(cell, fam, s)]["alive"]

    gates = {"Q1_b_driven_zero": m["Q1_b_driven_zero"],
             "Q2_quiet_budget": m["Q2_budget"],
             "Q3_c0": json.load(open(os.path.join(ROOT, "results", "kb1066_c0.json"),
                                     encoding="utf-8"))["pass"],
             "Q4_static_b_driven_zero": m["Q4_static_b_driven_zero"],
             "zero_drift": m["zero_drift"]["pass"],
             "leak": m["leak_check"]["pass"]}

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

    # ---- band-1 / band-2 (read-only) and three-band pooled --------------------
    b1e = b1["endpoint_paired_mcnemar"]
    b2e = b2["endpoint_paired_mcnemar"]
    b1_lo = {f: b1e[f]["kb1_vs_kb3"]["ci95_pp"][0] for f in fams}
    b2_lo = {f: b2e[f]["kb1_vs_kb3"]["ci95_pp"][0] for f in fams}
    pooled = {}
    for fam in fams:
        e3 = endpoint[fam]["kb1_vs_kb3"]
        e1 = b1e[fam]["kb1_vs_kb3"]
        e2 = b2e[fam]["kb1_vs_kb3"]
        b = (e1["b_only_candidate_alive"] + e2["b_only_candidate_alive"]
             + e3["b_only_candidate_alive"])
        c = (e1["c_only_reference_alive"] + e2["c_only_reference_alive"]
             + e3["c_only_reference_alive"])
        nn = e1["n"] + e2["n"] + e3["n"]
        delta = (b - c) / nn
        se = math.sqrt((b + c) / nn / nn)
        pooled[fam] = {"n": nn, "b": b, "c": c,
                       "delta_pp": round(delta * 100, 4),
                       "ci95_pp": [round((delta - Z * se) * 100, 4),
                                   round((delta + Z * se) * 100, 4)]}

    # ---- frozen verdict tree (docs/1066 s5), first match ---------------------
    scope_suffix = "" if gates["Q4_static_b_driven_zero"] else "_scope_s2_only"
    if not gates["Q1_b_driven_zero"]:
        verdict = "quiet_safety_refuted"
    elif not gates["Q2_quiet_budget"]:
        verdict = "quiet_budget_exceeded"
    elif (all(lo[f] > 0 for f in fams) and all(b1_lo[f] > 0 for f in fams)
          and all(b2_lo[f] > 0 for f in fams)):
        if all(pooled[f]["ci95_pp"][0] > 0 for f in fams):
            verdict = "kb1_established_three_bands" + scope_suffix
        else:
            verdict = "kb1_three_bands_positive_pooled_undecided" + scope_suffix
    elif lo["sparse_8"] > 0 and lo["sparse_short6"] <= 0 <= hi["sparse_short6"]:
        verdict = "kb1_short6_undecided_sparse8_confirmed" + scope_suffix
    elif hi["sparse_short6"] < 0:
        verdict = "kb1_short6_direction_flip" + scope_suffix
    elif all(lo[f] <= 0 <= hi[f] for f in fams) and all(
            mde[f] <= abs(dd[f]) for f in fams):
        verdict = "kb1_no_effect_replication" + scope_suffix
    else:
        verdict = "underpowered_replication" + scope_suffix

    # ---- descriptive (no gate) ------------------------------------------------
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
                       "n_saved": len(saved), "n_lost": len(lost),
                       "net": len(saved) - len(lost)}
        g2[fam] = rec

    timing = {}
    for fam in fams:
        for kb in ("kb3", "kb2", "kb1"):
            g = [by[(f"{kb}_S", fam, s)] for s in S]
            fires = [t for r in g for t in r["triggers"]]
            first = [r["first_fire_step"] for r in g if r["first_fire_step"] is not None]
            post = [t for t in fires if t["step"] >= 100]
            timing[f"{kb}_S|{fam}"] = {
                "n_fires": len(fires), "n_fires_post_switch": len(post),
                "median_first_fire_step": (sorted(first)[len(first) // 2]
                                           if first else None),
                "n_lives_fired": sum(1 for r in g if r["trig_fired_total"] > 0),
            }

    out = {"doc": "docs/1066 judgement", "prereg": m["prereg"],
           "verdict": verdict,
           "verdict_tree": "docs/1066 s5, first match, frozen before execution",
           "gates": gates, "n_per_family": n, "band": m["band_segment"],
           "means_and_capture_descriptive": D,
           "endpoint_paired_mcnemar": endpoint,
           "delta_delta_pp": dd, "ci95_lower_pp": lo, "ci95_upper_pp": hi,
           "mde80_pp": mde,
           "band1_readonly": {"source": "results/kb1052_judgement.json",
                              "verdict": b1["verdict"],
                              "ci95_lower_pp": b1_lo,
                              "endpoint": {f: b1e[f]["kb1_vs_kb3"] for f in fams}},
           "band2_readonly": {"source": "results/kb1054_judgement.json",
                              "verdict": b2["verdict"],
                              "ci95_lower_pp": b2_lo,
                              "endpoint": {f: b2e[f]["kb1_vs_kb3"] for f in fams}},
           "pooled_three_bands": pooled,
           "G2_descriptive": g2, "fire_timing_descriptive": timing,
           "capture_is_descriptive_only": True,
           "no_gap_closure": ("docs/1053 s9.3 cap continues: capture < 1, hard floor "
                              "family-dependent; this round never claims gap closure"),
           "no_adoption": ("establishment of the kb1-vs-kb3 effect is NOT adoption of "
                           "v0.16; adoption prereg is a separate document (1009/1022 "
                           "precedent) and remains owner-gated")}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("gates:", json.dumps(gates))
    for fam in fams:
        e = endpoint[fam]["kb1_vs_kb3"]
        print(f"\n{fam}: D_kb3 {D[fam]['D_kb3']}  D_kb2 {D[fam]['D_kb2']}  "
              f"D_kb1 {D[fam]['D_kb1']}  (reset {D[fam]['v015r_S']})")
        print(f"  band3 ΔΔ = {e['delta_pp']}pp  CI95 {e['ci95_pp']}  "
              f"b={e['b_only_candidate_alive']} c={e['c_only_reference_alive']} "
              f"MDE80 {e['mde80_pp']}pp")
        print(f"  band1 lo {b1_lo[fam]}pp | band2 lo {b2_lo[fam]}pp | pooled {pooled[fam]}")
        print(f"  G2: {json.dumps(g2[fam], ensure_ascii=False)}")
    print("\nVERDICT:", verdict)
    print("wrote", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())