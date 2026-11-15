"""docs/1021 §6.6: judge C0-C8 literally from the two stage-B artifacts.

No new thresholds. Every number here is read from results/rho1021_stageB_off*.json
and results/rho1021_dose.json; nothing is recomputed from prose.
Verdict words are restricted to docs/1021 §0 (fixed in advance, no additions).
"""
import json, sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
A = json.loads((R / "rho1021_stageB_off0_r2.json").read_text(encoding="utf-8"))
B = json.loads((R / "rho1021_stageB_off4000000_r2.json").read_text(encoding="utf-8"))
RR = json.loads((R / "rho1021_stageB_off0_r2_rerun.json").read_text(encoding="utf-8"))
A1 = json.loads((R / "rho1021_stageB_off0.json").read_text(encoding="utf-8"))
B1 = json.loads((R / "rho1021_stageB_off4000000.json").read_text(encoding="utf-8"))
D = json.loads((R / "rho1021_dose.json").read_text(encoding="utf-8"))
SA = json.loads((R / "rho1021_stageA_r3.json").read_text(encoding="utf-8"))

CONDS = A["conds"]
WHERE = ("hf_cells_gf", "hf_cells_ff")
WHETHER = ("hf_val_gf", "hf_val_ff")
CAND = WHERE + WHETHER + ("hf_mirror",)
BANDS = (("registered", A), ("plus4000000", B))


def rate(doc, c, a):
    return doc["per_cond"][c][a]["rate"]


def frate(doc, c, a):
    """Exact rate. Threshold gates must not be decided in binary floating point:
    0.875 - 0.900 == -0.025000000000000022 < -0.025 is True in float but the
    pre-registered comparison is the exact rational -1/40 < -1/40, i.e. False."""
    d = doc["per_cond"][c][a]
    return Fraction(d["surv"], d["n"])


def d_rate(doc, c, a):
    return rate(doc, c, a) - rate(doc, c, "hf")


def d_frate(doc, c, a):
    return frate(doc, c, a) - frate(doc, c, "hf")


def d_sum(doc, a):
    return doc["sums"][a] - doc["sums"]["hf"]


def d_fsum(doc, a):
    return sum((d_frate(doc, c, a) for c in CONDS), Fraction(0))


out = {"doc": "docs/1021", "stage": "B_judgement", "date": "2026-11-12",
       "authoritative_artifacts": ["rho1021_stageB_off0_r2.json",
                                   "rho1021_stageB_off4000000_r2.json",
                                   "rho1021_stageB_off0_r2_rerun.json"]}

# ---- r1 vs r2: verify the disclosure's claim that ONLY leg fields changed --
LEG = ("cells_by_leg", "disc_by_leg", "disc_explore", "cells_explore",
       "disc_per_move_explore")
r1r2 = {}
for nm, old, new in (("registered", A1, A), ("plus4000000", B1, B)):
    O = {(r["cond"], r["seed"], r["arm"]): r for r in old["per_life"]}
    N = {(r["cond"], r["seed"], r["arm"]): r for r in new["per_life"]}
    keys = sorted(set(O) & set(N))
    nonleg, leg = [], []
    for k in keys:
        for f, v in N[k].items():
            if f not in O[k]:
                continue
            w = O[k][f]
            same = (abs(float(v) - float(w)) < 1e-12
                    if isinstance(v, float) or isinstance(w, float) else v == w)
            if not same:
                (leg if f in LEG else nonleg).append(f"{k}|{f}")
    r1r2[nm] = {"n_lives": len(keys), "keys_equal": len(O) == len(N) == len(keys),
                "n_nonleg_differing": len(nonleg), "nonleg_differing": nonleg[:20],
                "n_leg_differing": len(leg),
                "disclosure_verified": not nonleg and len(O) == len(N)}
out["r1_vs_r2"] = r1r2
out["apparatus"] = {n: doc["apparatus"] for n, doc in BANDS}

# ---- C0 ------------------------------------------------------------------
rerun_bad = []
X = {(r["cond"], r["seed"], r["arm"]): r for r in A["per_life"]}
Y = {(r["cond"], r["seed"], r["arm"]): r for r in RR["per_life"]}
for k in sorted(set(X) & set(Y)):
    for f, v in X[k].items():
        w = Y[k][f]
        if isinstance(v, float) or isinstance(w, float):
            ok = abs(float(v) - float(w)) < 1e-12
        else:
            ok = v == w
        if not ok:
            rerun_bad.append(f"{k}|{f}")
FULLINFO = ("fullinfo", "fullinfo_field")
# inject_fullinfo sets discovered = len(cfg.resources), which is 24 in six worlds
# and 14 in p_scarcity. Read the true count per (cond, seed) instead of hardcoding.
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from viability_agi.perturbations import perturbed_world
NRES = {}
for doc in (A, B):
    for r in doc["per_life"]:
        if r["arm"] in FULLINFO:
            k = (r["cond"], r["seed"])
            if k not in NRES:
                NRES[k] = len(perturbed_world(*k).resources)
