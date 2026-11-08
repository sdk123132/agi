"""docs/460 derived: turn the pricing-scope scan into the numbers the doc quotes.

Inputs (read-only):
  results/pricing_scope_460_20261113.json   whole-life scan (near / best-net)
  results/breakpoint_probe_20261112.json    docs/448 rows -> break-step count
  results/oracle_depart_rows_20261113.json  docs/457 oracle_depart dose (coverage)

Chain: dose (share of all steps where the sign flips) -> ratio to the oracle_depart
dose -> dose-scaled expected delta (project convention: effects track dose,
docs/400 template v2) -> blocks needed to reach the 15-block MDE.

output: results/pricing_scope_460_derived_20261113.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"

# docs/456 registered (pre-run) block-level MDE for the 15-block design; docs/457
# reports the observed oracle_depart block effect. Quoted, not recomputed here.
MDE_15 = 0.0342
ORACLE_DELTA = -0.1052
ORACLE_COVERAGE = 0.574


def main() -> int:
    out_path = R / "pricing_scope_460_derived_20261113.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2

    scope = json.loads((R / "pricing_scope_460_20261113.json").read_text(encoding="utf-8"))
    probe = json.loads((R / "breakpoint_probe_20261112.json").read_text(encoding="utf-8"))["rows"]

    steps = scope["step_counts"]["all"]
    all_steps = steps["with_food"] + steps["no_food"]
    mis = steps["mispriced"]

    dead = [r for r in probe if not r["alive"]]
    with_food = [r["break"] for r in dead if r["break"] and r["break"]["d_steps"] is not None]
    mis_break = [b for b in with_food if b["net_inc"] > 0 and b["net_full"] <= 0]

    dose_all = mis / all_steps
    ratio = dose_all / ORACLE_COVERAGE
    scaled = ratio * ORACLE_DELTA
    blocks_for_scaled = 15 * (MDE_15 / abs(scaled)) ** 2 if scaled else None

    n_dead = scope["lives"]["deaths"]
    n_all = scope["lives"]["total"]
    loose_ceiling_pp = 100.0 * scope["lives"]["deaths_with_any_mispriced_step"] / n_all

    out = {
        "registry": "docs/460",
        "inputs": ["results/pricing_scope_460_20261113.json",
                   "results/breakpoint_probe_20261112.json"],
        "constants": {"MDE_15_blocks": MDE_15, "oracle_delta": ORACLE_DELTA,
                      "oracle_coverage": ORACLE_COVERAGE},
        "identity": scope["identity"],
        "dose": {
            "steps_total": all_steps, "steps_with_food": steps["with_food"],
            "mispriced_steps": mis,
            "share_of_all_steps": round(dose_all, 6),
            "share_of_food_steps": round(mis / steps["with_food"], 6),
            "deaths_with_any": scope["lives"]["deaths_with_any_mispriced_step"],
            "deaths_n": n_dead,
            "share_of_deaths": round(scope["lives"]["deaths_with_any_mispriced_step"] / n_dead, 4),
        },
        "break_point": {
            "deaths_with_food_at_break": len(with_food),
            "mispriced_at_break": len(mis_break),
            "note": "the step that defines docs/447-453's three-way split",
        },
        "dose_scaled": {
            "ratio_to_oracle_depart_dose": round(ratio, 4),
            "expected_delta": round(scaled, 5),
            "mde_15": MDE_15,
            "below_mde_factor": round(MDE_15 / abs(scaled), 1) if scaled else None,
            "blocks_needed_to_resolve": round(blocks_for_scaled) if blocks_for_scaled else None,
            "loose_ceiling_pp_if_every_affected_death_survived": round(loose_ceiling_pp, 2),
        },
        "note": "dose-scaled delta is an ordering heuristic (docs/400 v2: effect tracks dose), "
                "not a measured effect; the loose ceiling assumes every affected death is saved "
                "and is therefore not an estimate.",
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("identity: rows %d max|dev| %g" % (out["identity"]["rows_checked"], out["identity"]["max_abs_dev"]))
    print("dose: %d/%d steps = %.4f of all, %.4f of food steps; deaths %d/%d"
          % (mis, all_steps, dose_all, mis / steps["with_food"],
             scope["lives"]["deaths_with_any_mispriced_step"], n_dead))
    print("break point: %d mispriced of %d deaths with food"
          % (len(mis_break), len(with_food)))
    print("scaled: ratio %.4f -> %.5f | MDE %.4f = %.1fx | blocks ~%s | loose ceiling %.2fpp"
          % (ratio, scaled, MDE_15, MDE_15 / abs(scaled), round(blocks_for_scaled),
             loose_ceiling_pp))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
