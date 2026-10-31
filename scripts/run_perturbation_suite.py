"""Phase-1 exit test: evaluate every controller under the registered perturbations.

Protocol (registered in ``docs/09`` before this script was first run):

* five controllers — A ``reflex``, B ``qlearning``, C ``planning``, D
  ``candidate``, and the ``rest`` zero-effort floor — all built exactly as
  ``scripts/run_phase0_baselines.py`` builds them (no-learning controllers take
  their body parameters from the world being evaluated; trained controllers are
  used as trained);
* seven conditions — the clean world (seeds 0-79) plus the six registered
  families, each on its own fixed seed band (``perturbations.seed_bands``);
* horizon 300, one fixed agent random stream, the controller sees only its own
  ``Observation``, nothing learns during evaluation;
* every episode is event-logged and the log records the family, so
  ``scripts/replay_event_log.py`` can rebuild the world from
  ``(world_seed, perturbation)`` and re-simulate it.

Training happens exactly once per learner, on clean worlds, with the registered
budgets and seeds: **no controller ever sees a perturbed world during training**
(``docs/09`` §3). Nothing here retunes a hyperparameter.

Usage:
    .venv\\Scripts\\python.exe scripts\\run_perturbation_suite.py
    .venv\\Scripts\\python.exe scripts\\run_perturbation_suite.py --seeds 4 --no-replay
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import sys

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
from viability_agi.perturbations import (  # noqa: E402
    get_family,
    list_families,
    perturbed_world,
    recovery_metrics,
    seed_band,
)
from viability_agi.replay import replay  # noqa: E402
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

CONTROLLERS = ("reflex", "qlearning", "planning", "candidate", "rest")

# docs/09 §7. Every number is registered, none is derived from a result.
EFFECT_SIZE_THRESHOLD = 0.20
ABSOLUTE_FLOOR_STEPS = 50.0  # docs/06 §3 zero-effort floor
FOOD_MARGIN = 0.80  # docs/06 §6 gate 3 (v1.3) 80% lines
ALPHA = 0.05

# docs/04 §5 / docs/06 §1 / docs/08 §5.1, used only as a consistency check on the
# clean condition: if these do not reproduce, the run is not comparable.
REGISTERED_CLEAN = {
    "reflex": {"mean_steps": 180.1, "survived": 20},
    "qlearning": {"mean_steps": 165.2, "survived": 2},
    "planning": {"mean_steps": 36.8, "survived": 0},
    "candidate": {"mean_steps": 239.2, "survived": 39},
    "rest": {"mean_steps": 50.0, "survived": 0},
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=80, help="worlds per condition")
    parser.add_argument("--horizon", type=int, default=300)
    parser.add_argument("--candidate-steps", type=int, default=DEFAULT_TRAIN_BUDGET)
    parser.add_argument("--forage-threshold", type=float, default=DEFAULT_FORAGE_THRESHOLD)
    parser.add_argument("--q-episodes", type=int, default=8000)
    parser.add_argument("--plan-episodes", type=int, default=19200)
    parser.add_argument(
        "--families", default=",".join(list_families()),
        help="comma-separated condition ids (default: all registered families)",
    )
    parser.add_argument(
        "--controllers", default=",".join(CONTROLLERS),
        help="comma-separated controller ids",
    )
    parser.add_argument(
        "--out", default=str(PROJECT_ROOT / "results" / "phase1_perturbations")
    )
    parser.add_argument(
        "--no-replay", action="store_true",
        help="skip the per-log replay verification (docs/09 §7 E4)",
    )
    return parser.parse_args()


# -- measurement ------------------------------------------------------------
def run_one(
    agent,
    condition: str,
    seed: int,
    horizon: int,
    path: Path,
) -> dict:
    """One logged episode plus every metric derived from its event log."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    log = JsonlEventLog(path, agent_id=path.stem)
    result = run_episode(
        ViabilityEnv(perturbed_world(condition, seed)),
        agent,
        horizon,
        log,
        perturbation=condition,
    )
    records = log.read()
    consumed = {
        item["payload"]["info"]["consumed_resource_id"]
        for item in records
        if item["event_type"] == "step"
        and item["payload"]["info"]["consumed_resource_id"] is not None
    }
    record = result.to_dict()
    record["condition"] = condition
    record["log_verified"] = log.verify()
    record["distinct_resources"] = len(consumed)
    record.update(recovery_metrics(records, horizon))
    return record


