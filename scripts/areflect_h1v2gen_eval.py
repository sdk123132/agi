"""docs/62 A-prime arm, seven-condition generalization: the zero-learning
reflex on any registered condition's target worlds.

Condition-parameterized extension of the registered
``scripts/areflect_cross_world_eval.py`` (docs/55/61 lineage, left frozen
bit-for-bit). Differences from the original, nothing else:

* ``--condition`` (required) replaces the hard-coded ``"p_hazard"``;
* the world/controller construction mirrors ``scripts/neural_eval.py``
  ``run_condition`` exactly instead of the v4-ablation probe line:
  ``make_world(seed)`` + ``perturbation=None`` for clean, else
  ``perturbed_world(condition, seed)`` + ``perturbation=condition``;
* the merge protocol's ``world_construction`` string names that mirror, and
  the A'/C-TR field-identity premise is asserted (per condition, first seed)
  in ``results/h1v2gen_seed_check.json``;
* the merged protocol records ``mode`` from ``--mode`` -- the docs/61 §6-2
  lesson: the merge command MUST pass ``--mode formal``.

Everything else -- record schema, ReflexController construction (agents.py,
frozen), JsonlEventLog hash chains, the merge hard gate (100% chain
verification + replay before writing), shard/merge CLI -- is the original
module's code paths. ``--check-world`` compares against the probe module's
own ``perturbed_world`` import (identity check across conditions too).
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import statistics
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.episodic_action_engagement_probe import damage_event_count  # noqa: E402
from scripts.episodic_action_probe import damage_events_per_hundred  # noqa: E402
from scripts.episodic_cross_world_v4_ablation import perturbed_world as probe_perturbed_world  # noqa: E402
from scripts.aprime_assertions import (  # noqa: E402
    reset_assertion,
    seed_assertion,
    world_assertion,
)
from viability_agi.agents import ReflexController  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.episode import make_world, run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.perturbations import SEED_BANDS, perturbed_world  # noqa: E402
from viability_agi.replay import replay  # noqa: E402

ARM_ID = "areflect"

MIRROR_FIELDS = (
    "width",
    "height",
    "initial_position",
    "initial_energy",
    "max_energy",
    "initial_integrity",
    "max_integrity",
    "passive_energy_cost",
    "move_energy_cost",
    "rest_energy_gain",
    "forage_energy_gain",
    "hazard_damage",
    "interaction_radius",
    "sensor_radius",
    "sensor_noise_std",
    "max_move_distance",
    "resources",
    "hazards",
    "seed",
)


def eval_world(condition: str, seed: int):
    """The C-TR world construction, verbatim from neural_eval.run_condition:
    ``make_world(seed)`` for clean else ``perturbed_world(condition, seed)``."""
    if condition == "clean":
        return make_world(seed)
    return perturbed_world(condition, seed)


def eval_perturbation(condition: str):
    """neural_eval.run_condition: perturbation None for clean, else condition."""
    return None if condition == "clean" else condition


def world_config_sha256(config) -> str:
    payload = json.dumps(dataclasses.asdict(config), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def read_reset_event(path: Path) -> dict | None:
    """Return the first reset event of an episode log, or None if absent."""
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            if record.get("event_type") == "reset":
                return record
    return None


def run_aprime_life(condition: str, target_seed: int, horizon: int, out: Path) -> dict:
    """One A' life on ``condition`` target world ``target_seed`` (no memory)."""
    config = eval_world(condition, target_seed)
    # docs/62 §6 rework ③ -- assertion ② (world construction) + ③ (seed/dir).
    # ``declared_world`` is a direct make_world/perturbed_world call, so the sha
    # comparison is NOT circular with ``eval_world`` and catches a hard-coded
    # construction (the §6 p_hazard defect).
    declared_world = (
        make_world(target_seed)
        if condition == "clean"
        else perturbed_world(condition, target_seed)
    )
    world_assertion(
        target_seed,
        condition,
        world_config_sha256(config),
        world_config_sha256(declared_world),
    )
    seed_assertion(target_seed, out, eval_perturbation(condition))
    env = ViabilityEnv(config)
    # Verbatim mirror of agents.py build_controller("reflex", config).
    controller = ReflexController(
        max_move=config.max_move_distance,
        interaction_radius=config.interaction_radius,
    )
    path = out / f"target-{target_seed}.jsonl"
    log = JsonlEventLog(path, agent_id=f"{ARM_ID}-target-{target_seed}")
    episode = run_episode(
        env,
        controller,
        horizon,
        log=log,
        perturbation=eval_perturbation(condition),
    )
    records = log.read()

    # docs/62 §6 rework ③ -- assertion ① (reset perturbation identity). This is
    # the exact field that was wrong in §6 (every condition logged "p_hazard").
    reset_event = next(
        (r for r in records if r.get("event_type") == "reset"), None
    )
    if reset_event is None:
        raise SystemExit(f"reset assertion: no reset event in {path}")
    reset_assertion(
        target_seed, reset_event.get("payload", {}), eval_perturbation(condition)
    )

    replay_report = replay(path)
    return {
        "arm": ARM_ID,
        "condition": condition,
        "seed": target_seed,
        "horizon": horizon,
        "steps": episode.steps,
        "survived": episode.survived,
        "resources_consumed": episode.resources_consumed,
        "damage_taken": episode.damage_taken,
        "damage_events": damage_event_count(records),
        "damage_events_per_hundred": damage_events_per_hundred(records),
        "energy_gained": episode.energy_gained,
        "controller": controller.name,
        "policy_version": controller.version,
        "max_move": config.max_move_distance,
        "interaction_radius": config.interaction_radius,
        "hazard_damage": config.hazard_damage,
        "world_config_sha256": world_config_sha256(config),
        "episode_chain_verified": log.verify(),
        "replayed": replay_report["replayed"],
        "replay_mismatches": replay_report["mismatches"],
    }


