"""Paired damage-engagement probe without the current-frame geometric veto."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.episodic_action_probe import (  # noqa: E402
    MEMORY_CONFIG,
    body_key_for,
    damage_events_per_hundred,
    summarise,
)
from viability_agi.candidate import ViabilityCandidate, load_candidate_checkpoint  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.episodic_action import EpisodicActionMemory  # noqa: E402
from viability_agi.episodic_journal import EpisodicJournal, SourceResolver  # noqa: E402
from viability_agi.episodic_memory import EpisodicMemory  # noqa: E402
from viability_agi.episodic_projector import PROJECTOR_VERSION  # noqa: E402
from viability_agi.episodic_shadow import EpisodicShadowObserver  # noqa: E402
from viability_agi.episode import run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402
from viability_agi.replay import replay  # noqa: E402


class WithoutGeometricHazardVeto(ViabilityCandidate):
    """Probe-only ablation: every other candidate mechanism stays unchanged."""

    def _lands_in_danger(self, observation, index) -> bool:
        return False


def load_probe_agent(checkpoint: Path) -> WithoutGeometricHazardVeto:
    agent = load_candidate_checkpoint(checkpoint)
    agent.__class__ = WithoutGeometricHazardVeto
    agent.freeze()
    return agent


def damage_event_count(records: list[dict]) -> int:
    step_records = [record for record in records if record["event_type"] == "step"]
    if not step_records:
        return 0
    previous = float(records[0]["payload"]["observation"]["integrity"])
    events = 0
    for record in step_records:
        integrity = float(record["payload"]["observation"]["integrity"])
        events += int(integrity < previous)
        previous = integrity
    return events


def engagement_gate(summary: dict) -> bool:
    return summary["A0_total_damage_events"] > 0 and summary["A1_total_vetoes"] > 0


def run_arm(checkpoint: Path, arm: str, seed: int, horizon: int, out: Path) -> dict:
    agent = load_probe_agent(checkpoint)
    episode_path = out / arm / f"seed-{seed}.jsonl"
    episode_path.parent.mkdir(parents=True, exist_ok=True)
    episode_log = JsonlEventLog(episode_path, agent_id=f"engagement-{arm}-seed-{seed}")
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
        "damage_events": damage_event_count(records),
        "damage_events_per_hundred": damage_events_per_hundred(records),
        "decision_events": 0 if adapter is None else len(adapter.decision_events),
        "vetoes": 0 if adapter is None else sum(event.vetoed for event in adapter.decision_events),
        "episode_chain_verified": episode_log.verify(),
        "memory_chain_verified": journal.verify(),
        "replayed": replay_report["replayed"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", default=str(PROJECT_ROOT / "results" / "phase2_checkpoint_v1" / "phase2_start.json"))
    parser.add_argument("--seed-start", type=int, default=630_000)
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
        print(f"seed {seed}: A0/A1 damage {pair['A0']['damage_events']}/{pair['A1']['damage_events']}; vetoes {pair['A1']['vetoes']}", flush=True)
    summary = summarise(pairs, args.mode, args.minimum_effect, args.survival_margin)
    summary["A0_total_damage_events"] = sum(pair["A0"]["damage_events"] for pair in pairs)
    summary["A1_total_damage_events"] = sum(pair["A1"]["damage_events"] for pair in pairs)
    summary["engagement_passed"] = engagement_gate(summary)
    payload = {
        "protocol": {
            "mode": args.mode,
            "condition": "p_hazard_without_geometric_veto",
            "geometric_hazard_veto": False,
            "seed_start": args.seed_start,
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