def build_agent(name: str, condition: str, seed: int, trained: dict):
    """Construct a controller exactly as scripts/run_phase0_baselines.py does."""
    if name in trained:
        return trained[name]
    return build_controller(name, perturbed_world(condition, seed), seed=AGENT_SEED)


def summarise(runs: list[dict]) -> dict[str, object]:
    steps = [float(run["steps"]) for run in runs]
    return {
        "episodes": len(runs),
        "survived": sum(1 for run in runs if run["survived"]),
        "survival_rate": round(
            statistics.fmean(1.0 if run["survived"] else 0.0 for run in runs), 3
        ),
        "mean_steps": round(statistics.fmean(steps), 1),
        "sd_steps": round(statistics.pstdev(steps), 1),
        "mean_energy_gained": round(
            statistics.fmean(float(run["energy_gained"]) for run in runs), 1
        ),
        "mean_distinct_resources": round(
            statistics.fmean(float(run["distinct_resources"]) for run in runs), 1
        ),
        "mean_forage_events": round(
            statistics.fmean(float(run["resources_consumed"]) for run in runs), 1
        ),
        "mean_damage": round(
            statistics.fmean(float(run["damage_taken"]) for run in runs), 1
        ),
        "mean_distance": round(
            statistics.fmean(float(run["distance_travelled"]) for run in runs), 1
        ),
        "mean_first_forage_step": round(
            statistics.fmean(float(run["first_forage_step"]) for run in runs), 1
        ),
        "mean_forages_first_50": round(
            statistics.fmean(float(run["forages_first_50"]) for run in runs), 2
        ),
        "mean_energy_at_step_50": round(
            statistics.fmean(float(run["energy_at_step_50"]) for run in runs), 1
        ),
        "mean_actions": {
            kind: round(
                statistics.fmean(float(run["action_counts"][kind]) for run in runs), 1
            )
            for kind in ("move", "forage", "rest")
        },
        "logs_verified": sum(1 for run in runs if run["log_verified"] is True),
        # kept for the statistics, stripped from the printed report
        "_steps": steps,
        "_energy_gained": [float(run["energy_gained"]) for run in runs],
        "_distinct": [float(run["distinct_resources"]) for run in runs],
        "_forage_events": [float(run["resources_consumed"]) for run in runs],
        "_first_forage": [float(run["first_forage_step"]) for run in runs],
        "_forages_first_50": [float(run["forages_first_50"]) for run in runs],
        "_energy_at_50": [float(run["energy_at_step_50"]) for run in runs],
    }


def compare(candidate: dict, rival: dict) -> dict[str, object]:
    return {
        "welch": welch_t(candidate["_steps"], rival["_steps"]),
        "permutation_p": permutation_p(candidate["_steps"], rival["_steps"]),
        "fisher_p": fisher_greater(
            candidate["survived"], candidate["episodes"],
            rival["survived"], rival["episodes"],
        ),
        "mann_whitney_forage_events_audit": mann_whitney(
            candidate["_forage_events"], rival["_forage_events"]
        ),
        "welch_first_forage": welch_t(candidate["_first_forage"], rival["_first_forage"]),
    }


def public(summary: dict) -> dict:
    return {key: value for key, value in summary.items() if not key.startswith("_")}


