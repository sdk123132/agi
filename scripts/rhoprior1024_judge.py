"""docs/1024 judge: every number is read from the artifacts, nothing hand-typed.

Gates (docs/1024 §5.3, frozen before Stage B):
  C0 zero-drift (stageb C0 + rerun bit-identity + apparatus + closure +
     pytest exit + new-arm smoke == probe reading)
  C1 band sum >= +1/20 both bands AND paired-bootstrap ci_lo > 0 both bands
     (B=10000, seed=20261112, computed in the stageb runner)
  C2 target world p_resource_layout >= +1/20 both bands AND ci_lo > 0 both
  C3 harm: vision any band < -1/40 (Fraction), or any world both bands < -1/20
  C4 mechanism, blind band layout explore leg (verbatim docs/1021 judge
     inheritance): ratio_of_ratios >= 1.25, moves_explore_reduction >= 10.0,
     discovered_loss <= 2.0
  C6 discrimination: hf_pos_mirror on layout <= -1/20 on at least one band;
     mirror >= hf on both bands => fail
  C7 identity placebo: fullinfo_pos == fullinfo bit-for-bit

Verdict precedence (docs/1024 §5.3): C0 fail => apparatus_not_ready;
C3 => history_repeats_vision_harm; C1 or C2 fail => action_refuted;
C1&C2 pass but C4 fail => mechanism_unexplained; C1&C2&C4 pass but C6 fail
=> non_discriminative; all pass => candidate_established_two_bands.

Threshold comparisons use fractions.Fraction (docs/1021 lesson 3); the float
reading of every boundary cell is recorded alongside.

Run: .venv/Scripts/python.exe scripts/rhoprior1024_judge.py --pytest-exit 0
"""
import sys, json, argparse
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from viability_agi.perturbations import perturbed_world, SEED_BANDS  # noqa: E402

CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
BANDS = (("registered", "results/rhoprior1024_stageB_off0_r1.json"),
         ("plus4200000", "results/rhoprior1024_stageB_off4200000_r1.json"))
RERUN = "results/rhoprior1024_stageB_off0_r1_rerun.json"
PROBE = "results/rhoprior1024_probe.json"
CAND = ("hf_pos", "hf_pos_mirror")


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def fsum_delta(doc, a):
    """Exact band-sum delta as a Fraction: sum over worlds of (k_arm - k_hf)/n."""
    total = Fraction(0)
    for c in CONDS:
        pc = doc["per_cond"][c]
        total += Fraction(pc[a]["surv"] - pc["hf"]["surv"], pc["hf"]["n"])
    return total


