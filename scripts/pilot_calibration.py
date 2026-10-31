"""Pilot sweeps that choose B's optimism and C's data collector.

Every world used here comes from a *training* band, never from the evaluation
seeds 0-9. The point is to pick hyperparameters before the registered
comparison, so that later nobody can claim the choice was made after seeing the
test numbers.

Bands used (all disjoint from the evaluation seeds and from each other):

* baseline B trains on 1000-8999, this pilot validates on 20000-20009;
* baseline C trains on 100000+, this pilot validates on 200000-200009.

Both validation bands sit strictly outside the training bands (a first version
used 2000-2009 and 101000-101009, which are *inside* the training ranges, so
those numbers were in-sample and had to be redone).

Usage:
    .venv\\Scripts\\python.exe scripts\\pilot_calibration.py [--episodes 8000]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.episode import make_world, run_episode  # noqa: E402
from viability_agi.candidate import DEFAULT_FORAGE_THRESHOLD, train_candidate  # noqa: E402
from viability_agi.rl_agent import (  # noqa: E402
    TRAIN_SEED_OFFSET as Q_TRAIN_SEED_OFFSET,
    train_q_learning,
)
from viability_agi.world_model import (  # noqa: E402
    TRAIN_SEED_OFFSET as PLAN_TRAIN_SEED_OFFSET,
    train_world_model,
)

Q_VALIDATION_SEEDS = range(20_000, 20_010)
PLAN_VALIDATION_SEEDS = range(200_000, 200_010)
# The candidate's own band: outside every registered training band and, like the
# two above, nowhere near the evaluation seeds 0-119.
CANDIDATE_VALIDATION_SEEDS = range(2_000_000, 2_000_030)
CANDIDATE_FORAGE_THRESHOLDS = (60.0, 70.0, 75.0, 82.0, 90.0)


def evaluate(agent, seeds) -> dict[str, float]:
    results = [run_episode(ViabilityEnv(make_world(seed)), agent, 300) for seed in seeds]
    return {
        "steps": round(statistics.fmean(result.steps for result in results), 2),
        "food": round(statistics.fmean(result.resources_consumed for result in results), 2),
        "survived": sum(1 for result in results if result.survived),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episodes", type=int, default=8000)
    parser.add_argument("--horizon", type=int, default=300)
    parser.add_argument("--out", default=str(PROJECT_ROOT / "results" / "pilot_calibration.json"))
    parser.add_argument(
        "--curve", action="store_true",
        help="also measure baseline B's interaction-budget curve on the held-out band",
    )
    parser.add_argument(
        "--candidate", action="store_true",
        help="also calibrate the phase-1 candidate's forage threshold (docs/08 §3)",
    )
    parser.add_argument(
        "--candidate-steps", type=int, default=200_000,
        help="interaction budget for each candidate calibration run",
    )
    parser.add_argument(
        "--forage-threshold", type=float, default=DEFAULT_FORAGE_THRESHOLD,
        help="candidate forage threshold used by the budget curve",
    )
    parser.add_argument(
        "--skip-baselines", action="store_true",
        help="skip the B and C sweeps (useful when only --candidate is wanted)",
    )
    args = parser.parse_args()

    report: dict[str, object] = {
        "episodes": args.episodes,
        "horizon": args.horizon,
        "q_validation_seeds": [min(Q_VALIDATION_SEEDS), max(Q_VALIDATION_SEEDS)],
        "plan_validation_seeds": [min(PLAN_VALIDATION_SEEDS), max(PLAN_VALIDATION_SEEDS)],
        "baseline_b": [],
        "baseline_c": [],
    }

    for initial_q in (() if args.skip_baselines else (0.0, 10.0, 20.0, 25.0, 30.0, 40.0)):
        agent, training = train_q_learning(
            args.episodes, args.horizon, initial_q=initial_q
        )
        entry = {
            "initial_q": initial_q,
            "train_steps": training.steps,
            "train_late_steps": round(training.late_mean_steps, 2),
            "states": training.states_visited,
            "validation": evaluate(agent, Q_VALIDATION_SEEDS),
        }
        report["baseline_b"].append(entry)
        print("B", entry)

    for collector in (() if args.skip_baselines else ("uniform", "reflex", "planner")):
        for depth in (2, 3):
            agent, training = train_world_model(
                args.episodes, args.horizon, depth=depth, collector=collector
            )
            entry = {
                "collector": collector,
                "depth": depth,
                "train_steps": training.steps,
                "train_late_steps": round(training.late_mean_steps, 2),
                "pairs": training.visited_state_actions,
                "validation": evaluate(agent, PLAN_VALIDATION_SEEDS),
            }
            report["baseline_c"].append(entry)
            print("C", entry)

    if args.curve and not args.skip_baselines:
        report["baseline_b_budget_curve"] = []
        for episodes in (1000, 3000, 8000, 20000):
            agent, training = train_q_learning(episodes, args.horizon)
            entry = {
                "episodes": episodes,
                "train_steps": training.steps,
                "train_late_steps": round(training.late_mean_steps, 2),
                "validation": evaluate(agent, Q_VALIDATION_SEEDS),
            }
            report["baseline_b_budget_curve"].append(entry)
            print("B-curve", entry)

    if args.candidate:
        # The candidate's only free number. Everything else in it (grid cell
        # size, refit interval, buffer capacities) is engineering, fixed in the
        # module. The threshold is swept on the candidate's own training band,
        # never on the evaluation seeds.
        report["candidate"] = {
            "validation_seeds": [
                min(CANDIDATE_VALIDATION_SEEDS), max(CANDIDATE_VALIDATION_SEEDS)
            ],
            "train_steps_budget": args.candidate_steps,
            "forage_threshold_sweep": [],
        }
        for threshold in CANDIDATE_FORAGE_THRESHOLDS:
            agent, training = train_candidate(
                args.candidate_steps, args.horizon, forage_threshold=threshold
            )
            entry = {
                "forage_threshold": threshold,
                "train_steps": training.steps,
                "train_mean_steps": round(training.mean_episode_steps, 2),
                "model_version": training.model_version,
                "model_rollbacks": training.model_rollbacks,
                "validation": evaluate(agent, CANDIDATE_VALIDATION_SEEDS),
            }
            report["candidate"]["forage_threshold_sweep"].append(entry)
            print("candidate", entry)

        # Budget curve at the calibrated threshold. The registered budget is the
        # one aligned with baselines B and C, not the best-validating one; this
        # curve is what shows that picking the best would be picking noise.
        report["candidate"]["budget_curve"] = []
        for budget in (100_000, 200_000, 300_000, 468_900):
            agent, training = train_candidate(
                budget, args.horizon, forage_threshold=args.forage_threshold
            )
            entry = {
                "budget_steps": budget,
                "train_steps": training.steps,
                "episodes": training.episodes,
                "validation": evaluate(agent, CANDIDATE_VALIDATION_SEEDS),
            }
            report["candidate"]["budget_curve"].append(entry)
            print("candidate-budget", entry)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\npilot report: {out}")
    print(
        "note: Q_TRAIN_SEED_OFFSET="
        f"{Q_TRAIN_SEED_OFFSET}, PLAN_TRAIN_SEED_OFFSET={PLAN_TRAIN_SEED_OFFSET}"
    )


if __name__ == "__main__":
    main()