def gates(
    condition: str,
    candidate: dict,
    reflex: dict,
    rest: dict,
    comparisons: dict,
    holm_welch: dict,
    holm_permutation: dict,
    holm_fisher: dict,
    replay_report: dict | None,
) -> dict[str, object]:
    """docs/09 §7, applied to one family."""
    mean_candidate = candidate["mean_steps"]
    mean_reflex = reflex["mean_steps"]
    mean_rest = rest["mean_steps"]
    difference = mean_candidate - mean_reflex
    relative = None if mean_reflex == 0 else difference / mean_reflex
    welch_p = holm_welch[condition]
    permutation = holm_permutation[condition]
    significant = welch_p < ALPHA and permutation < ALPHA
    effect = relative is not None and relative >= EFFECT_SIZE_THRESHOLD
    relative_text = "n/a" if relative is None else f"{relative:+.2%}"
    e1 = bool(mean_candidate >= mean_reflex and (significant or effect))
    e2a = bool(mean_candidate >= mean_rest)
    e2b = bool(mean_candidate >= ABSOLUTE_FLOOR_STEPS)
    energy_ok = bool(
        candidate["mean_energy_gained"] >= FOOD_MARGIN * reflex["mean_energy_gained"]
    )
    distinct_ok = bool(
        candidate["mean_distinct_resources"]
        >= FOOD_MARGIN * reflex["mean_distinct_resources"]
    )
    e3 = bool(energy_ok and distinct_ok)
    if replay_report is None:
        e4 = None
    else:
        e4 = bool(
            replay_report["replayed"] == replay_report["episodes"]
            and replay_report["episodes"] > 0
        )
    return {
        "condition": condition,
        "mean_steps": {"candidate": mean_candidate, "reflex": mean_reflex, "rest": mean_rest},
        "difference_vs_reflex": round(difference, 1),
        "relative_vs_reflex": None if relative is None else round(relative, 4),
        "welch_p_holm": round(welch_p, 6),
        "permutation_p_holm": round(permutation, 6),
        "fisher_p_holm": round(holm_fisher[condition], 6),
        "E1_exceeds_reflex": {
            "required": (
                "mean_steps >= A and (Holm Welch & permutation p < 0.05 "
                "or relative effect >= 20%)"
            ),
            "observed": (
                f"{mean_candidate} vs {mean_reflex} (delta {difference:+.1f}, "
                f"relative {relative_text}), "
                f"Holm welch p={welch_p:.3g}, perm p={permutation:.3g}"
            ),
            "significant": significant,
            "effect_size_ok": effect,
            "passed": e1,
        },
        "E2a_not_below_measured_floor": {
            "required": "mean_steps >= rest controller measured on this family",
            "observed": f"{mean_candidate} vs floor {mean_rest}",
            "passed": e2a,
        },
        "E2b_absolute_floor": {
            "required": f"mean_steps >= {ABSOLUTE_FLOOR_STEPS}",
            "observed": mean_candidate,
            "passed": e2b,
        },
        "E3_food_not_regressed": {
            "required": (
                f"energy_gained >= {FOOD_MARGIN:.0%} of A and "
                f"distinct_resources >= {FOOD_MARGIN:.0%} of A"
            ),
            "observed": (
                f"energy {candidate['mean_energy_gained']} vs "
                f"{reflex['mean_energy_gained']}; distinct "
                f"{candidate['mean_distinct_resources']} vs "
                f"{reflex['mean_distinct_resources']}"
            ),
            "energy_ok": energy_ok,
            "distinct_ok": distinct_ok,
            "passed": e3,
        },
        "E4_replay": {
            "required": "every episode log of this family replays 100%",
            "observed": replay_report,
            "passed": e4,
        },
        "recovery": {
            "candidate": {
                "first_forage_step": candidate["mean_first_forage_step"],
                "forages_first_50": candidate["mean_forages_first_50"],
                "energy_at_step_50": candidate["mean_energy_at_step_50"],
            },
            "reflex": {
                "first_forage_step": reflex["mean_first_forage_step"],
                "forages_first_50": reflex["mean_forages_first_50"],
                "energy_at_step_50": reflex["mean_energy_at_step_50"],
            },
            "rest": {
                "first_forage_step": rest["mean_first_forage_step"],
                "forages_first_50": rest["mean_forages_first_50"],
                "energy_at_step_50": rest["mean_energy_at_step_50"],
            },
        },
        "comparison": comparisons,
    }