def frate(doc, cond, a):
    pc = doc["per_cond"][cond]
    return Fraction(pc[a]["surv"] - pc["hf"]["surv"], pc["hf"]["n"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pytest-exit", type=int, default=None)
    args = ap.parse_args()
    out = {"doc": "docs/1024", "date": "2026-11-13",
           "date_note": "prereg docs/1024 landed 2026-11-12 (pre-midnight); "
                        "this judgement written 2026-11-13 (post-midnight), "
                        "both real local clock times",
           "pytest_exit": args.pytest_exit}
    docs = [(n, load(rel)) for n, rel in BANDS]
    rerun = load(RERUN)
    probe = load(PROBE)

    # ---- C0 -----------------------------------------------------------------
    reg = docs[0][1]
    X = {(r["cond"], r["seed"], r["arm"]): r for r in reg["per_life"]}
    Y = {(r["cond"], r["seed"], r["arm"]): r for r in rerun["per_life"]}
    rerun_bad = []
    for k in sorted(set(X) & set(Y)):
        for f in ("surv", "death_step", "n_actions", "end_energy",
                  "action_digest", "moves_total", "moves_explore",
                  "moves_harvest", "bites", "gained", "discovered",
                  "coverage_end", "blocks", "cells_by_leg", "disc_by_leg",
                  "moves_by_leg"):
            if X[k][f] != Y[k][f]:
                rerun_bad.append(f"{k}|{f}")
    # new-arm smoke: layout first-20 seeds, hf_pos vs hf differing lives must
    # equal the probe reading (deterministic reproduction)
    probe_layout = sum(1 for r in probe["rows"]
                       if r["cond"] == "p_resource_layout"
                       and r["diffs"]["hf_pos"]["differs"])
    base = 500
    sb_diff = sum(
        1 for i in range(20)
        if X[("p_resource_layout", base + i, "hf_pos")]["action_digest"]
        != X[("p_resource_layout", base + i, "hf")]["action_digest"])
    cl_ni = {"n": sum(1 for r in reg["per_life"] if r["arm"] not in ("fullinfo",
                                                                    "fullinfo_pos")),
             "cells": sum(r["closure_cells"] for r in reg["per_life"]
                          if r["arm"] not in ("fullinfo", "fullinfo_pos")),
             "disc": sum(r["closure_disc"] for r in reg["per_life"]
                         if r["arm"] not in ("fullinfo", "fullinfo_pos")),
             "moves": sum(r["closure_moves"] for r in reg["per_life"]
                          if r["arm"] not in ("fullinfo", "fullinfo_pos"))}
    cl_inj_rows = [r for r in reg["per_life"]
                   if r["arm"] in ("fullinfo", "fullinfo_pos")]
    nres = {}
    for c in CONDS:
        for i in range(80):
            nres[(c, SEED_BANDS[c][0] + i)] = None
    for (c, s) in nres:
        nres[(c, s)] = len(perturbed_world(c, s).resources)
    bad_nres = [f"{r['cond']}|{r['seed']}|{r['discovered']}!="
                f"{nres[(r['cond'], r['seed'])]}"
                for r in cl_inj_rows
                if r["discovered"] != nres[(r["cond"], r["seed"])]]
    cl_inj = {
        "n": len(cl_inj_rows),
        "all_leg_deltas_zero": all(
            sum(r["cells_by_leg"].values()) == 0
            and sum(r["disc_by_leg"].values()) == 0
            for r in cl_inj_rows),
        "all_full_coverage": all(r["coverage_end"] == 1.0
                                 for r in cl_inj_rows),
        "all_discovered_eq_n_resources": not bad_nres,
        "n_resources_note": "p_scarcity has 14, others 24 "
                            "(docs/1021 §6.6.6 third lesson)",
        "bad_nres": bad_nres[:10]}
    out["C0"] = {
        "registered": reg["C0"],
        "rerun_n_lives": len(Y), "rerun_n_mismatched_fields": len(rerun_bad),
        "rerun_mismatched": rerun_bad[:20],
        "rerun_bit_identical": not rerun_bad and len(X) == len(Y),
        "pytest_exit": args.pytest_exit,
        "leg_attribution_ok": reg["apparatus"]["leg_attribution_ok"],
        "max_spawn_leg_cells": reg["apparatus"]["max_spawn_leg_cells"],
        "closure_nonInjected": cl_ni,
        "closure_injected": cl_inj,
        "new_arm_smoke": {"probe_layout_differing_lives": probe_layout,
                          "stageb_layout_differing_lives": sb_diff,
                          "match": probe_layout == sb_diff},
        "pass": bool(reg["C0"]["pass"] and not rerun_bad and len(X) == len(Y)
                     and args.pytest_exit == 0
                     and reg["apparatus"]["leg_attribution_ok"]
                     and cl_ni["cells"] == cl_ni["n"]
                     and cl_ni["disc"] == cl_ni["n"]
                     and cl_ni["moves"] == cl_ni["n"]
                     and cl_inj["all_leg_deltas_zero"]
                     and cl_inj["all_full_coverage"]
                     and cl_inj["all_discovered_eq_n_resources"]
                     and probe_layout == sb_diff),
    }

    # ---- C1 / C2 / C3 / C6 (per candidate arm) ------------------------------
    per_arm = {}
    for a in CAND:
        e = {"band_delta_sum": {}, "band_boot_ci_lo": {},
             "layout_delta": {}, "layout_boot_ci_lo": {},
             "vision_delta": {}, "per_world_delta": {}}
        for n, doc in docs:
            e["band_delta_sum"][n] = fsum_delta(doc, a)
            e["band_boot_ci_lo"][n] = doc["stats_vs_hf"][a]["ALL"]["boot"]["ci_lo"]
            e["layout_delta"][n] = frate(doc, "p_resource_layout", a)
            e["layout_boot_ci_lo"][n] = doc["stats_vs_hf"][a][
                "p_resource_layout"]["boot"]["ci_lo"]
            e["vision_delta"][n] = frate(doc, "p_vision", a)
            e["per_world_delta"][n] = {
                c: {"exact": str(frate(doc, c, a)),
                    "float": float(frate(doc, c, a))} for c in CONDS}
        e["C1_pass"] = all(v >= Fraction(1, 20)
                           for v in e["band_delta_sum"].values()) and all(
            ci > 0 for ci in e["band_boot_ci_lo"].values())
        e["C2_pass"] = all(v >= Fraction(1, 20)
                           for v in e["layout_delta"].values()) and all(
            ci > 0 for ci in e["layout_boot_ci_lo"].values())
        e["C3_fires"] = any(v < Fraction(-1, 40)
                            for v in e["vision_delta"].values())
        e["C3_any_world_both_bands_below_minus_1_20"] = [
            c for c in CONDS
            if all(frate(doc, c, a) < Fraction(-1, 20) for _, doc in docs)]
        e["C3_reject"] = bool(e["C3_fires"]
                              or e["C3_any_world_both_bands_below_minus_1_20"])
        # transparency: float reading of the same comparisons
        e["C3_float_would_fire"] = any(
            float(v) < -0.025 for v in e["vision_delta"].values())
        e["C3_exact_boundary_cells"] = [
            n for n, doc in docs
            if frate(doc, "p_vision", a) == Fraction(-1, 40)]
        e["exact_band_delta_sum"] = {n: str(v)
                                     for n, v in e["band_delta_sum"].items()}
        e["exact_layout_delta"] = {n: str(v)
                                   for n, v in e["layout_delta"].items()}
        e["exact_vision_delta"] = {n: str(v)
                                   for n, v in e["vision_delta"].items()}
        # C6: mirror arm only
        if a == "hf_pos_mirror":
            e["C6_collapse_at_least_one_band"] = any(
                v <= Fraction(-1, 20) for v in e["layout_delta"].values())
            e["C6_mirror_ge_hf_both_bands"] = all(
                frate(doc, "p_resource_layout", a) >= 0 for _, doc in docs)
            e["C6_pass"] = (e["C6_collapse_at_least_one_band"]
                            and not e["C6_mirror_ge_hf_both_bands"])
        else:
            e["C6_pass"] = None
        per_arm[a] = e
    out["per_arm"] = per_arm

    # ---- C4 (blind band, layout explore leg; docs/1021 judge verbatim) ------
    nb = docs[1][1]["per_cond"]["p_resource_layout"]
    h = nb["hf"]
    # descriptive harvest-leg reference from per-life rows (registered band,
    # hf arm, layout): disc_by_leg.harvest / moves_by_leg.harvest. Caliber note:
    # docs/1020's 0.3558/0.3921 were measured on v014 with their own instrument.
    reg_rows = docs[0][1]["per_life"]
    hf_layout = [r for r in reg_rows
                 if r["cond"] == "p_resource_layout" and r["arm"] == "hf"]
    _dh = sum(r["disc_by_leg"]["harvest"] for r in hf_layout)
    _mh = sum(r["moves_by_leg"]["harvest"] for r in hf_layout)
    _de = sum(r["disc_by_leg"]["explore"] for r in hf_layout)
    _me = sum(r["moves_by_leg"]["explore"] for r in hf_layout)
    c4 = {}
    for a in CAND:
        x = nb[a]
        ratio_h = (h["disc_explore"] / h["mean_moves_explore"]
                   if h["mean_moves_explore"] else None)
        ratio_x = (x["disc_explore"] / x["mean_moves_explore"]
                   if x["mean_moves_explore"] else None)
        c4[a] = {
            "hf_disc_per_move_explore": ratio_h,
            "arm_disc_per_move_explore": ratio_x,
            "ratio_of_ratios": (ratio_x / ratio_h
                                if ratio_h and ratio_x else None),
            "moves_explore_reduction": (h["mean_moves_explore"]
                                        - x["mean_moves_explore"]),
            "discovered_loss": (h["mean_discovered"]
                                - x["mean_discovered"]),
            "hf_mean_discovered": h["mean_discovered"],
            "arm_mean_discovered": x["mean_discovered"],
            "hf_moves_explore": h["mean_moves_explore"],
            "arm_moves_explore": x["mean_moves_explore"],
            "hf_disc_explore": h["disc_explore"],
            "arm_disc_explore": x["disc_explore"],
            "harvest_leg_reference_disc_per_move": (
                _dh / _mh if _mh else None),
            "harvest_leg_reference_caliber_note": (
                "hf arm, registered band, layout, pooled per-life legs; "
                "docs/1020's 0.3558/0.3921 were v014 with their instrument"),
            "hf_explore_leg_pooled_disc_per_move_registered": (
                _de / _me if _me else None),
        }
        c4[a]["C4_pass_blind_band"] = bool(
            c4[a]["ratio_of_ratios"] is not None
            and c4[a]["ratio_of_ratios"] >= 1.25
            and c4[a]["moves_explore_reduction"] >= 10.0
            and c4[a]["discovered_loss"] <= 2.0)
    out["C4"] = c4

    # ---- C7 -----------------------------------------------------------------
    out["C7"] = {n: doc["identity"]["C7_fullinfo_pos_vs_fullinfo"]
                 for n, doc in docs}

    # ---- verdict (precedence frozen in docs/1024 §5.3) ----------------------
    c0 = out["C0"]["pass"]
    pos = per_arm["hf_pos"]
    c3 = pos["C3_reject"]
    c12 = pos["C1_pass"] and pos["C2_pass"]
    c4p = c4["hf_pos"]["C4_pass_blind_band"]
    c6p = per_arm["hf_pos_mirror"]["C6_pass"]
    if not c0:
        verdict = "apparatus_not_ready"
    elif c3:
        verdict = "history_repeats_vision_harm"
    elif not c12:
        verdict = "action_refuted"
    elif not c4p:
        verdict = "mechanism_unexplained"
    elif not c6p:
        verdict = "non_discriminative"
    else:
        verdict = "candidate_established_two_bands"
    out["verdict"] = verdict
    out["verdict_reasons"] = {
        "C0_pass": c0, "C1_pass_hf_pos": pos["C1_pass"],
        "C2_pass_hf_pos": pos["C2_pass"], "C3_reject": c3,
        "C4_pass_hf_pos": c4p, "C6_pass_hf_pos_mirror": c6p,
        "C7_pass": all(v["pass"] for v in out["C7"].values())}
    out["gate_readings"] = {
        "band_delta_sum": {n: str(v) for n, v in
                           pos["band_delta_sum"].items()},
        "band_boot_ci_lo": pos["band_boot_ci_lo"],
        "layout_delta": {n: str(v) for n, v in pos["layout_delta"].items()},
        "vision_delta": {n: str(v) for n, v in pos["vision_delta"].items()},
        "mirror_layout_delta": {n: str(v) for n, v in
                                per_arm["hf_pos_mirror"]["layout_delta"].items()},
        "C4_blind": {k: c4["hf_pos"][k] for k in
                     ("ratio_of_ratios", "moves_explore_reduction",
                      "discovered_loss")}}

    p = ROOT / "results/rhoprior1024_judgement.json"
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str),
                 encoding="utf-8")
    print("verdict:", verdict)
    print("reasons:", json.dumps(out["verdict_reasons"]))
    print("readings:", json.dumps(out["gate_readings"]))
    print("wrote", p)


if __name__ == "__main__":
    main()