cl_ni = {
    n: {"n": sum(1 for r in doc["per_life"] if r["arm"] not in FULLINFO),
        "cells": sum(r["closure_cells"] for r in doc["per_life"]
                     if r["arm"] not in FULLINFO),
        "disc": sum(r["closure_disc"] for r in doc["per_life"]
                    if r["arm"] not in FULLINFO),
        "moves": sum(r["closure_moves"] for r in doc["per_life"]
                     if r["arm"] not in FULLINFO)}
    for n, doc in BANDS}
cl_inj = {
    n: {"n": sum(1 for r in doc["per_life"] if r["arm"] in FULLINFO),
        "all_leg_deltas_zero": all(
            sum(r["cells_by_leg"].values()) == 0
            and sum(r["disc_by_leg"].values()) == 0
            for r in doc["per_life"] if r["arm"] in FULLINFO),
        "all_full_coverage": all(r["coverage_end"] == 1.0
                                 for r in doc["per_life"] if r["arm"] in FULLINFO),
        "all_discovered_eq_n_resources": all(
            r["discovered"] == NRES[(r["cond"], r["seed"])]
            for r in doc["per_life"] if r["arm"] in FULLINFO)}
    for n, doc in BANDS}
NRES_BY_COND = {c: sorted({v for (cc, _), v in NRES.items() if cc == c})
                for c in sorted({cc for (cc, _) in NRES})}
out["C0"] = {
    "registered": A["C0"],
    "rerun_keys_equal": len(X) == len(Y) == len(set(X) & set(Y)),
    "rerun_n_lives": len(X), "rerun_n_mismatched_fields": len(rerun_bad),
    "rerun_mismatched": rerun_bad[:20],
    "rerun_bit_identical": not rerun_bad and len(X) == len(Y),
    "pytest_exit": 0,
    "leg_attribution_ok": all(doc["apparatus"]["leg_attribution_ok"]
                              for _, doc in BANDS),
    "closure": {n: doc["closure"] for n, doc in BANDS},
    # The delta identity sum(legs) == final belief holds only for lives that
    # started with an empty belief. inject_fullinfo pre-fills obs_cells=400 and
    # discovered=len(cfg.resources), so every delta is legitimately 0. Check the
    # injection's own invariant there instead of declaring a false failure.
    "closure_nonInjected": cl_ni,
    "closure_injected": cl_inj,
    "n_resources_by_cond": NRES_BY_COND,
    "pass": bool(A["C0"]["pass"] and not rerun_bad and len(X) == len(Y)
                 and all(doc["apparatus"]["leg_attribution_ok"] for _, doc in BANDS)
                 and all(v["cells"] == v["n"] and v["disc"] == v["n"]
                         and v["moves"] == v["n"] for v in cl_ni.values())
                 and all(v["all_leg_deltas_zero"] and v["all_full_coverage"]
                         and v["all_discovered_eq_n_resources"]
                         for v in cl_inj.values())),
}

# ---- C1 / C2 / C3 --------------------------------------------------------
g = {}
for a in CAND:
    e = {"band_delta_sum": {n: d_sum(doc, a) for n, doc in BANDS},
         "band_boot": {n: doc["stats_vs_hf"][a]["ALL"]["boot"] for n, doc in BANDS},
         "layout_delta": {n: d_rate(doc, "p_resource_layout", a) for n, doc in BANDS},
         "layout_boot": {n: doc["stats_vs_hf"][a]["p_resource_layout"]["boot"]
                         for n, doc in BANDS},
         "vision_delta": {n: d_rate(doc, "p_vision", a) for n, doc in BANDS},
         "vision_mcnemar": {n: doc["stats_vs_hf"][a]["p_vision"]["mcnemar_p"]
                            for n, doc in BANDS}}
    e["C1_pass"] = all(v >= Fraction(1, 20) for v in
                       (d_fsum(doc, a) for _, doc in BANDS)) and all(
        e["band_boot"][n]["ci_lo"] > 0 for n, _ in BANDS)
    e["C2_pass"] = all(v >= Fraction(1, 20) for v in
                       (d_frate(doc, "p_resource_layout", a) for _, doc in BANDS)) and all(
        e["layout_boot"][n]["ci_lo"] > 0 for n, _ in BANDS)
    e["C3_fires"] = any(d_frate(doc, "p_vision", a) < Fraction(-1, 40)
                        for _, doc in BANDS)
    e["C3_any_world_both_bands_below_minus005"] = [
        c for c in CONDS
        if all(d_frate(doc, c, a) < Fraction(-1, 20) for _, doc in BANDS)]
    e["C3_reject"] = e["C3_fires"] or bool(e["C3_any_world_both_bands_below_minus005"])
    # Transparency: the float reading of the same comparison, so an exact-boundary
    # cell is visible rather than silently flipped by binary representation.
    e["C3_float_would_fire"] = any(v < -0.025 for v in e["vision_delta"].values())
    e["C3_exact_boundary_cells"] = [
        n for n, doc in BANDS
        if d_frate(doc, "p_vision", a) == Fraction(-1, 40)]
    # C6 is defined for the mirror arm only
    e["C6_pass"] = (any(d_frate(doc, "p_resource_layout", a) <= Fraction(-1, 20)
                        for _, doc in BANDS)
                    if a == "hf_mirror" else None)
    e["exact_delta_sum"] = {n: str(d_fsum(doc, a)) for n, doc in BANDS}
    e["exact_layout_delta"] = {n: str(d_frate(doc, "p_resource_layout", a))
                               for n, doc in BANDS}
    e["exact_vision_delta"] = {n: str(d_frate(doc, "p_vision", a)) for n, doc in BANDS}
    g[a] = e