def main() -> int:
    args = parse_args()
    out_dir = Path(args.out)
    log_root = out_dir / "logs"
    out_dir.mkdir(parents=True, exist_ok=True)
    conditions = [item.strip() for item in args.families.split(",") if item.strip()]
    names = [item.strip() for item in args.controllers.split(",") if item.strip()]
    for condition in conditions:
        get_family(condition)
    horizon = args.horizon

    print(f"conditions: {conditions}")
    print(f"controllers: {names}")
    print(f"horizon {horizon}, agent seed {AGENT_SEED}, worlds per condition {args.seeds}")

    # -- training (clean worlds only, registered budgets, once per learner) --
    trained: dict[str, object] = {}
    training: dict[str, object] = {}
    if "qlearning" in names:
        agent, report = train_q_learning(args.q_episodes, horizon, seed=AGENT_SEED)
        trained["qlearning"] = agent
        training["qlearning"] = report.to_dict()
        print(f"trained qlearning: {training['qlearning']['steps']} interaction steps")
    if "planning" in names:
        agent, report = train_world_model(
            args.plan_episodes, horizon, seed=AGENT_SEED, depth=3, collector="uniform"
        )
        trained["planning"] = agent
        training["planning"] = report.to_dict()
        print(f"trained planning: {training['planning']['steps']} interaction steps")
    if "candidate" in names:
        journal_path = out_dir / "candidate_model_updates.jsonl"
        journal_path.unlink(missing_ok=True)
        journal = JsonlEventLog(journal_path, agent_id="candidate-model")
        agent, report = train_candidate(
            args.candidate_steps,
            horizon,
            seed=AGENT_SEED,
            forage_threshold=args.forage_threshold,
            update_log=journal,
        )
        trained["candidate"] = agent
        training["candidate"] = {
            **report.to_dict(),
            "update_journal": str(journal_path),
            "update_journal_verified": journal.verify(),
        }
        print(f"trained candidate: {training['candidate']['steps']} interaction steps")

    # -- evaluation --------------------------------------------------------
    runs: dict[str, dict[str, list[dict]]] = {}
    for condition in conditions:
        band = list(seed_band(condition))[: args.seeds]
        runs[condition] = {}
        for name in names:
            cell = []
            for seed in band:
                agent = build_agent(name, condition, seed, trained)
                cell.append(
                    run_one(
                        agent,
                        condition,
                        seed,
                        horizon,
                        log_root / condition / f"{name}-seed{seed}.jsonl",
                    )
                )
            runs[condition][name] = cell
            print(f"  {condition:20s} {name:10s} done ({len(cell)} worlds)")

    summary = {
        condition: {name: summarise(cell) for name, cell in per.items()}
        for condition, per in runs.items()
    }

    # -- replay verification (docs/09 §7 E4) -------------------------------
    replay_reports: dict[str, dict] = {}
    if not args.no_replay:
        for condition in conditions:
            paths = sorted((log_root / condition).glob("*.jsonl"))
            verified = 0
            for path in paths:
                report = replay(path)
                if report["kind"] == "episode" and report["chain_verified"] and report["replayed"]:
                    verified += 1
            replay_reports[condition] = {"episodes": len(paths), "replayed": verified}
            print(f"  replay {condition:20s} {verified}/{len(paths)}")

    # -- comparisons and gates --------------------------------------------
    results = {}
    if "candidate" in names and "reflex" in names and "rest" in names:
        comparisons = {
            condition: compare(summary[condition]["candidate"], summary[condition]["reflex"])
            for condition in conditions
        }
        holm_welch = holm({
            condition: comparisons[condition]["welch"]["p"] for condition in conditions
        })
        holm_permutation = holm({
            condition: comparisons[condition]["permutation_p"] for condition in conditions
        })
        holm_fisher = holm({
            condition: comparisons[condition]["fisher_p"] for condition in conditions
        })
        for condition in conditions:
            results[condition] = gates(
                condition,
                summary[condition]["candidate"],
                summary[condition]["reflex"],
                summary[condition]["rest"],
                comparisons[condition],
                holm_welch,
                holm_permutation,
                holm_fisher,
                replay_reports.get(condition),
            )

    # -- the two report 口径 and the registered verdict rule ---------------
    verdict = {}
    if results:
        judgeable = [item for item in results.values() if item["E4_replay"]["passed"] is not False]
        failing = [
            condition
            for condition, item in results.items()
            if not (
                item["E1_exceeds_reflex"]["passed"]
                and item["E2a_not_below_measured_floor"]["passed"]
                and item["E2b_absolute_floor"]["passed"]
                and item["E3_food_not_regressed"]["passed"]
                and item["E4_replay"]["passed"] is not False
            )
        ]
        below_floor = [
            condition
            for condition, item in results.items()
            if not item["E2a_not_below_measured_floor"]["passed"]
        ]
        food_regressed = [
            condition
            for condition, item in results.items()
            if not item["E3_food_not_regressed"]["passed"]
        ]
        relative = {
            condition: item["relative_vs_reflex"] for condition, item in results.items()
        }
        numeric = {
            condition: value for condition, value in relative.items() if value is not None
        }
        verdict = {
            "average_口径": {
                "mean_relative_gain_vs_reflex": (
                    round(statistics.fmean(numeric.values()), 4) if numeric else None
                ),
                "mean_steps_candidate": round(
                    statistics.fmean(item["mean_steps"]["candidate"] for item in results.values()), 1
                ),
                "mean_steps_reflex": round(
                    statistics.fmean(item["mean_steps"]["reflex"] for item in results.values()), 1
                ),
            },
            "worst_family_口径": {
                "min_relative_gain_vs_reflex": min(numeric.values()) if numeric else None,
                "condition_of_min": (
                    min(numeric, key=lambda key: numeric[key]) if numeric else None
                ),
                "min_mean_steps_candidate": min(
                    item["mean_steps"]["candidate"] for item in results.values()
                ),
            },
            "failing_conditions": failing,
            "judgeable_conditions": [item["condition"] for item in judgeable],
            "below_measured_floor": below_floor,
            "food_regressed": food_regressed,
            "recommendation": _recommend(failing, below_floor, food_regressed, results),
        }

    clean_check = {}
    if "clean" in summary:
        clean_check = {
            name: {
                "registered": REGISTERED_CLEAN.get(name),
                "observed": {
                    "mean_steps": summary["clean"][name]["mean_steps"],
                    "survived": summary["clean"][name]["survived"],
                },
                "matches_registered": (
                    REGISTERED_CLEAN.get(name) is not None
                    and summary["clean"][name]["mean_steps"] == REGISTERED_CLEAN[name]["mean_steps"]
                    and summary["clean"][name]["survived"] == REGISTERED_CLEAN[name]["survived"]
                ),
            }
            for name in names
            if name in REGISTERED_CLEAN
        }

    report = {
        "protocol": {
            "preregistration": "docs/09_阶段1扰动实验预注册.md v1.0",
            "conditions": conditions,
            "controllers": names,
            "worlds_per_condition": args.seeds,
            "horizon": horizon,
            "agent_seed": AGENT_SEED,
            "seed_bands": {condition: [seed_band(condition).start, seed_band(condition)[-1]]
                           for condition in conditions},
            "candidate_steps": args.candidate_steps,
            "forage_threshold": args.forage_threshold,
            "perturbation_visible_in_training": [],
            "replay_verified_in_run": not args.no_replay,
        },
        "training": training,
        "summary": {condition: {name: public(cell) for name, cell in per.items()}
                    for condition, per in summary.items()},
        "raw": {
            condition: {
                name: {
                    "steps": cell["_steps"],
                    "energy_gained": cell["_energy_gained"],
                    "distinct_resources": cell["_distinct"],
                    "first_forage_step": cell["_first_forage"],
                    "forages_first_50": cell["_forages_first_50"],
                    "energy_at_step_50": cell["_energy_at_50"],
                }
                for name, cell in per.items()
            }
            for condition, per in summary.items()
        },
        "gates": results,
        "verdict": verdict,
        "clean_condition_consistency": clean_check,
    }
    path = out_dir / "summary.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    _print_report(report)
    print(f"\nsummary: {path}")
    return 0


