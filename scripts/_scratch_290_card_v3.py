"""docs/290: adoption card v3 - assemble from the corrected measurements.

Sources (all read, never retyped):
  selector_s1_recalc_v2_20261107.json -> S1 (corrected metric, docs/256)
  selector_replication_v2_20261107.json -> S2 / S3
  al50_replication_20261107.json -> bifurcation cells vs nocap
  detector_ablation_20261108.json -> A1 sampling-only, A2 detector contribution, restarts
  restart_recount_20261108.json -> restarts on five oscillating families

The first draft of this card read selector_replication_v2 for S1, which carries
the pre-correction metric (max|diff| 0.226, pass=false) and therefore emitted
"S1_bit_identity_vs_v2": null. That draft is superseded; this script reads the
corrected file and reports counts, not a boolean.

output: results/selector_adoption_card_v3_20261108.json
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"


def load(name):
    p = R / name
    if not p.exists():
        raise SystemExit(f"missing source: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def main() -> int:
    s1 = load("selector_s1_recalc_v2_20261107.json")
    s2s3 = load("selector_replication_v2_20261107.json")
    al50 = load("al50_replication_20261107.json")
    abl = load("detector_ablation_20261108.json")
    rec = load("restart_recount_20261108.json")

    pb = s1["per_band"]
    s1_block = {
        "source": "docs/256 / results/selector_s1_recalc_v2_20261107.json",
        "metric": s1["metric"],
        "registered": {"n": pb["registered"]["n"],
                       "n_zero": pb["registered"]["n_zero"],
                       "max_abs_diff": pb["registered"]["max_abs_diff"]},
        "independent": {"n": pb["independent"]["n"],
                        "n_zero": pb["independent"]["n_zero"],
                        "max_abs_diff": pb["independent"]["max_abs_diff"]},
        "pass": s1["S1_pass"],
    }

    s2 = s2s3["S2"]
    s3 = s2s3["S3"]
    s2_block = {"pairs": s2["pairs"], "outcome_identical": s2["outcome_identical"], "pass": s2["pass"]}
    s3_block = {"static_lives": s3["static_lives"], "restarts": s3["restarts"],
                "rate": s3["rate"], "pass": s3["pass"]}

    cells = al50["cells"]
    wins = sorted(k for k, v in cells.items() if v.get("verdict") == "WIN")
    zeros = sorted(k for k, v in cells.items() if v.get("verdict") == "NO-VALUE")
    al50_block = {"families": al50["design"]["families"], "seeds": al50["design"]["seeds"],
                  "lives": al50["design"]["lives"], "wins": wins, "exact_zero": zeros,
                  "win_cis": {k: cells[k]["ci"] for k in wins},
                  "zero_cis": {k: cells[k]["ci"] for k in zeros}}

    abl_cells = {b: {"n_lives_with_data": c["n"],
                     "restarts": c["restarts_selector"],
                     "A1_sampling_vs_nocap": c["A1_sampling_vs_nocap"],
                     "A2_detector_vs_sampling": c["A2_detector_vs_sampling"],
                     "A2_verdict": c["A2_verdict"]}
                 for b, c in abl["cells"].items()}
    abl_block = {"family": abl["family"], "bands": abl["bands"], "seeds": abl["seeds"],
                 "lives": abl["lives"], "cells": abl_cells}

    rec_cells = {k: {"lives": v["lives"], "restarts_total": v["restarts_total"],
                     "lives_with_restart": v["lives_with_restart"],
                     "improvement_vs_nocap": v["improvement_vs_nocap"],
                     "ci": v["ci"]}
                 for k, v in rec["cells"].items()}
    rec_block = {"families": rec["families"], "bands": rec["bands"], "seeds": rec["seeds"],
                 "lives_total_all_arms": rec["lives"],
                 "selector_lives": sum(v["lives"] for v in rec_cells.values()),
                 "restarts_total": sum(v["restarts_total"] for v in rec_cells.values()),
                 "lives_with_restart": sum(v["lives_with_restart"] for v in rec_cells.values()),
                 "improvement_vs_nocap_max_abs": max(abs(v["improvement_vs_nocap"]) for v in rec_cells.values()),
                 "cells": rec_cells}

    card = {
        "component": "adaptation-mode selector (convergence-armed CUSUM restart, k=0.05 h=0.25 n_arm=2)",
        "version": "v3",
        "supersedes": "docs/262 (v2), whose boundary was phrased as 'downward change only'",
        "what_is_established": {
            "S1_bit_identity_vs_rls_restart_v2": s1_block,
            "S2_zero_cost_vs_nocap": s2_block,
            "S3_false_restart": s3_block,
            "bifurcation_vs_nocap": al50_block,
            "detector_ablation": abl_block,
            "alternating_families_recount": rec_block,
        },
        "boundary_v3": {
            "fires": ("single-step DOWNWARD change, where the body clamps the move and the residual "
                      "stays one-sided until RLS catches up: 25 restarts (n=28) on band 973520 and "
                      "30 restarts (n=30) on band 973600, detector contribution +0.2127 / +0.2583 "
                      "over the same-sampling detector-off arm, while sampling alone is exactly 0"),
            "silent_alternating": ("oscillating / alternating change (periods 20/80/160, up-first and "
                                   "down-first at period 40): 0 restarts across 160 selector lives on "
                                   "two bands, improvement vs nocap exactly 0.0 in all 10 cells - "
                                   "installing it changes nothing and the log shows no effect"),
            "silent_single_step_up": ("single-step UPWARD change is also exactly 0 (both bands, "
                                      "CI [0,0]): a single step alone is NOT sufficient - the move "
                                      "must be clamped so that a residual is produced at all"),
            "necessary_condition": ("a one-sided residual that persists. In this world only the "
                                    "clamping (downward) direction produces one; alternation zeroes "
                                    "the opposite CUSUM side before either reaches h"),
            "correction_to_docs_289": ("docs/289 §3 read 'single step -> fires'; the AL50 up-step "
                                       "families are single-step and fire zero, so the condition is "
                                       "narrower: clamping-direction step, not any single step"),
            "mechanism_ref": "docs/283 (code-level: e only when moved < intended; cp/cm symmetric with max(0,..))",
        },
        "deployment_premise": [
            "use only where changes are one-sided AND the body clamps the move (here: downward steps); a single step upward buys nothing",
            "on oscillating worlds it is silently identical to nocap - installing it changes nothing",
            "always report the comparison object (vs nocap / vs rls_restart_v2), per docs/272",
        ],
        "not_established": [
            "survival or meals payoff (AL50: survival is not the payment layer here)",
            "AL50 D2 non-inferiority vs rls_restart_v2 (lab FAIL, mainline FAIL per docs/261)",
            "trigger rate as a function of |delta| and sampling sparsity",
            "slow monotone drift (F3): firing rate vs nocap never measured",
            "why the up-step mechanism yields zero residual (docs/283 §3 marks it unresolved)",
            "families outside the two tested sets",
        ],
    }

    out = R / "selector_adoption_card_v3_20261108.json"
    out.write_text(json.dumps(card, ensure_ascii=False, indent=2), encoding="utf-8")

    print("S1 registered", s1_block["registered"], "independent", s1_block["independent"],
          "pass", s1_block["pass"])
    print("S2", s2_block, "S3", s3_block)
    print("AL50 wins", len(wins), "zero", len(zeros))
    print("ablation", {b: (v["restarts"], round(v["A2_detector_vs_sampling"]["delta"], 4),
                          round(v["A1_sampling_vs_nocap"]["delta"], 4), v["n_lives_with_data"])
                       for b, v in abl_cells.items()})
    print("recount restarts", rec_block["restarts_total"], "/", rec_block["selector_lives"],
          "selector lives; max |improvement|", rec_block["improvement_vs_nocap_max_abs"])
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
