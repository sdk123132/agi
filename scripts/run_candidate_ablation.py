"""Run the phase-1 candidate, its three ablations, and the phase-0 baselines.

Everything here is measured on the registered evaluation protocol: world seeds
0-79, horizon 300, one fixed agent random stream, the controller seeing only its
own ``Observation``. The three ablation rows turn one component off at a time.

The script also evaluates the five ``docs/06`` §6 gates and prints them, because
a candidate report that says "better" without saying which registered gate it
cleared is not a result. The statistics are implemented here (Welch t, 10 000
resample permutation test, one-sided Fisher, Mann-Whitney U, Holm correction)
so the run needs nothing beyond the standard library.

Usage:
    .venv\\Scripts\\python.exe scripts\\run_candidate_ablation.py
    .venv\\Scripts\\python.exe scripts\\run_candidate_ablation.py --seeds 80
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import sys
import tempfile

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.agents import build_controller  # noqa: E402
from viability_agi.candidate import (  # noqa: E402
    DEFAULT_FORAGE_THRESHOLD,
    DEFAULT_TRAIN_BUDGET,
    train_candidate,
)
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.episode import make_world, run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.rl_agent import train_q_learning  # noqa: E402
from viability_agi.stats import (  # noqa: E402
    fisher_greater,
    holm,
    mann_whitney,
    permutation_p,
    welch_t,
)
from viability_agi.world_model import train_world_model  # noqa: E402

AGENT_SEED = 0

# docs/06 §6 registered thresholds.
GATE_MEAN_STEPS = 234.1
GATE_SURVIVALS = 32  # of 80
GATE_FORAGES = 72.1  # docs/06 v1.2 gate, superseded by v1.3 §0.1 (audit only)
GATE_ENERGY_GAINED = 221.3  # docs/06 v1.3: 80% of A's 276.6 energy gained
GATE_DISTINCT_RESOURCES = 9  # docs/06 v1.3: 80% of A's 11.1 distinct resources
GATE_TRAIN_STEPS = 470_000
BASELINE_A_STEPS = 180.1
BASELINE_A_SURVIVALS = 20  # of 80
BASELINE_A_FORAGES = 90.1

CANDIDATE_VARIANTS = (
    ("candidate", {}),
    ("candidate-nomemory", {"use_memory": False}),
    ("candidate-noconstraint", {"use_constraint": False}),
    ("candidate-noupdate", {"use_online_update": False}),
)

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=80)
    parser.add_argument("--horizon", type=int, default=300)
    parser.add_argument("--candidate-steps", type=int, default=DEFAULT_TRAIN_BUDGET)
    parser.add_argument("--forage-threshold", type=float, default=DEFAULT_FORAGE_THRESHOLD)
    parser.add_argument("--q-episodes", type=int, default=8000)
    parser.add_argument("--plan-episodes", type=int, default=19200)
    parser.add_argument("--cplus-episodes", type=int, default=2490)
    parser.add_argument(
        "--holdout", default="80:120",
        help="start:stop of the held-out world seeds used for docs/06 §6 gate 5",
    )
    parser.add_argument("--out", default=str(PROJECT_ROOT / "results" / "phase1_candidate"))
    parser.add_argument(
        "--skip-baselines", action="store_true",
        help="reuse the registered baseline numbers instead of retraining A/B/C/C+",
    )
    parser.add_argument("--no-log", action="store_true", help="skip candidate event logs")
    return parser.parse_args()

# -- measurement ------------------------------------------------------------
def _episode(agent, seed: int, horizon: int, path: Path | None) -> dict:
    log = None
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        log = JsonlEventLog(path, agent_id=path.stem)
    result = run_episode(ViabilityEnv(make_world(seed)), agent, horizon, log)
    record = result.to_dict()
    record["log_verified"] = log.verify() if log is not None else "not_logged"
    # ``resources_consumed`` counts forage *events*; a resource nibbled down one
    # energy at a time produces dozens of them. Counting distinct resource ids
    # as well makes that difference visible instead of hiding it in one number.
    record["distinct_resources"] = (
        len({
            item["payload"]["info"]["consumed_resource_id"]
            for item in log.read()
            if item["event_type"] == "step"
            and item["payload"]["info"]["consumed_resource_id"] is not None
        })
        if log is not None else None
    )
    return record


def measure(agent, seeds: list[int], horizon: int, log_dir: Path | None, name: str) -> list[dict]:
    if log_dir is not None:
        return [
            _episode(agent, seed, horizon, log_dir / f"{name}-seed{seed}.jsonl")
            for seed in seeds
        ]
    runs = []
    with tempfile.TemporaryDirectory() as scratch:
        for seed in seeds:
            runs.append(
                _episode(agent, seed, horizon, Path(scratch) / f"{name}-{seed}.jsonl")
            )
    return runs


def summarise(runs: list[dict]) -> dict[str, object]:
    steps = [float(run["steps"]) for run in runs]
    forages = [float(run["resources_consumed"]) for run in runs]
    distinct = [run.get("distinct_resources") for run in runs]
    return {
        "episodes": len(runs),
        "survived": sum(1 for run in runs if run["survived"]),
        "mean_steps": round(statistics.fmean(steps), 1),
        "sd_steps": round(statistics.pstdev(steps), 1),
        "mean_forages": round(statistics.fmean(forages), 1),
        "max_forages": max(forages) if forages else 0,
        "mean_distinct_resources": (
            round(statistics.fmean(distinct), 1)
            if distinct and all(value is not None for value in distinct)
            else None
        ),
        "mean_energy_gained": round(
            statistics.fmean(float(run["energy_gained"]) for run in runs), 1
        ),
        "mean_damage": round(
            statistics.fmean(float(run["damage_taken"]) for run in runs), 1
        ),
        "mean_distance": round(
            statistics.fmean(float(run["distance_travelled"]) for run in runs), 1
        ),
        "mean_actions": {
            kind: round(
                statistics.fmean(float(run["action_counts"][kind]) for run in runs), 1
            )
            for kind in ("move", "forage", "rest")
        },
        "logs_verified": sum(1 for run in runs if run["log_verified"] is True),
        "steps": steps,
        "forage_counts": forages,
    }


def gates_for(name: str, candidate: dict, rival: dict) -> dict[str, object]:
    mean_test = welch_t(candidate["steps"], rival["steps"])
    permutation = permutation_p(candidate["steps"], rival["steps"])
    survived = fisher_greater(
        candidate["survived"], candidate["episodes"],
        rival["survived"], rival["episodes"],
    )
    forages = (
        mann_whitney(candidate["forage_counts"], rival["forage_counts"])
        if rival.get("forage_counts") and candidate.get("forage_counts")
        else None
    )
    return {
        "versus": name,
        "welch": mean_test,
        "permutation_p": permutation,
        "fisher_p": survived,
        "mann_whitney_forages": forages,
    }

def main() -> int:
    args = parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    seeds = list(range(args.seeds))
    start, _, stop = args.holdout.partition(":")
    holdout = list(range(int(start), int(stop)))
    log_dir = None if args.no_log else out_dir

    entries: dict[str, dict] = {}
    training: dict[str, object] = {}

    for name, overrides in CANDIDATE_VARIANTS:
        # Only the full candidate produces event logs; the ablations are there
        # for the table, and 320 log files is a lot of disk for no extra
        # evidence. The full candidate also writes its model update journal, so
        # every accepted and rolled-back version is on record.
        journal = None
        if name == "candidate":
            journal_path = out_dir / "candidate_model_updates.jsonl"
            journal_path.unlink(missing_ok=True)
            journal = JsonlEventLog(journal_path, agent_id="candidate-model")
        agent, report = train_candidate(
            args.candidate_steps,
            args.horizon,
            seed=AGENT_SEED,
            forage_threshold=args.forage_threshold,
            update_log=journal,
            **overrides,
        )
        runs = measure(
            agent, seeds, args.horizon,
            log_dir if name == "candidate" else None,
            name,
        )
        entries[name] = summarise(runs)
        training[name] = report.to_dict()
        if journal is not None:
            training[name]["update_journal"] = str(journal_path)
            training[name]["update_journal_verified"] = journal.verify()
            training[name]["update_journal_events"] = len(journal.read())

    for name, factory in (
        ("reflex", lambda: build_controller("reflex", make_world(0), seed=AGENT_SEED)),
        ("rest", lambda: build_controller("rest", make_world(0), seed=AGENT_SEED)),
    ):
        runs = measure(factory(), seeds, args.horizon, None, name)
        entries[name] = summarise(runs)

    if args.skip_baselines:
        # Reuse the registered phase-0 runs (same protocol: 80 worlds, horizon
        # 300) instead of retraining B and C, which cost a minute together and
        # cannot produce different numbers.
        def _registered(name: str, path: Path) -> dict:
            payload = json.loads(path.read_text("utf-8"))
            subset = [run for run in payload["runs"] if run["controller"] == name]
            if not subset:
                raise SystemExit(f"no {name} runs in {path}")
            return summarise(subset)

        base = PROJECT_ROOT / "results" / "phase0_baselines" / "summary.json"
        extra = PROJECT_ROOT / "results" / "phase0_planning_reflexcollected" / "summary.json"
        entries["qlearning"] = _registered("qlearning", base)
        entries["planning"] = _registered("planning", base)
        entries["planning-plus"] = _registered("planning", extra)
        training["qlearning"] = {"steps": 469_024, "source": "registered"}
        training["planning"] = {"steps": 450_658, "source": "registered"}
        training["planning-plus"] = {"steps": 448_458, "source": "registered"}
    else:
        agent, report = train_q_learning(args.q_episodes, args.horizon, seed=AGENT_SEED)
        runs = measure(agent, seeds, args.horizon, None, "qlearning")
        entries["qlearning"] = summarise(runs)

        training["qlearning"] = report.to_dict()

        agent, report = train_world_model(
            args.plan_episodes, args.horizon, seed=AGENT_SEED, depth=3, collector="uniform"
        )
        runs = measure(agent, seeds, args.horizon, None, "planning")
        entries["planning"] = summarise(runs)

        training["planning"] = report.to_dict()

        agent, report = train_world_model(
            args.cplus_episodes, args.horizon, seed=AGENT_SEED, depth=3, collector="reflex"
        )
        runs = measure(agent, seeds, args.horizon, None, "planning-plus")
        entries["planning-plus"] = summarise(runs)

        training["planning-plus"] = report.to_dict()

    # docs/06 §6 gate 5: direction consistency on a held-out world set that took
    # no part in any hyperparameter choice.
    holdout_agent, _ = train_candidate(
        args.candidate_steps, args.horizon, seed=AGENT_SEED,
        forage_threshold=args.forage_threshold,
    )
    holdout_candidate = summarise(measure(holdout_agent, holdout, args.horizon, None, "holdout-candidate"))
    holdout_reflex = summarise(
        measure(build_controller("reflex", make_world(0), seed=AGENT_SEED),
                holdout, args.horizon, None, "holdout-reflex")
    )

    # -- the registered gates ---------------------------------------------
    full = entries["candidate"]
    rivals = {
        "reflex": entries["reflex"],
        "qlearning": entries["qlearning"],
        "planning-plus": entries["planning-plus"],
    }
    comparisons = {
        name: gates_for(name, full, rival)
        for name, rival in rivals.items()
    }
    holm_welch = holm({name: item["welch"]["p"] for name, item in comparisons.items()})
    holm_permutation = holm({name: item["permutation_p"] for name, item in comparisons.items()})
    holm_fisher = holm({name: item["fisher_p"] for name, item in comparisons.items()})
    versus_a = comparisons["reflex"]

    gate_results = {
        "1_mean_steps": {
            "required": f">= {GATE_MEAN_STEPS} steps and Holm-adjusted Welch and permutation p < 0.05 vs A",
            "observed": full["mean_steps"],
            "welch_p_holm": round(holm_welch["reflex"], 6),
            "permutation_p_holm": round(holm_permutation["reflex"], 6),
            "passed": bool(
                full["mean_steps"] >= GATE_MEAN_STEPS
                and holm_welch["reflex"] < 0.05
                and holm_permutation["reflex"] < 0.05
            ),
        },
        "2_survived_to_horizon": {
            "required": f">= {GATE_SURVIVALS}/80 and one-sided Fisher p < 0.05 vs A",
            "observed": f"{full['survived']}/{full['episodes']}",
            "fisher_p": round(versus_a["fisher_p"], 6),
            "fisher_p_holm": round(holm_fisher["reflex"], 6),
            "passed": bool(
                full["survived"] >= GATE_SURVIVALS and versus_a["fisher_p"] < 0.05
            ),
        },
        "3_food_acquisition": {
            # docs/06 v1.3 §0.1: the old ">= 72.1 forage events" gate measures bite
            # granularity, not food intake — the world holds only 24 resources, so an
            # agent that takes a full 25-point bite logs at most 24 events.
            "required": (
                f">= {GATE_ENERGY_GAINED} energy gained and "
                f">= {GATE_DISTINCT_RESOURCES} distinct resources per episode"
            ),
            "observed": (
                f"{full['mean_energy_gained']} energy / "
                f"{full['mean_distinct_resources']} distinct resources"
            ),
            "energy_gained": full["mean_energy_gained"],
            "distinct_resources": full["mean_distinct_resources"],
            "forage_events_audit_only": full["mean_forages"],
            "old_v12_gate": f">= {GATE_FORAGES} forage events (superseded by docs/06 v1.3)",
            "passed": bool(
                full["mean_energy_gained"] >= GATE_ENERGY_GAINED
                and full["mean_distinct_resources"] >= GATE_DISTINCT_RESOURCES
            ),
        },
        "4_training_budget": {
            "required": f"<= {GATE_TRAIN_STEPS} environment interaction steps",
            "observed": training["candidate"]["steps"],
            "passed": bool(training["candidate"]["steps"] <= GATE_TRAIN_STEPS),
        },
        "5_held_out_worlds": {
            "required": "the same direction on held-out seeds 80-119",
            "candidate_mean_steps": holdout_candidate["mean_steps"],
            "reflex_mean_steps": holdout_reflex["mean_steps"],
            "candidate_survived": holdout_candidate["survived"],
            "reflex_survived": holdout_reflex["survived"],
            "passed": bool(
                holdout_candidate["mean_steps"] > holdout_reflex["mean_steps"]
                and holdout_candidate["survived"] > holdout_reflex["survived"]
            ),
        },
        "6_replay": {
            "required": "every candidate event log replays 100%",
            "observed": f"{full['logs_verified']}/{full['episodes']} logs verified",
            "logged": full["logs_verified"],
            "episodes": full["episodes"] if not args.no_log else 0,
            "note": (
                "not evaluated: run with --no-log"
                if args.no_log
                else "evaluated in this run"
            ),
            "passed": bool(
                not args.no_log and full["logs_verified"] == full["episodes"]
            ),
        },
    }

    report = {
        "protocol": {
            "world_seeds": seeds[0] if seeds else None,
            "world_seed_count": args.seeds,
            "horizon": args.horizon,
            "agent_seed": AGENT_SEED,
            "holdout_seeds": [holdout[0], holdout[-1]],
            "candidate_steps": args.candidate_steps,
            "forage_threshold": args.forage_threshold,
            "baselines_retrained": not args.skip_baselines,
        },
        "training": training,
        "summary": {name: {k: v for k, v in item.items() if k not in ("steps", "forage_counts")}
                    for name, item in entries.items()},
        "comparisons": comparisons,
        "holm": {
            "welch": {k: round(v, 6) for k, v in holm_welch.items()},
            "permutation": {k: round(v, 6) for k, v in holm_permutation.items()},
            "fisher": {k: round(v, 6) for k, v in holm_fisher.items()},
        },
        "holdout": {"candidate": holdout_candidate, "reflex": holdout_reflex},
        "gates": gate_results,
        "runs": {
            name: {"steps": item["steps"], "forages": item["forage_counts"]}
            for name, item in entries.items()
        },
    }
    path = out_dir / "ablation.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    _print_report(report)
    print(f"\nablation report: {path}")
    return 0

def _print_report(report: dict) -> None:
    training = report["training"]
    print(f"{'controller':<22}{'train steps':>12}{'survived':>10}{'steps':>8}{'sd':>7}"
          f"{'forages':>9}{'energy':>8}{'damage':>8}{'dist':>7}")
    print("-" * 91)
    for name, item in report["summary"].items():
        steps = training.get(name, {}).get("steps", 0)
        print(f"{name:<22}{steps:>12}{item['survived']:>7}/{item['episodes']:<3}"
              f"{item['mean_steps']:>8.1f}{item['sd_steps']:>7.1f}"
              f"{item['mean_forages']:>9.1f}{item['mean_energy_gained']:>8.1f}"
              f"{item['mean_damage']:>8.1f}{item['mean_distance']:>7.1f}")
    print("\ndocs/06 §6 gates")
    print("-" * 91)
    for name, gate in report["gates"].items():
        verdict = "PASS" if gate["passed"] else "FAIL"
        observed = gate.get("observed", gate.get("candidate_mean_steps"))
        print(f"{verdict:5s}{name:<26}{str(observed):>12}   required: {gate['required']}")

if __name__ == "__main__":
    raise SystemExit(main())