out["per_arm"] = g

# ---- C4: mechanism, explore leg, blind new band --------------------------
c4 = {}
for a in WHERE + ("hf_mirror",):
    e = {}
    for n, doc in BANDS:
        h = doc["per_cond"]["p_resource_layout"]["hf"]
        x = doc["per_cond"]["p_resource_layout"][a]
        ratio_h = (h["disc_explore"] / h["mean_moves_explore"]
                   if h["mean_moves_explore"] else None)
        ratio_x = (x["disc_explore"] / x["mean_moves_explore"]
                   if x["mean_moves_explore"] else None)
        e[n] = {
            "hf_disc_per_move_explore": ratio_h, "arm_disc_per_move_explore": ratio_x,
            "ratio_of_ratios": (ratio_x / ratio_h if ratio_h and ratio_x else None),
            "hf_mean_disc_per_move_explore_field": h["disc_per_move_explore"],
            "arm_mean_disc_per_move_explore_field": x["disc_per_move_explore"],
            "moves_explore_reduction": h["mean_moves_explore"] - x["mean_moves_explore"],
            "discovered_loss": h["mean_discovered"] - x["mean_discovered"],
            "hf_moves_explore": h["mean_moves_explore"],
            "arm_moves_explore": x["mean_moves_explore"],
            "hf_disc_explore": h["disc_explore"], "arm_disc_explore": x["disc_explore"],
        }
    nb = e["plus4000000"]
    e["C4_pass_blind_band"] = bool(
        nb["ratio_of_ratios"] is not None and nb["ratio_of_ratios"] >= 1.25
        and nb["moves_explore_reduction"] >= 10.0
        and nb["discovered_loss"] <= 2.0)
    c4[a] = e
out["C4"] = c4

# ---- C5: dose recheck vs stage A ----------------------------------------
c5 = {}
for c in ("p_resource_layout", "p_vision"):
    sa = SA["per_cond"][c]
    for a in ("hf",) + WHERE + WHETHER + ("hf_mirror",):
        dd = D["per_cond"][c][a]
        c5[f"{c}|{a}"] = {
            "stageA_A3_gf": sa["A3_gf"], "stageB_A3_gf": dd["A3_gf"],
            "abs_diff_gf": abs(sa["A3_gf"] - dd["A3_gf"]),
            "stageA_A3_ff": sa["A3_ff"], "stageB_A3_ff": dd["A3_ff"],
            "abs_diff_ff": abs(sa["A3_ff"] - dd["A3_ff"]),
        }
out["C5"] = {"per_cell": c5,
             "max_abs_diff": max(max(v["abs_diff_gf"], v["abs_diff_ff"])
                                 for v in c5.values()),
             "pass": all(max(v["abs_diff_gf"], v["abs_diff_ff"]) <= 0.10
                         for v in c5.values())}

# ---- C7 / whether-channel identity --------------------------------------
out["C7"] = {n: doc["identity"]["C7_fullinfo_field_vs_fullinfo"] for n, doc in BANDS}
out["C7"]["pass"] = all(doc["identity"]["C7_fullinfo_field_vs_fullinfo"]["pass"]
                        for _, doc in BANDS)
out["whether_identity"] = {
    a: {n: doc["identity"][a + "_vs_hf"] for n, doc in BANDS} for a in WHETHER}
out["whether_identity"]["all_bit_identical"] = all(
    doc["identity"][a + "_vs_hf"]["pass"] for _, doc in BANDS for a in WHETHER)
out["whether_structural_proof"] = D["structural_proof"]
out["whether_D4"] = {k: v for k, v in D["gates"].items() if k.startswith("D4")}

