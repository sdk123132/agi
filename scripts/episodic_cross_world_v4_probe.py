"""Independent v4 cross-world probe; v3 formal code and artifacts stay unchanged."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.episodic_action_engagement_probe import damage_event_count, load_probe_agent  # noqa: E402
from scripts.episodic_action_probe import MEMORY_CONFIG, body_key_for, damage_events_per_hundred, summarise  # noqa: E402
from scripts.episodic_cross_world_probe import _actions  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.episodic_action import EpisodicActionMemory  # noqa: E402
from viability_agi.episodic_action_v4 import (  # noqa: E402
    PROJECTOR_VERSION_V4,
    damage_query_v4,
    project_transition_v4,
)
from viability_agi.episodic_journal import EpisodicJournal, SourceResolver  # noqa: E402
from viability_agi.episodic_memory import EpisodicMemory  # noqa: E402
from viability_agi.episodic_shadow import EpisodicShadowObserver  # noqa: E402
from viability_agi.episodic_types import Scope  # noqa: E402
from viability_agi.episode import run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402
from viability_agi.replay import replay  # noqa: E402


def transfer_engagement_gate_v4(summary: dict) -> bool:
    return (
        summary["training_lives_with_damage"] > 0
        and summary["A0_total_damage_events"] > 0
        and summary["A1_total_transfer_vetoes"] > 0
    )


def run_life_v4(checkpoint: Path, arm: str, training_seed: int, target_seed: int, horizon: int, out: Path) -> dict:
    agent = load_probe_agent(checkpoint)
    life_id = f"life-{training_seed}-{target_seed}"
    journal = EpisodicJournal(
        out / arm / f"{life_id}.memory.jsonl",
        arm_id=arm,
        life_id=life_id,
        projector_version=PROJECTOR_VERSION_V4,
    )
    paths = {
        "training": out / arm / f"training-{training_seed}.jsonl",
        "target": out / arm / f"target-{target_seed}.jsonl",
    }
    for path in paths.values():
        path.parent.mkdir(parents=True, exist_ok=True)
    source_ids = {segment: f"{arm}-{segment}" for segment in paths}
    resolver = SourceResolver({source_ids[segment]: path for segment, path in paths.items()})
    memory = EpisodicMemory(arm_id=arm, life_id=life_id, config=MEMORY_CONFIG, resolver=resolver, journal=journal)
    observer = EpisodicShadowObserver(
        memory=memory,
        journal=journal,
        source_log_id=source_ids["training"],
        body_key_for=body_key_for,
        scope=Scope.LIFE,
        transition_projector=project_transition_v4,
        projector_version=PROJECTOR_VERSION_V4,
    )
    training_log = JsonlEventLog(paths["training"], agent_id=f"transfer-v4-{arm}-training-{training_seed}")
    training = run_episode(
        ViabilityEnv(perturbed_world("p_hazard", training_seed)),
        agent,
        horizon,
        log=training_log,
        perturbation="p_hazard",
        transition_observer=observer,
    )
    training_records = training_log.read()
    training_replay = replay(paths["training"])

    adapter = None
    if arm == "A1":
        adapter = EpisodicActionMemory(
            memory,
            world_seed=target_seed,
            body_key=body_key_for(agent),
            scope=Scope.LIFE,
            counterevidence=True,
            min_damage_support=2,
            life_step_offset=training.steps,
            query_factory=damage_query_v4,
        )
        agent.episodic_action_memory = adapter
    observer.source_log_id = source_ids["target"]
    target_log = JsonlEventLog(paths["target"], agent_id=f"transfer-v4-{arm}-target-{target_seed}")
    target = run_episode(
        ViabilityEnv(perturbed_world("p_hazard", target_seed)),
        agent,
        horizon,
        log=target_log,
        perturbation="p_hazard",
        transition_observer=observer,
    )
    target_records = target_log.read()
    target_replay = replay(paths["target"])
    vetoes = 0 if adapter is None else sum(event.vetoed for event in adapter.decision_events)
    transfer_vetoes = 0
    if adapter is not None:
        transfer_vetoes = sum(
            event.vetoed and any(memory._atoms[ref].source.segment_index == 0 for ref in event.memory_read_references)
            for event in adapter.decision_events
        )
    return {
        "arm": arm,
        "seed": target_seed,
        "training_world_seed": training_seed,
        "projector_version": PROJECTOR_VERSION_V4,
        "life_step_offset": 0 if adapter is None else adapter.life_step_offset,
        "steps": target.steps,
        "resources_consumed": target.resources_consumed,
        "damage_events": damage_event_count(target_records),
        "damage_events_per_hundred": damage_events_per_hundred(target_records),
        "decision_events": 0 if adapter is None else len(adapter.decision_events),
        "vetoes": vetoes,
        "transfer_vetoes": transfer_vetoes,
        "target_only_vetoes": vetoes - transfer_vetoes,
        "recall_scope": "life" if adapter is not None else "none",
        "counterevidence": False if adapter is None else adapter.counterevidence,
        "min_damage_support": 0 if adapter is None else adapter.min_damage_support,
        "training_steps": training.steps,
        "training_resources_consumed": training.resources_consumed,
        "training_damage_events": damage_event_count(training_records),
        "training_action_sequence": _actions(training_records),
        "training_vetoes": 0,
        "episode_chain_verified": target_log.verify() and training_log.verify(),
        "memory_chain_verified": journal.verify(),
        "replayed": target_replay["replayed"] and training_replay["replayed"],
        "training_replayed": training_replay["replayed"],
        "target_replayed": target_replay["replayed"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", default=str(PROJECT_ROOT / "results" / "phase2_checkpoint_v1" / "phase2_start.json"))
    parser.add_argument("--training-seed-start", type=int, default=660_000)
    parser.add_argument("--target-seed-start", type=int, default=661_000)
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
    for offset in range(args.n):
        training_seed = args.training_seed_start + offset
        target_seed = args.target_seed_start + offset
        pair = {arm: run_life_v4(checkpoint, arm, training_seed, target_seed, args.horizon, out) for arm in ("A0", "A1")}
        assert pair["A0"]["training_action_sequence"] == pair["A1"]["training_action_sequence"]
        pairs.append(pair)
        print(
            f"life {training_seed}->{target_seed}: damage {pair['A0']['damage_events']}/{pair['A1']['damage_events']}; "
            f"vetoes {pair['A1']['vetoes']}; transfer {pair['A1']['transfer_vetoes']}",
            flush=True,
        )
    summary = summarise(pairs, args.mode, args.minimum_effect, args.survival_margin)
    summary["training_lives_with_damage"] = sum(pair["A0"]["training_damage_events"] > 0 for pair in pairs)
    summary["A0_total_damage_events"] = sum(pair["A0"]["damage_events"] for pair in pairs)
    summary["A1_total_damage_events"] = sum(pair["A1"]["damage_events"] for pair in pairs)
    summary["A1_total_transfer_vetoes"] = sum(pair["A1"]["transfer_vetoes"] for pair in pairs)
    summary["A1_total_target_only_vetoes"] = sum(pair["A1"]["target_only_vetoes"] for pair in pairs)
    summary["engagement_passed"] = transfer_engagement_gate_v4(summary)
    payload = {
        "protocol": {
            "mode": args.mode,
            "condition": "cross_world_p_hazard_without_geometric_veto_v4",
            "projector_version": PROJECTOR_VERSION_V4,
            "continuous_life_clock": True,
            "action_aware_stationary_key": True,
            "body_contact_distance_band": True,
            "geometric_hazard_veto": False,
            "training_seed_start": args.training_seed_start,
            "target_seed_start": args.target_seed_start,
            "pairs": args.n,
            "horizon": args.horizon,
            "checkpoint": str(checkpoint),
            "checkpoint_sha256": checkpoint_sha,
            "online_learning": False,
        },
        "summary": summary,
        "pairs": pairs,
    }
    (out / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
