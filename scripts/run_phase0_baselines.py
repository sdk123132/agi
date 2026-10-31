"""Compare phase-0 controllers on the frozen world and write a report."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.agents import build_controller  # noqa: E402
from viability_agi.candidate import DEFAULT_TRAIN_BUDGET as CANDIDATE_TRAIN_BUDGET  # noqa: E402
from viability_agi.candidate import DEFAULT_FORAGE_THRESHOLD, train_candidate  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.episode import (  # noqa: E402
    REWARD_ALIVE,
    REWARD_DAMAGE,
    REWARD_DEATH,
    REWARD_ENERGY,
    make_world,
    run_episode,
)
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.rl_agent import train_q_learning  # noqa: E402
from viability_agi.world_model import train_world_model  # noqa: E402

METRICS = (
    "steps",
    "resources_consumed",
    "energy_gained",
    "damage_taken",
    "distance_travelled",
    "energy",
    "integrity",
    "total_reward",
)

# The floor baseline's own RNG is not something that should vary with the world
# seed: each world seed is a different world, not a different agent.
AGENT_SEED = 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--controllers", default="rest,random,reflex,qlearning,planning")
    parser.add_argument("--seeds", type=int, default=10, help="number of seeds starting at 0")
    parser.add_argument("--horizon", type=int, default=300)
    parser.add_argument(
        "--q-episodes", type=int, default=8000,
        help="training episodes for baseline B (see docs/04 for the measured budget curve)",
    )
    parser.add_argument("--q-seed", type=int, default=0)
    parser.add_argument(
        "--plan-episodes", type=int, default=8000,
        help="training episodes for baseline C (see docs/04 for the measured budget curve)",
    )
    parser.add_argument("--plan-depth", type=int, default=3)
    parser.add_argument(
        "--plan-collector", default="uniform", choices=("uniform", "reflex", "planner"),
        help="behaviour policy that collects baseline C's training data",
    )
    parser.add_argument(
        "--candidate-steps", type=int, default=CANDIDATE_TRAIN_BUDGET,
        help="environment interaction budget for the phase-1 candidate (docs/08)",
    )
    parser.add_argument(
        "--candidate-forage-threshold", type=float, default=DEFAULT_FORAGE_THRESHOLD,
        help="energy at or below which the candidate eats (calibrated in docs/08 §3)",
    )
    parser.add_argument("--out", default=str(PROJECT_ROOT / "results" / "phase0_baselines"))
    parser.add_argument("--no-log", action="store_true", help="skip per-episode event logs")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    names = [name.strip() for name in args.controllers.split(",") if name.strip()]

    training: dict[str, dict[str, float | int]] = {}
    shared = {}
    if "qlearning" in names:
        agent, report = train_q_learning(args.q_episodes, args.horizon, seed=args.q_seed)
        shared["qlearning"] = agent
        training["qlearning"] = report.to_dict()
    if "planning" in names:
        agent, report = train_world_model(
            args.plan_episodes,
            args.horizon,
            seed=args.q_seed,
            depth=args.plan_depth,
            collector=args.plan_collector,
        )
        shared["planning"] = agent
        training["planning"] = report.to_dict()
    if "candidate" in names:
        # Every accepted and rolled-back model update lands in its own
        # hash-chained event log; the per-step predicted_outcome carries the
        # model version so the evaluation logs show the same lineage.
        journal_path = out_dir / "candidate_model_updates.jsonl"
        journal_path.unlink(missing_ok=True)
        journal = JsonlEventLog(journal_path, agent_id="candidate-model")
        agent, report = train_candidate(
            args.candidate_steps,
            args.horizon,
            seed=args.q_seed,
            forage_threshold=args.candidate_forage_threshold,
            update_log=journal,
        )
        shared["candidate"] = agent
        training["candidate"] = {
            **report.to_dict(),
            "update_journal": str(journal_path),
            "update_journal_verified": journal.verify(),
        }
    for name, report in training.items():
        print(f"trained {name}: {report}")

    runs: list[dict[str, object]] = []
    for name in names:
        for seed in range(args.seeds):
            config = make_world(seed)
            env = ViabilityEnv(config)
            controller = shared.get(name) or build_controller(name, config, seed=AGENT_SEED)
            log = None
            if not args.no_log:
                path = out_dir / f"{name}-seed{seed}.jsonl"
                path.unlink(missing_ok=True)
                log = JsonlEventLog(path, agent_id=f"{name}-{seed}")
            result = run_episode(env, controller, args.horizon, log)
            record = result.to_dict()
            record["log_verified"] = log.verify() if log is not None else "not_logged"
            runs.append(record)

    summary = {
        "world_seeds": args.seeds,
        "horizon": args.horizon,
        "logged": not args.no_log,
        "reward_constants": {
            "alive": REWARD_ALIVE,
            "damage": REWARD_DAMAGE,
            "food": REWARD_ENERGY,
            "death": REWARD_DEATH,
        },
        "training": training,
        "runs": runs,
        "aggregate": _aggregate(runs, names),
    }
    summary_path = out_dir / "summary.json"
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    _print_table(runs, names, args.seeds, args.horizon)
    print(f"\nsummary: {summary_path}")


def _aggregate(runs: list[dict[str, object]], names: list[str]) -> dict[str, object]:
    aggregate: dict[str, object] = {}
    for name in names:
        subset = [run for run in runs if run["controller"] == name]
        means = {metric: round(statistics.fmean(float(run[metric]) for run in subset), 3) for metric in METRICS}
        deviations = {
            metric: round(statistics.pstdev([float(run[metric]) for run in subset]), 3)
            for metric in METRICS
        }
        aggregate[name] = {
            "episodes": len(subset),
            "survival_rate": round(
                statistics.fmean(float(bool(run["survived"])) for run in subset), 3
            ),
            "mean": means,
            "pstdev": deviations,
        }
    return aggregate


def _print_table(
    runs: list[dict[str, object]], names: list[str], seeds: int, horizon: int
) -> None:
    header = f"{'controller':<10}{'seed':>5}{'steps':>7}{'alive':>7}{'food':>6}{'dmg':>7}{'energy':>8}{'integrity':>11}"
    print(f"horizon={horizon} seeds={seeds}")
    print(header)
    print("-" * len(header))
    for run in runs:
        print(
            f"{run['controller']:<10}{run['seed']:>5}{run['steps']:>7}"
            f"{str(run['survived']):>7}{run['resources_consumed']:>6}"
            f"{float(run['damage_taken']):>7.1f}{float(run['energy']):>8.1f}"
            f"{float(run['integrity']):>11.1f}"
        )
    print("-" * len(header))
    for name in names:
        subset = [run for run in runs if run["controller"] == name]
        survived = sum(1 for run in subset if run["survived"])
        steps = statistics.fmean(float(run["steps"]) for run in subset)
        food = statistics.fmean(float(run["resources_consumed"]) for run in subset)
        print(
            f"{name:<10}{'all':>5}{steps:>7.1f}{f'{survived}/{len(subset)}':>7}"
            f"{food:>6.1f}"
        )


if __name__ == "__main__":
    main()


