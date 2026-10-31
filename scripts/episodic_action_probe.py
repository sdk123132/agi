"""Paired p_hazard probe for action-time episodic recall; no online learning."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import statistics
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.candidate import load_candidate_checkpoint  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.episodic_action import EpisodicActionMemory  # noqa: E402
from viability_agi.episodic_journal import EpisodicJournal, SourceResolver  # noqa: E402
from viability_agi.episodic_memory import EpisodicMemory  # noqa: E402
from viability_agi.episodic_projector import PROJECTOR_VERSION  # noqa: E402
from viability_agi.episodic_shadow import EpisodicShadowObserver  # noqa: E402
from viability_agi.episodic_types import BodyKey, config_from_dict  # noqa: E402
from viability_agi.episode import run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402
from viability_agi.replay import replay  # noqa: E402

MEMORY_CONFIG_PATH = PROJECT_ROOT / "configs" / "episodic_action_v1.json"
MEMORY_CONFIG = config_from_dict(json.loads(MEMORY_CONFIG_PATH.read_text(encoding="utf-8")))


def damage_events_per_hundred(records: list[dict]) -> float:
    step_records = [record for record in records if record["event_type"] == "step"]
    if not step_records:
        return 0.0
    previous = float(records[0]["payload"]["observation"]["integrity"])
    events = 0
    for record in step_records:
        integrity = float(record["payload"]["observation"]["integrity"])
        events += int(integrity < previous)
        previous = integrity
    return 100.0 * events / len(step_records)


def paired_bootstrap_ci(differences: list[float], resamples: int = 20_000) -> tuple[float, float]:
    if not differences:
        raise ValueError("paired CI requires at least one difference")
    if len(set(differences)) == 1:
        return (float(differences[0]), float(differences[0]))
    rng = random.Random(20_261_030)
    n = len(differences)
    means = sorted(
        statistics.fmean(differences[rng.randrange(n)] for _ in range(n))
        for _ in range(resamples)
    )
    return (means[int(0.025 * resamples)], means[int(0.975 * resamples) - 1])


def required_worlds(sigma: float, minimum_effect: float, maximum: int) -> int:
    if sigma == 0.0:
        return maximum
    z = statistics.NormalDist().inv_cdf(0.975) + statistics.NormalDist().inv_cdf(0.8)
    return min(maximum, max(2, math.ceil((z * sigma / minimum_effect) ** 2)))


def body_key_for(controller) -> BodyKey:
    return BodyKey(
        stride_class=controller._stride_class(),
        move_cost_band=0,
        passive_cost_band=0,
        interaction_radius_band=round(controller._interaction_radius * 100),
    )


def run_arm(checkpoint: Path, arm: str, seed: int, horizon: int, out: Path) -> dict:
    agent = load_candidate_checkpoint(checkpoint)
    agent.freeze()
    episode_path = out / arm / f"seed-{seed}.jsonl"
    episode_path.parent.mkdir(parents=True, exist_ok=True)
    episode_log = JsonlEventLog(episode_path, agent_id=f"{arm}-seed-{seed}")
    source_id = f"{arm}-episode"
    memory_path = out / arm / f"seed-{seed}.memory.jsonl"
    journal = EpisodicJournal(memory_path, arm_id=arm, life_id=f"life-seed-{seed}", projector_version=PROJECTOR_VERSION)
    resolver = SourceResolver({source_id: episode_path})
    memory = EpisodicMemory(arm_id=arm, life_id=f"life-seed-{seed}", config=MEMORY_CONFIG, resolver=resolver, journal=journal)
    adapter = None
    if arm == "A1":
        adapter = EpisodicActionMemory(memory, world_seed=seed, body_key=body_key_for(agent))
        agent.episodic_action_memory = adapter
    observer = EpisodicShadowObserver(memory=memory, journal=journal, source_log_id=source_id, body_key_for=body_key_for)
    result = run_episode(
        ViabilityEnv(perturbed_world("p_hazard", seed)),
        agent,
        horizon,
        log=episode_log,
        perturbation="p_hazard",
        transition_observer=observer,
    )
    records = episode_log.read()
    replay_report = replay(episode_path)
    return {
        "arm": arm,
        "seed": seed,
        "steps": result.steps,
        "resources_consumed": result.resources_consumed,
        "damage_events_per_hundred": damage_events_per_hundred(records),
        "decision_events": 0 if adapter is None else len(adapter.decision_events),
        "vetoes": 0 if adapter is None else sum(event.vetoed for event in adapter.decision_events),
        "episode_chain_verified": episode_log.verify(),
        "memory_chain_verified": journal.verify(),
        "replayed": replay_report["replayed"],
    }


def summarise(pairs: list[dict], mode: str, minimum_effect: float, survival_margin: float) -> dict:
    damage_differences = [pair["A0"]["damage_events_per_hundred"] - pair["A1"]["damage_events_per_hundred"] for pair in pairs]
    step_differences = [pair["A1"]["steps"] - pair["A0"]["steps"] for pair in pairs]
    damage_ci = paired_bootstrap_ci(damage_differences)
    steps_ci = paired_bootstrap_ci(step_differences)
    summary = {
        "pairs": len(pairs),
        "damage_difference_A0_minus_A1": statistics.fmean(damage_differences),
        "damage_difference_ci95": list(damage_ci),
        "damage_paired_sd": statistics.stdev(damage_differences) if len(damage_differences) > 1 else 0.0,
        "steps_difference_A1_minus_A0": statistics.fmean(step_differences),
        "steps_difference_ci95": list(steps_ci),
        "A0_mean_steps": statistics.fmean(pair["A0"]["steps"] for pair in pairs),
        "A1_mean_steps": statistics.fmean(pair["A1"]["steps"] for pair in pairs),
        "A0_mean_damage_rate": statistics.fmean(pair["A0"]["damage_events_per_hundred"] for pair in pairs),
        "A1_mean_damage_rate": statistics.fmean(pair["A1"]["damage_events_per_hundred"] for pair in pairs),
        "A1_total_vetoes": sum(pair["A1"]["vetoes"] for pair in pairs),
        "all_episode_chains_verified": all(pair[arm]["episode_chain_verified"] for pair in pairs for arm in ("A0", "A1")),
        "all_memory_chains_verified": all(pair[arm]["memory_chain_verified"] for pair in pairs for arm in ("A0", "A1")),
        "all_replayed": all(pair[arm]["replayed"] for pair in pairs for arm in ("A0", "A1")),
    }
    if mode == "formal":
        protection = steps_ci[0] >= -survival_margin
        if damage_ci[0] >= minimum_effect and protection:
            verdict = "BENEFIT"
        elif damage_ci[1] < minimum_effect:
            verdict = "BELOW_REGISTERED_BENEFIT"
        else:
            verdict = "INDETERMINATE"
        summary.update({
            "minimum_damage_effect": minimum_effect,
            "survival_noninferiority_margin": survival_margin,
            "survival_protection_passed": protection,
            "verdict": verdict,
        })
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", default=str(PROJECT_ROOT / "results" / "phase2_checkpoint_v1" / "phase2_start.json"))
    parser.add_argument("--seed-start", type=int, default=620_000)
    parser.add_argument("--n", type=int, default=20)
    parser.add_argument("--horizon", type=int, default=300)
    parser.add_argument("--mode", choices=("pilot", "formal"), default="pilot")
    parser.add_argument("--minimum-effect", type=float, default=0.05)
    parser.add_argument("--survival-margin", type=float, default=5.0)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = Path(args.out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit("refusing non-empty directory")
    if args.n < 2 or args.horizon < 1:
        raise SystemExit("n >= 2 and horizon >= 1 are required")
    checkpoint = Path(args.checkpoint)
    checkpoint_sha = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    out.mkdir(parents=True, exist_ok=True)
    pairs = []
    for seed in range(args.seed_start, args.seed_start + args.n):
        pair = {arm: run_arm(checkpoint, arm, seed, args.horizon, out) for arm in ("A0", "A1")}
        pairs.append(pair)
        print(f"seed {seed}: A0/A1 damage {pair['A0']['damage_events_per_hundred']:.3f}/{pair['A1']['damage_events_per_hundred']:.3f}; vetoes {pair['A1']['vetoes']}")
    payload = {
        "protocol": {
            "mode": args.mode,
            "condition": "p_hazard",
            "seed_start": args.seed_start,
            "pairs": args.n,
            "horizon": args.horizon,
            "checkpoint": str(checkpoint),
            "checkpoint_sha256": checkpoint_sha,
            "online_learning": False,
        },
        "summary": summarise(pairs, args.mode, args.minimum_effect, args.survival_margin),
        "pairs": pairs,
    }
    (out / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload["summary"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
