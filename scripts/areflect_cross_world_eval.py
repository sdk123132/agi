"""docs/55 A-prime arm: the zero-learning reflex on the femacomp target worlds.

Registered comparison (docs/55_FEMA-akoff同协议A-prime配对比较预注册.md, status
已登记): the FEMA-akoff arm (A1) of
``results/episodic_femacomp_fema_akoff_merged/`` is paired, per target seed,
against a zero-learning ``ReflexController`` run on the SAME 3000 target
worlds (seeds 995000-997999, horizon 300, one life each). A' is a new run;
A1/A0 are not rerun.

The target world construction is a verbatim mirror of the probe's target path
(``scripts/episodic_cross_world_v4_ablation.py``, ``run_life_ablated``,
target-episode call, using the module's own frozen imports):

    target = run_episode(
        ViabilityEnv(perturbed_world("p_hazard", target_seed)),
        ...
        horizon,
        log=target_log,
        perturbation="p_hazard",
        transition_observer=observer,
    )

A' has no memory, no journal, no shadow observer and no adapter: it is body +
reflex only, so the observer argument is absent by design. The controller is
the frozen ``ReflexController`` built exactly the way
``build_controller("reflex", config)`` builds it (``agents.py:196-200``):

    ReflexController(max_move=config.max_move_distance,
                     interaction_radius=config.interaction_radius)

``agents.py`` is imported unmodified (docs/55 §4: frozen). Episode logging,
the hash chain and replay reuse the frozen ``run_episode`` / ``JsonlEventLog``
/ ``replay`` machinery, so A' logs carry the same schema as every other
episode log and are replayable by the same tool. The damage metrics reuse the
frozen helpers (``damage_event_count``, ``damage_events_per_hundred``) so the
A' numbers are computed by the same code as the A1/A0 numbers they are paired
against.

Modes:
  default     run one shard: --target-seed-start, --n, --horizon, --out,
              --record
  --merge     fold shard record files into <out>/summary.json; refuses unless
              every episode log exists, its chain verifies, and it replays
  --check-world  field-level world-construction equality check against the
              probe module's own imports (docs/55 §2 mirror requirement)

Diagnostic-level only (docs/55 §3): these A' numbers live in the
cross_world_p_hazard band, not the registered baseline bands of docs/19/36.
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
from viability_agi.agents import ReflexController  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.episode import run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402
from viability_agi.replay import replay  # noqa: E402

ARM_ID = "areflect"
MERGED_SUMMARY = PROJECT_ROOT / "results" / "episodic_femacomp_fema_akoff_merged" / "summary.json"

# Fields the mirror claim is checked on: everything that defines the target
# world (the frozen constants of docs/04 §2 -- the same tuple
# perturbations.py guards as FROZEN_FIELDS -- plus the p_hazard-touched fields
# and the entity layouts).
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


def world_config_sha256(config) -> str:
    """sha256 of the canonical JSON of the whole world config."""
    payload = json.dumps(dataclasses.asdict(config), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def run_aprime_life(target_seed: int, horizon: int, out: Path, perturbation: str = "p_hazard") -> dict:
    """One A' life on target world ``target_seed`` (probe mirror, no memory)."""
    # Verbatim mirror of the probe's target-world construction line
    # (episodic_cross_world_v4_ablation.py::run_life_ablated):
    #   ViabilityEnv(perturbed_world("p_hazard", target_seed))
    if perturbation == "clean":
        from viability_agi.episode import make_world
        config = make_world(target_seed)
    else:
        config = perturbed_world(perturbation, target_seed)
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
        perturbation="p_hazard",
    )
    records = log.read()
    replay_report = replay(path)
    return {
        "arm": ARM_ID,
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
    record_path = Path(args.record)
    if record_path.exists():
        raise SystemExit(f"refusing existing record file: {record_path}")
    record_path.parent.mkdir(parents=True, exist_ok=True)
    for seed in range(args.target_seed_start, args.target_seed_start + args.n):
        record = run_aprime_life(seed, args.horizon, out, perturbation=args.perturbation)
        with record_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        print(
            f"areflect {seed}: steps {record['steps']}; survived {record['survived']}; "
            f"damage {record['damage_events']}; replayed {record['replayed']}",
            flush=True,
        )
    return 0


def check_world(args) -> int:
    """Field-level world-construction equality against the probe's own imports.

    ``probe_perturbed_world`` is the ``perturbed_world`` function object as
    imported by ``scripts.episodic_cross_world_v4_ablation`` -- the exact code
    path that builds every femacomp target world. The A' construction must be
    field-identical on the same seed, and the env wrap identical.
    """
    failures = []
    for seed in range(args.target_seed_start, args.target_seed_start + args.n):
        mine = perturbed_world(getattr(args, "mirror_perturbation", "p_hazard"), seed)
        probes = probe_perturbed_world(getattr(args, "mirror_perturbation", "p_hazard"), seed)
        mine_env = ViabilityEnv(mine)
        for field in MIRROR_FIELDS:
            left, right = getattr(mine, field), getattr(probes, field)
            if left != right:
                failures.append(f"seed {seed} field {field}: {left!r} != {right!r}")
        if mine_env.config != probes:
            failures.append(f"seed {seed}: ViabilityEnv wrap changed the config")
        if world_config_sha256(mine) != world_config_sha256(probes):
            failures.append(f"seed {seed}: config sha differs")
        print(f"check-world seed {seed}: {'OK' if not failures else 'FAIL'}", flush=True)
    if failures:
        for line in failures:
            print(line, file=sys.stderr)
        return 1
    print(f"check-world: {args.n} seeds field-identical to the probe construction", flush=True)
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
        if (index + 1) % 500 == 0:
            print(f"chain re-verification: {index + 1}/{len(expected_seeds)}", flush=True)

    config_shas = {record["world_config_sha256"] for record in by_seed.values()}
    steps = [by_seed[seed]["steps"] for seed in expected_seeds]
    survived = [bool(by_seed[seed]["survived"]) for seed in expected_seeds]
    damage_events = [by_seed[seed]["damage_events"] for seed in expected_seeds]
    damage_rates = [by_seed[seed]["damage_events_per_hundred"] for seed in expected_seeds]
    agents_sha = hashlib.sha256((PROJECT_ROOT / "src" / "viability_agi" / "agents.py").read_bytes()).hexdigest()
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
        "total_resources_consumed": sum(by_seed[seed]["resources_consumed"] for seed in expected_seeds),
        "all_episode_chains_verified": True,
        "all_replayed": True,
    }
    # docs/61 replication metadata: three optional overrides, default None =
    # the docs/55 registered values bit for bit. --paired-summary "none"
    # omits the paired-summary fields entirely (no pairing claimed at merge
    # time); a path records that file's sha instead of MERGED_SUMMARY's.
    preregistration = (
        args.prereg
        if args.prereg is not None
        else "docs/55_FEMA-akoff同协议A-prime配对比较预注册.md"
    )
    condition_label = (
        args.condition_label
        if args.condition_label is not None
        else "cross_world_p_hazard_without_geometric_veto_v4"
    )
    paired_summary = (
        MERGED_SUMMARY
        if args.paired_summary is None
        else (None if args.paired_summary == "none" else Path(args.paired_summary).resolve())
    )
    protocol = {
        "mode": args.mode,
        "arm": ARM_ID,
        "arm_description": "zero-learning ReflexController (agents.py, frozen), no memory, no training life",
        "preregistration": preregistration,
        "condition": condition_label,
        "world_construction": "ViabilityEnv(perturbed_world('p_hazard', target_seed)) -- verbatim mirror of scripts/episodic_cross_world_v4_ablation.py::run_life_ablated target call",
        "controller_construction": "ReflexController(max_move=config.max_move_distance, interaction_radius=config.interaction_radius) -- agents.py build_controller('reflex', config) path",
        "target_seed_start": args.target_seed_start,
        "target_seed_range": [expected_seeds[0], expected_seeds[-1]],
        "seeds": len(expected_seeds),
        "horizon": args.horizon,
        "episodes": len(expected_seeds),
        "agents_sha256": agents_sha,
        "unique_world_config_sha256": sorted(config_shas),
        "online_learning": False,
        "geometric_hazard_veto": False,
        "diagnostic_level": "cross_world band only; docs/19/36 registered baseline A' numbers unchanged",
    }
    if paired_summary is not None:
        protocol["paired_against"] = str(paired_summary.relative_to(PROJECT_ROOT))
        protocol["paired_summary_sha256"] = hashlib.sha256(paired_summary.read_bytes()).hexdigest()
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
    parser.add_argument("--target-seed-start", type=int, required=True)
    parser.add_argument("--n", type=int, default=100)
    parser.add_argument("--horizon", type=int, default=300)
    parser.add_argument("--mode", choices=("pilot", "formal"), default="pilot")
    parser.add_argument(
        "--perturbation",
        default="p_hazard",
        help="docs/62 seven-condition generalization: world family for the A' "
        "lives ('clean' = make_world, else perturbed_world name); default "
        "keeps the docs/55 behavior bit for bit",
    )
    parser.add_argument("--out", default=None, help="episode JSONL directory (shard mode)")
    parser.add_argument("--record", default=None, help="per-shard record JSONL (shard mode)")
    parser.add_argument("--records", default=None, help="shard record directory (merge mode)")
    parser.add_argument("--merge", action="store_true")
    parser.add_argument("--check-world", action="store_true")
    parser.add_argument(
        "--prereg",
        default=None,
        help="merge mode: preregistration label for the protocol block "
        "(default None = the docs/55 registration, bit for bit)",
    )
    parser.add_argument(
        "--condition-label",
        default=None,
        help="merge mode: condition label for the protocol block "
        "(default None = the docs/55 condition string, bit for bit)",
    )
    parser.add_argument(
        "--paired-summary",
        default=None,
        help="merge mode: summary file recorded as paired_against with its "
        "sha256, or the literal 'none' to omit the pairing fields entirely "
        "(default None = the docs/55 fema-akoff merged summary, bit for bit)",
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
        # The 30 formal shards share one episode directory by design; each
        # writes disjoint per-seed files. Refuse only if THIS shard's own seed
        # files already exist (never another shard's).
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