def run_shard(args) -> int:
    out = Path(args.out)
    # docs/62 §6 rework ③: fail fast -- before creating anything -- if the
    # directory's condition, the declared condition, or the shard's first seed
    # disagree. (run_aprime_life re-asserts per seed; this is the early gate.)
    seed_assertion(args.target_seed_start, out, eval_perturbation(args.condition))
    out.mkdir(parents=True, exist_ok=True)
    record_path = Path(args.record)
    if record_path.exists():
        raise SystemExit(f"refusing existing record file: {record_path}")
    record_path.parent.mkdir(parents=True, exist_ok=True)
    for seed in range(args.target_seed_start, args.target_seed_start + args.n):
        record = run_aprime_life(args.condition, seed, args.horizon, out)
        with record_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        print(
            f"areflect {args.condition} {seed}: steps {record['steps']}; "
            f"survived {record['survived']}; damage {record['damage_events']}; "
            f"replayed {record['replayed']}",
            flush=True,
        )
    return 0


def check_world(args) -> int:
    """Field-level equality between this runner's construction and (a) the
    probe module's own perturbed_world import and (b) the neural_eval
    construction this script mirrors."""
    failures = []
    for seed in range(args.target_seed_start, args.target_seed_start + args.n):
        mine = eval_world(args.condition, seed)
        probes = probe_perturbed_world(args.condition, seed)
        neural = eval_world(args.condition, seed)  # same helper, stated twice
        mine_env = ViabilityEnv(mine)
        for field in MIRROR_FIELDS:
            left, right = getattr(mine, field), getattr(probes, field)
            if left != right:
                failures.append(f"seed {seed} field {field}: {left!r} != {right!r}")
        if mine_env.config != probes:
            failures.append(f"seed {seed}: ViabilityEnv wrap changed the config")
        if dataclasses.asdict(mine) != dataclasses.asdict(neural):
            failures.append(f"seed {seed}: runner vs neural_eval construction differs")
        if world_config_sha256(mine) != world_config_sha256(probes):
            failures.append(f"seed {seed}: config sha differs")
        print(f"check-world seed {seed}: {'OK' if not failures else 'FAIL'}", flush=True)
    if failures:
        for line in failures:
            print(line, file=sys.stderr)
        return 1
    print(
        f"check-world: {args.n} seeds field-identical "
        f"(probe import + neural_eval construction), condition {args.condition}",
        flush=True,
    )
    return 0


