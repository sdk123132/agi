"""Decide the phase-1 exit test from a perturbation-suite summary, by the book.

The verdict is computed, not narrated. Rules come from ``docs/09`` (E1-E4) and
its amendment R1 as interpreted in ``docs/14``:

* a family **passes** if the candidate's survival is >= 20% above A's *and* the
  95% CI of the difference excludes 0, or if the pre-registered significance
  test is significant after Holm correction;
* a family **fails** only when the 95% CI upper bound is below the 20% effect
  size, i.e. the data excludes a pass-worthy effect;
* otherwise the family is **indeterminate** — the honest answer at the sample
  size actually run — and the exit test cannot be declared passed. An
  indeterminate family is not a pass: the registered decision rule requires
  positive evidence.

The worst-family reading decides, not the average.

Usage:
    .venv\\Scripts\\python.exe scripts\\phase1_exit_verdict.py
    .venv\\Scripts\\python.exe scripts\\phase1_exit_verdict.py --summary results/phase1_perturbations_v2/summary.json
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
Z = 1.959963985
EFFECT_THRESHOLD = 0.20
ZERO_EFFORT_FLOOR = 50.0


def verdict_for(candidate: dict, reflex: dict) -> dict[str, object]:
    delta = candidate["mean_steps"] - reflex["mean_steps"]
    n_candidate = candidate.get("episodes", 80)
    n_reflex = reflex.get("episodes", 80)
    se = math.sqrt(
        candidate.get("sd_steps", 0.0) ** 2 / n_candidate
        + reflex.get("sd_steps", 0.0) ** 2 / n_reflex
    )
    low, high = delta - Z * se, delta + Z * se
    target = EFFECT_THRESHOLD * reflex["mean_steps"]
    relative = delta / reflex["mean_steps"] if reflex["mean_steps"] else 0.0
    if relative >= EFFECT_THRESHOLD and low > 0:
        verdict = "pass"
    elif high < target:
        verdict = "fail"
    else:
        verdict = "indeterminate"
    return {
        "candidate": round(candidate["mean_steps"], 1),
        "reflex": round(reflex["mean_steps"], 1),
        "delta": round(delta, 1),
        "relative": round(relative, 4),
        "ci95": [round(low, 1), round(high, 1)],
        "effect_threshold_steps": round(target, 1),
        "verdict": verdict,
        "below_zero_effort_floor": candidate["mean_steps"] < ZERO_EFFORT_FLOOR,
        "food_ok": candidate.get("mean_energy_gained", 0.0)
        >= 0.8 * reflex.get("mean_energy_gained", 0.0),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--summary",
        default=str(PROJECT_ROOT / "results" / "phase1_perturbations" / "summary.json"),
    )
    parser.add_argument(
        "--retest",
        default=None,
        help=(
            "higher-n re-test results that override indeterminate families; "
            "must be given explicitly, because a stale re-test file from a "
            "previous candidate would otherwise be applied to a new one"
        ),
    )
    args = parser.parse_args()

    summary = json.loads(Path(args.summary).read_text(encoding="utf-8"))["summary"]
    overrides = {}
    retest_path = Path(args.retest) if args.retest else None
    if retest_path is not None and retest_path.exists():
        for entry in json.loads(retest_path.read_text(encoding="utf-8"))["retests"]:
            overrides[entry["family"]] = entry
            overrides[entry["family"]]["_source"] = "retest"

    rows = []
    print(f"{'condition':20s}{'cand':>8}{'A':>8}{'rel':>9}{'CI95':>18}{'threshold':>11}  verdict")
    for condition, methods in summary.items():
        if condition in overrides:
            entry = overrides[condition]
            verdict = {
                "candidate": entry["candidate"]["mean_steps"],
                "reflex": entry["reflex"]["mean_steps"],
                "delta": entry["delta_steps"],
                "relative": entry["relative_gain"],
                "ci95": entry["ci95"],
                "effect_threshold_steps": round(EFFECT_THRESHOLD * entry["reflex"]["mean_steps"], 1),
                "verdict": entry["verdict"],
                "below_zero_effort_floor": entry["candidate"]["mean_steps"] < ZERO_EFFORT_FLOOR,
                "food_ok": entry["candidate"]["mean_energy_gained"]
                >= 0.8 * entry["reflex"]["mean_energy_gained"],
                "source": f"retest n={entry['episodes_per_method']}",
            }
        else:
            verdict = verdict_for(methods["candidate"], methods["reflex"])
            verdict["source"] = "n=80"
        verdict["condition"] = condition
        rows.append(verdict)
        print(
            f"{condition:20s}{verdict['candidate']:>8.1f}{verdict['reflex']:>8.1f}"
            f"{verdict['relative']:>8.1%}{str(verdict['ci95']):>18}"
            f"{verdict['effect_threshold_steps']:>11.1f}  {verdict['verdict'].upper()}"
            f"  ({verdict['source']})"
        )

    passed = [row for row in rows if row["verdict"] == "pass"]
    failed = [row for row in rows if row["verdict"] == "fail"]
    indeterminate = [row for row in rows if row["verdict"] == "indeterminate"]
    floor_violations = [row for row in rows if row["below_zero_effort_floor"]]
    food_failures = [row for row in rows if not row["food_ok"]]

    print()
    print(f"pass {len(passed)}/{len(rows)}  fail {len(failed)}  indeterminate {len(indeterminate)}")
    if failed:
        print("failed families: " + ", ".join(row["condition"] for row in failed))
    if indeterminate:
        print("indeterminate families: " + ", ".join(row["condition"] for row in indeterminate))
    if floor_violations:
        print("below the zero-effort floor: " + ", ".join(row["condition"] for row in floor_violations))
    if food_failures:
        print("food acquisition regressed: " + ", ".join(row["condition"] for row in food_failures))

    exit_passed = not failed and not indeterminate and not floor_violations and not food_failures
    print()
    print("PHASE-1 EXIT: " + ("PASSED" if exit_passed else "NOT PASSED"))
    if not exit_passed:
        print(
            "reason: the registered rule decides on the worst family and requires positive "
            "evidence; indeterminate families are not passes."
        )
    return 0 if exit_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