def _recommend(failing: list[str], below_floor: list[str], food_regressed: list[str], results) -> dict:
    """docs/09 §8.2, applied literally."""
    if not failing:
        verdict = "enter_phase2"
        reason = "all registered criteria hold on every family (worst-family reading included)"
    elif below_floor:
        verdict = "terminate"
        reason = f"candidate is at or below the do-nothing floor on {below_floor}"
    elif food_regressed:
        verdict = "terminate"
        reason = f"food acquisition regressed on {food_regressed} (survival bought by eating less)"
    elif len(failing) >= 3:
        verdict = "terminate"
        reason = f"{len(failing)} families failed: {failing}"
    else:
        verdict = "repair"
        reason = f"{len(failing)} families failed: {failing}"
    return {"verdict": verdict, "reason": reason, "failing": failing}


def _print_report(report: dict) -> None:
    print("\nper-family summary (mean over worlds)")
    header = (
        f"{'condition':<20}{'controller':<11}{'steps':>8}{'sd':>7}{'alive':>8}"
        f"{'energy':>8}{'distinct':>9}{'dmg':>6}{'1stfood':>9}{'f50':>5}{'E@50':>7}"
    )
    print(header)
    print("-" * len(header))
    for condition, per in report["summary"].items():
        for name, cell in per.items():
            print(
                f"{condition:<20}{name:<11}{cell['mean_steps']:>8.1f}{cell['sd_steps']:>7.1f}"
                f"{cell['survived']:>5}/{cell['episodes']:<2}"
                f"{cell['mean_energy_gained']:>8.1f}{cell['mean_distinct_resources']:>9.1f}"
                f"{cell['mean_damage']:>6.1f}{cell['mean_first_forage_step']:>9.1f}"
                f"{cell['mean_forages_first_50']:>7.2f}{cell['mean_energy_at_step_50']:>7.1f}"
            )
    if report["gates"]:
        print("\ndocs/09 §7 exit criteria")
        print("-" * len(header))
        for condition, item in report["gates"].items():
            row = " ".join(
                f"{gate[:3]}={'PASS' if item[gate]['passed'] else 'FAIL'}"
                for gate in (
                    "E1_exceeds_reflex",
                    "E2a_not_below_measured_floor",
                    "E2b_absolute_floor",
                    "E3_food_not_regressed",
                    "E4_replay",
                )
            )
            relative = item["relative_vs_reflex"]
            relative_text = "n/a" if relative is None else f"{relative:+.2%}"
            print(f"{condition:<20}{row}   cand {item['mean_steps']['candidate']} vs A "
                  f"{item['mean_steps']['reflex']} ({relative_text})")
        verdict = report["verdict"]
        print("\n平均口径:", verdict["average_口径"])
        print("最差家族口径:", verdict["worst_family_口径"])
        print("推荐裁决:", verdict["recommendation"]["verdict"], "-",
              verdict["recommendation"]["reason"])
    if report["clean_condition_consistency"]:
        print("\nclean-condition consistency with the registered values")
        for name, item in report["clean_condition_consistency"].items():
            print(f"{name:<11}{item['registered']} -> {item['observed']} "
                  f"{'OK' if item['matches_registered'] else 'MISMATCH'}")


if __name__ == "__main__":
    raise SystemExit(main())