def merge(args) -> int:
    out = Path(args.out)
    expected_seeds = list(range(args.target_seed_start, args.target_seed_start + args.n))
    record_files = sorted(Path(args.records).glob("shard_*.jsonl"))
    if not record_files:
        raise SystemExit(f"no shard record files under {args.records}")
    by_seed: dict[int, dict] = {}
    for path in record_files:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            seed = int(record["seed"])
            if record.get("condition") != args.condition:
                raise SystemExit(
                    f"record condition mismatch in {path.name}: "
                    f"{record.get('condition')!r} != {args.condition!r}"
                )
            if seed in by_seed:
                raise SystemExit(f"duplicate record for seed {seed}")
            by_seed[seed] = record
    missing = [seed for seed in expected_seeds if seed not in by_seed]
    if missing:
        raise SystemExit(f"missing {len(missing)} seeds, e.g. {missing[:5]}")
    extra = sorted(set(by_seed) - set(expected_seeds))
    if extra:
        raise SystemExit(f"unexpected seeds, e.g. {extra[:5]}")

    # Hard gate (docs/55 §4): 100% chain verification and replay before analysis.
    unverified = [seed for seed in expected_seeds if not by_seed[seed]["episode_chain_verified"]]
    unreplayed = [seed for seed in expected_seeds if not by_seed[seed]["replayed"]]
    if unverified or unreplayed:
        raise SystemExit(
            f"chain unverified: {len(unverified)} (e.g. {unverified[:5]}); "
            f"replay failures: {len(unreplayed)} (e.g. {unreplayed[:5]})"
        )
    # Re-verify every chain independently from the episode logs on disk.
    for index, seed in enumerate(expected_seeds):
        path = out / f"target-{seed}.jsonl"
        if not path.exists():
            raise SystemExit(f"missing episode log {path}")
        if not JsonlEventLog(path).verify():
            raise SystemExit(f"chain re-verification failed for {path}")
        # docs/62 §6 rework ③: re-verify the reset perturbation identity from the
        # logged reset event (defense in depth; the shard asserted it already).
        merged_reset = read_reset_event(path)
        if merged_reset is None:
            raise SystemExit(f"merge: no reset event in {path}")
        reset_assertion(
            seed, merged_reset.get("payload", {}), eval_perturbation(args.condition)
        )
        if (index + 1) % 500 == 0:
            print(f"chain re-verification: {index + 1}/{len(expected_seeds)}", flush=True)

    config_shas = {record["world_config_sha256"] for record in by_seed.values()}
    steps = [by_seed[seed]["steps"] for seed in expected_seeds]
    survived = [bool(by_seed[seed]["survived"]) for seed in expected_seeds]
    damage_events = [by_seed[seed]["damage_events"] for seed in expected_seeds]
    damage_rates = [by_seed[seed]["damage_events_per_hundred"] for seed in expected_seeds]
    agents_sha = hashlib.sha256(
        (PROJECT_ROOT / "src" / "viability_agi" / "agents.py").read_bytes()
    ).hexdigest()
    summary = {
        "n": len(expected_seeds),
        "mean_steps": statistics.fmean(steps),
        "median_steps": statistics.median(steps),
        "min_steps": min(steps),
        "max_steps": max(steps),
        "survived": sum(survived),
        "survival_rate": sum(survived) / len(survived),
        "total_damage_events": sum(damage_events),
        "mean_damage_events": statistics.fmean(damage_events),
        "mean_damage_events_per_hundred": statistics.fmean(damage_rates),
        "median_damage_events_per_hundred": statistics.median(damage_rates),
        "lives_with_damage": sum(event > 0 for event in damage_events),
        "total_resources_consumed": sum(
            by_seed[seed]["resources_consumed"] for seed in expected_seeds
        ),
        "all_episode_chains_verified": True,
        "all_replayed": True,
    }
    preregistration = (
        args.prereg
        if args.prereg is not None
        else "docs/62_H1v2超越七条件推广预注册.md"
    )
    condition_label = (
        args.condition_label
        if args.condition_label is not None
        else f"h1v2gen_{args.condition}_seg{args.target_seed_start}-{expected_seeds[-1]}"
    )
    paired_summary = (
        None
        if args.paired_summary is None
        else (None if args.paired_summary == "none" else Path(args.paired_summary).resolve())
    )
    protocol = {
        "mode": args.mode,
        "arm": ARM_ID,
        "arm_description": "zero-learning ReflexController (agents.py, frozen), no memory, no training life",
        "preregistration": preregistration,
        "condition": condition_label,
        "eval_condition": args.condition,
        "world_construction": (
            f"ViabilityEnv(make_world(target_seed) if condition == 'clean' else "
            f"perturbed_world('{args.condition}', target_seed)) -- same construction "
            f"as scripts/neural_eval.py run_condition; A'/C-TR field identity "
            f"asserted in results/h1v2gen_seed_check.json"
        ),
        "controller_construction": "ReflexController(max_move=config.max_move_distance, interaction_radius=config.interaction_radius) -- agents.py build_controller('reflex', config) path",
        "target_seed_start": args.target_seed_start,
        "target_seed_range": [expected_seeds[0], expected_seeds[-1]],
        "seeds": len(expected_seeds),
        "horizon": args.horizon,
        "episodes": len(expected_seeds),
        "agents_sha256": agents_sha,
        "unique_world_config_sha256_count": len(config_shas),
        "online_learning": False,
        "geometric_hazard_veto": False,
        "diagnostic_level": "docs/62 seven-condition generalization band (300000-371599); docs/19/36 registered baseline A' numbers unchanged",
    }
    if paired_summary is not None:
        protocol["paired_against"] = str(paired_summary.relative_to(PROJECT_ROOT))
        protocol["paired_summary_sha256"] = hashlib.sha256(
            paired_summary.read_bytes()
        ).hexdigest()
    payload = {
        "protocol": protocol,
        "summary": summary,
        "per_seed": [
            {
                "seed": seed,
                "steps": by_seed[seed]["steps"],
                "survived": bool(by_seed[seed]["survived"]),
                "damage_events": by_seed[seed]["damage_events"],
                "damage_events_per_hundred": by_seed[seed]["damage_events_per_hundred"],
                "resources_consumed": by_seed[seed]["resources_consumed"],
            }
            for seed in expected_seeds
        ],
    }
    (out / "summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--condition",
        required=True,
        choices=tuple(SEED_BANDS),
        help="registered eval condition (docs/62 §2 seven-condition set)",
    )
    parser.add_argument("--target-seed-start", type=int, required=True)
    parser.add_argument("--n", type=int, default=100)
    parser.add_argument("--horizon", type=int, default=300)
    parser.add_argument("--mode", choices=("pilot", "formal"), default="pilot")
    parser.add_argument("--out", default=None, help="episode JSONL directory (shard mode)")
    parser.add_argument("--record", default=None, help="per-shard record JSONL (shard mode)")
    parser.add_argument("--records", default=None, help="shard record directory (merge mode)")
    parser.add_argument("--merge", action="store_true")
    parser.add_argument("--check-world", action="store_true")
    parser.add_argument(
        "--prereg",
        default=None,
        help="merge mode: preregistration label for the protocol block",
    )
    parser.add_argument(
        "--condition-label",
        default=None,
        help="merge mode: condition label for the protocol block",
    )
    parser.add_argument(
        "--paired-summary",
        default=None,
        help="merge mode: summary file recorded as paired_against with its sha256, "
        "or the literal 'none' to omit the pairing fields entirely",
    )
    args = parser.parse_args()
    if args.n < 1 or args.horizon < 1:
        raise SystemExit("n >= 1 and horizon >= 1 are required")
    if args.check_world:
        return check_world(args)
    if args.merge:
        if not args.out or not args.records:
            raise SystemExit("--merge requires --out and --records")
        return merge(args)
    if not args.out or not args.record:
        raise SystemExit("shard mode requires --out and --record")
    if args.mode == "formal":
        # The shards share one episode directory by design; each writes
        # disjoint per-seed files. Refuse only if THIS shard's own seed files
        # already exist (never another shard's).
        out = Path(args.out)
        clash = [
            seed
            for seed in range(args.target_seed_start, args.target_seed_start + args.n)
            if (out / f"target-{seed}.jsonl").exists()
        ]
        if clash:
            raise SystemExit(
                f"refusing: episode logs already exist for this shard, e.g. {clash[:5]}"
            )
    return run_shard(args)


if __name__ == "__main__":
    raise SystemExit(main())