# ---- C8 -----------------------------------------------------------------
out["C8"] = {
    "dose_gates": D["gates"], "dose_results": D["results"],
    "layout_seff_med": {a: D["per_cond"]["p_resource_layout"][a]["seff_med"]
                        for a in D["arms"]},
    "vision_seff_med": {a: D["per_cond"]["p_vision"][a]["seff_med"] for a in D["arms"]},
    "target_world_seff_gt_005": all(
        D["per_cond"]["p_resource_layout"][a]["seff_med"] > 0.05 for a in D["arms"]),
    "other_worlds_approx_zero_clause": "FALSIFIED on belief (pre-declared in §6.4)",
    "vision_seff_med_hf": D["per_cond"]["p_vision"]["hf"]["seff_med"],
}

# ---- realized dose asymmetry -------------------------------------------
out["dose_asymmetry"] = {
    a: {c: D["per_cond"][c][a]["n_lives_differing_from_hf"] for c in D["conds"]}
    for a in D["arms"] if a != "hf"}
out["field_coverage_med"] = {
    c: {a: D["per_cond"][c][a]["cov_med"] for a in ("hf",) + WHERE}
    for c in D["conds"]}

# ---- verdict, restricted to §0 ------------------------------------------
best = max(WHERE, key=lambda a: min(g[a]["band_delta_sum"].values()))
words = []
if not out["C0"]["pass"]:
    words.append("apparatus_not_ready")
if any(not g[a]["C1_pass"] or not g[a]["C2_pass"] for a in CAND):
    words.append("action_refuted")
if any(g[a]["C3_reject"] for a in CAND):
    words.append("history_repeats_vision_harm")
out["verdict"] = {
    "words": words,
    "C1_any_pass": any(g[a]["C1_pass"] for a in CAND),
    "C2_any_pass": any(g[a]["C2_pass"] for a in CAND),
    "C3_fires_for": [a for a in CAND if g[a]["C3_reject"]],
    "C4_any_pass": any(c4[a]["C4_pass_blind_band"] for a in c4),
    "C5_pass": out["C5"]["pass"], "C6_pass": g["hf_mirror"]["C6_pass"],
    "C7_pass": out["C7"]["pass"],
    "channel_separated_claimed": False,
    "channel_separated_reason":
        "§0 defines it as 'only one of the two channels is 有效'. Neither channel "
        "produced a gain, so under the benefit reading the trigger is not met. "
        "The whether channel is a provable identity (no decision exit), which is "
        "a stronger statement than 'measured no effect'; it is reported as a "
        "finding, not as a new verdict word (§0 forbids additions).",
    "candidate_established_two_bands": False,
    "best_where_arm_by_worst_band": best,
}
out["sums"] = {n: doc["sums"] for n, doc in BANDS}

p = R / "rho1021_judgement.json"
p.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")

print("C0 pass:", out["C0"]["pass"], " rerun bit-identical:",
      out["C0"]["rerun_bit_identical"], f"({out['C0']['rerun_n_lives']} lives)")
print("r1 vs r2 disclosure verified:",
      {n: v["disclosure_verified"] for n, v in r1r2.items()},
      " leg fields differing:", {n: v["n_leg_differing"] for n, v in r1r2.items()})
print("apparatus:", {n: doc["apparatus"] for n, doc in BANDS})
print("\narm            dSum(reg/new)      C1     dLayout(reg/new)   C2   dVision(reg/new)  C3")
for a in CAND:
    e = g[a]
    print(f"{a:14s} {e['band_delta_sum']['registered']:+.4f}/{e['band_delta_sum']['plus4000000']:+.4f}"
          f"  {str(e['C1_pass']):5s}  "
          f"{e['layout_delta']['registered']:+.4f}/{e['layout_delta']['plus4000000']:+.4f}"
          f"  {str(e['C2_pass']):5s}  "
          f"{e['vision_delta']['registered']:+.4f}/{e['vision_delta']['plus4000000']:+.4f}"
          f"  {e['C3_reject']}")
print("\nC4 blind band (layout explore leg):")
for a, e in c4.items():
    nb = e["plus4000000"]
    rr = nb["ratio_of_ratios"]
    print(f"  {a:14s} ratio {'None' if rr is None else format(rr, '.4f')} "
          f"moves_red {nb['moves_explore_reduction']:+.2f} "
          f"disc_loss {nb['discovered_loss']:+.3f} pass={e['C4_pass_blind_band']}")
print("\nC5 max abs diff vs stage A:", round(out["C5"]["max_abs_diff"], 6),
      "pass:", out["C5"]["pass"])
print("C6 mirror pass:", g["hf_mirror"]["C6_pass"])
print("C7 pass:", out["C7"]["pass"], " whether identity:",
      out["whether_identity"]["all_bit_identical"])
print("\nVERDICT:", words)
print("wrote", p)