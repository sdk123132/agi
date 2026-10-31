"""Independently replay every v5 formal episode and verify every memory chain."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.episodic_action_engagement_probe import damage_event_count  # noqa: E402
from scripts.episodic_action_probe import damage_events_per_hundred, summarise  # noqa: E402
from scripts.episodic_cross_world_v4_probe import transfer_engagement_gate_v4  # noqa: E402
from viability_agi.episodic_journal import EpisodicJournal  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.replay import replay  # noqa: E402

SOURCE = ROOT / "results" / "episodic_v5_formal_shards"
MERGED = ROOT / "results" / "episodic_v5_formal_merged" / "summary.json"
SHARDS = 200
PAIRS_PER_SHARD = 100
EXPECTED_EPISODES = SHARDS * PAIRS_PER_SHARD * 2 * 2  # pairs * arms * (training+target)
EXPECTED_JOURNALS = SHARDS * PAIRS_PER_SHARD * 2


def verify_arm(job: dict) -> tuple[str, list[str], dict[str, int]]:
    errors: list[str] = []
    counts = {"episodes": 0, "memory_journals": 0}
    for segment in ("training", "target"):
        path = Path(job[f"{segment}_path"])
        log = JsonlEventLog(path)
        records = log.read()
        report = replay(path)
        counts["episodes"] += 1
        if not log.verify():
            errors.append(f"{path}: episode chain failed")
        if not report["replayed"]:
            errors.append(f"{path}: replay failed: {report['mismatches']}")
        prefix = "training_" if segment == "training" else ""
        if report["steps"] != job["expected"][f"{prefix}steps"]:
            errors.append(f"{path}: replayed steps differ from summary")
        if report["resources_consumed"] != job["expected"][f"{prefix}resources_consumed"]:
            errors.append(f"{path}: replayed resources differ from summary")
        if damage_event_count(records) != job["expected"][f"{prefix}damage_events"]:
            errors.append(f"{path}: damage count differs from summary")
        if segment == "target" and damage_events_per_hundred(records) != job["expected"]["damage_events_per_hundred"]:
            errors.append(f"{path}: damage rate differs from summary")
    journal = EpisodicJournal(
        Path(job["memory_path"]),
        arm_id=job["arm"],
        life_id=f"life-{job['training_seed']}-{job['target_seed']}",
        projector_version="episodic-projector-v4",
    )
    counts["memory_journals"] += 1
    if not journal.verify():
        errors.append(f"{job['memory_path']}: memory chain failed")
    return job["id"], errors, counts


def main() -> int:
    merged_raw = MERGED.read_bytes()
    payload = json.loads(merged_raw)
    pairs = payload["pairs"]
    assert len(pairs) == SHARDS * PAIRS_PER_SHARD
    jobs = []
    job_episode_paths = set()
    job_memory_paths = set()
    for index, pair in enumerate(pairs):
        shard = SOURCE / f"shard_{index // PAIRS_PER_SHARD}"
        for arm in ("A0", "A1"):
            item = pair[arm]
            train = item["training_world_seed"]
            target = item["seed"]
            training_path = shard / arm / f"training-{train}.jsonl"
            target_path = shard / arm / f"target-{target}.jsonl"
            memory_path = shard / arm / f"life-{train}-{target}.memory.jsonl"
            job_episode_paths.update((training_path, target_path))
            job_memory_paths.add(memory_path)
            jobs.append({
                "id": f"shard_{index // PAIRS_PER_SHARD}/{arm}/{train}->{target}",
                "arm": arm,
                "training_seed": train,
                "target_seed": target,
                "training_path": str(training_path),
                "target_path": str(target_path),
                "memory_path": str(memory_path),
                "expected": item,
            })

    actual_episode_paths = set(SOURCE.glob("shard_*/A*/training-*.jsonl")) | set(SOURCE.glob("shard_*/A*/target-*.jsonl"))
    actual_memory_paths = set(SOURCE.glob("shard_*/A*/life-*.memory.jsonl"))
    assert job_episode_paths == actual_episode_paths
    assert job_memory_paths == actual_memory_paths
    for name, expected_hash in payload["shard_summary_sha256"].items():
        assert hashlib.sha256((SOURCE / name / "summary.json").read_bytes()).hexdigest() == expected_hash

    errors = []
    counts = {"episodes": 0, "memory_journals": 0}
    with ProcessPoolExecutor(max_workers=min(16, os.cpu_count() or 1)) as pool:
        for job_id, job_errors, job_counts in pool.map(verify_arm, jobs):
            errors.extend(f"{job_id}: {error}" for error in job_errors)
            for key in counts:
                counts[key] += job_counts[key]
    assert not errors, "\n".join(errors[:30])
    assert counts == {"episodes": EXPECTED_EPISODES, "memory_journals": EXPECTED_JOURNALS}, counts

    recomputed = summarise(pairs, "formal", 0.05, 5.0)
    for key, value in recomputed.items():
        assert payload["summary"][key] == value, (key, payload["summary"][key], value)
    summary = payload["summary"]
    assert summary["training_lives_with_damage"] == sum(pair["A0"]["training_damage_events"] > 0 for pair in pairs)
    assert summary["A0_total_damage_events"] == sum(pair["A0"]["damage_events"] for pair in pairs)
    assert summary["A1_total_damage_events"] == sum(pair["A1"]["damage_events"] for pair in pairs)
    assert summary["A1_total_transfer_vetoes"] == sum(pair["A1"]["transfer_vetoes"] for pair in pairs)
    assert summary["A1_total_target_only_vetoes"] == sum(pair["A1"]["target_only_vetoes"] for pair in pairs)
    assert summary["engagement_passed"] == transfer_engagement_gate_v4(summary)

    report = {
        "passed": True,
        "pairs": len(pairs),
        "shards": len(payload["shard_summary_sha256"]),
        **counts,
        "all_episode_chains_verified": True,
        "all_memory_chains_verified": True,
        "all_replayed": True,
        "merged_summary_sha256": hashlib.sha256(merged_raw).hexdigest(),
        "verdict": summary["verdict"],
    }
    report_path = MERGED.parent / "local_verification.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
