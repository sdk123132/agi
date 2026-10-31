"""Independently replay every ablation formal episode and verify every memory chain.

Mirror of ``scripts/episodic_v5_verify_local.py`` (registered ablation
preregistration §8/§10 step 3): episode chains, stepwise replay consistent with
the merged summary field-by-field, memory hash chains, independent recomputation
of ``summarise`` and the engagement gate — parameterized per ablation and seed
segment (preregistration §3 / §11.1-D1). The ablation identity assertions
(``ablated_component``, the three component booleans, checkpoint hash) are an
independent recheck of the merge script's protocol assertions; the component
verdict is re-derived through the merge script's single registered
implementation.

Ablation identity lives in the summary protocol blocks (the ablated
configuration keeps ``projector_version="episodic-projector-v4"``, prereg §2.1),
so journals are verified against the registered projector version like v5.
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import argparse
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
from scripts.episodic_v4_ablation_merge import (  # noqa: E402
    ABLATION_FIELD,
    EXPECTED_CHECKPOINT,
    PROJECTOR_VERSION,
    V5_DAMAGE_CI_LOWER,
    component_verdict,
)
from viability_agi.episodic_journal import EpisodicJournal  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.replay import replay  # noqa: E402

# Registered seed segments (preregistration §3 / §11.1-D1).
REGISTERED_SEGMENTS = {
    "clock": (932_000, 937_000),
    "action_key": (942_000, 947_000),
    "distance_band": (952_000, 957_000),
}


def check_protocol(protocol: dict, *, name: str, mode: str, train0: int, target0: int,
                   shards: int, pairs_per_shard: int, where: str) -> None:
    """Ablation identity + registered configuration, shared by shard and merged checks.

    Shard protocols carry ``training_seed_start``/``target_seed_start``/``pairs``;
    the merged protocol carries ``training_seed_range``/``target_seed_range``/
    ``shards``/``pairs_per_shard``/``pairs``. Seed starts are checked by the
    caller against the shard index.
    """
    ablated_field = ABLATION_FIELD[name]
    assert protocol["mode"] == mode, f"{where}: mode"
    assert protocol["ablated_component"] == name, f"{where}: ablated_component"
    assert protocol[ablated_field] is False, f"{where}: {ablated_field} must be disabled"
    for other in ABLATION_FIELD.values():
        if other != ablated_field:
            assert protocol[other] is True, f"{where}: {other} must stay enabled"
    assert protocol["projector_version"] == PROJECTOR_VERSION, f"{where}: projector_version"
    assert protocol["checkpoint_sha256"] == EXPECTED_CHECKPOINT, f"{where}: checkpoint_sha256"
    assert protocol["geometric_hazard_veto"] is False, f"{where}: geometric_hazard_veto"
    assert protocol["online_learning"] is False, f"{where}: online_learning"
    assert protocol["horizon"] == 300, f"{where}: horizon"
    if "training_seed_start" in protocol:  # shard-level protocol
        assert protocol["pairs"] == pairs_per_shard, f"{where}: pairs"
    else:  # merged-level protocol
        assert protocol["training_seed_range"] == [train0, train0 + shards * pairs_per_shard - 1], f"{where}: training_seed_range"
        assert protocol["target_seed_range"] == [target0, target0 + shards * pairs_per_shard - 1], f"{where}: target_seed_range"
        assert protocol["shards"] == shards and protocol["pairs_per_shard"] == pairs_per_shard, f"{where}: shard layout"
        assert protocol["pairs"] == shards * pairs_per_shard, f"{where}: pairs"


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
        projector_version=PROJECTOR_VERSION,
    )
    counts["memory_journals"] += 1
    if not journal.verify():
        errors.append(f"{job['memory_path']}: memory chain failed")
    return job["id"], errors, counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ablate", choices=sorted(REGISTERED_SEGMENTS), required=True)
    parser.add_argument("--shards", type=int, default=30)
    parser.add_argument("--pairs-per-shard", type=int, default=100)
    parser.add_argument("--train0", type=int, default=None,
                        help="default: registered segment for --ablate (prereg §3 / §11.1-D1)")
    parser.add_argument("--target0", type=int, default=None,
                        help="default: registered segment for --ablate (prereg §3 / §11.1-D1)")
    parser.add_argument("--source", default=None,
                        help="shard root (default: results/episodic_v4_ablation_<name>_shards, same rule as the merge script)")
    parser.add_argument("--out", default=None,
                        help="merged directory (default: results/episodic_v4_ablation_<name>_merged, same rule as the merge script)")
    parser.add_argument("--expect-mode", choices=("formal", "pilot"), default="formal",
                        help="'pilot' exists only for dev smoke of this verifier; formal runs use the default")
    args = parser.parse_args()
    name = args.ablate
    train0, target0 = REGISTERED_SEGMENTS[name]
    train0 = args.train0 if args.train0 is not None else train0
    target0 = args.target0 if args.target0 is not None else target0
    source = Path(args.source) if args.source else ROOT / "results" / f"episodic_v4_ablation_{name}_shards"
    out_dir = Path(args.out) if args.out else ROOT / "results" / f"episodic_v4_ablation_{name}_merged"
    merged_path = out_dir / "summary.json"
    expected_episodes = args.shards * args.pairs_per_shard * 4  # pairs * arms * (training+target)
    expected_journals = args.shards * args.pairs_per_shard * 2

    merged_raw = merged_path.read_bytes()
    payload = json.loads(merged_raw)
    pairs = payload["pairs"]
    assert len(pairs) == args.shards * args.pairs_per_shard, len(pairs)
    check_protocol(
        payload["protocol"], name=name, mode=args.expect_mode, train0=train0, target0=target0,
        shards=args.shards, pairs_per_shard=args.pairs_per_shard, where="merged protocol",
    )

    jobs = []
    job_episode_paths = set()
    job_memory_paths = set()
    for index, pair in enumerate(pairs):
        shard = source / f"shard_{index // args.pairs_per_shard}"
        assert pair["A0"]["training_action_sequence"] == pair["A1"]["training_action_sequence"], (
            f"shard_{index // args.pairs_per_shard} offset {index % args.pairs_per_shard}: training action sequences differ"
        )
        for arm in ("A0", "A1"):
            item = pair[arm]
            train = item["training_world_seed"]
            target = item["seed"]
            assert item["arm"] == arm and item["projector_version"] == PROJECTOR_VERSION
            training_path = shard / arm / f"training-{train}.jsonl"
            target_path = shard / arm / f"target-{target}.jsonl"
            memory_path = shard / arm / f"life-{train}-{target}.memory.jsonl"
            job_episode_paths.update((training_path, target_path))
            job_memory_paths.add(memory_path)
            jobs.append({
                "id": f"shard_{index // args.pairs_per_shard}/{arm}/{train}->{target}",
                "arm": arm,
                "training_seed": train,
                "target_seed": target,
                "training_path": str(training_path),
                "target_path": str(target_path),
                "memory_path": str(memory_path),
                "expected": item,
            })
        # Ablation semantics at pair level (independent recheck of the merge assertions).
        a0, a1 = pair["A0"], pair["A1"]
        assert a0["recall_scope"] == "none" and a0["counterevidence"] is False
        assert a0["min_damage_support"] == 0 and a0["life_step_offset"] == 0
        assert a1["recall_scope"] == "life" and a1["counterevidence"] is True and a1["min_damage_support"] == 2
        if name == "clock":
            assert a1["life_step_offset"] == 0, "clock ablation must run with life_step_offset=0"
        else:
            assert a1["life_step_offset"] == a1["training_steps"], (
                f"{name} ablation must keep the continuous life clock (life_step_offset == training_steps)"
            )

    actual_episode_paths = set(source.glob("shard_*/A*/training-*.jsonl")) | set(source.glob("shard_*/A*/target-*.jsonl"))
    actual_memory_paths = set(source.glob("shard_*/A*/life-*.memory.jsonl"))
    assert job_episode_paths == actual_episode_paths
    assert job_memory_paths == actual_memory_paths
    for name_shard, expected_hash in payload["shard_summary_sha256"].items():
        assert hashlib.sha256((source / name_shard / "summary.json").read_bytes()).hexdigest() == expected_hash
    for i in range(args.shards):
        shard_payload = json.loads((source / f"shard_{i}" / "summary.json").read_bytes())
        check_protocol(
            shard_payload["protocol"], name=name, mode=args.expect_mode, train0=train0, target0=target0,
            shards=args.shards, pairs_per_shard=args.pairs_per_shard, where=f"shard_{i} protocol",
        )
        assert shard_payload["protocol"]["training_seed_start"] == train0 + i * args.pairs_per_shard, f"shard_{i}: training seeds"
        assert shard_payload["protocol"]["target_seed_start"] == target0 + i * args.pairs_per_shard, f"shard_{i}: target seeds"
    train_end = train0 + args.shards * args.pairs_per_shard
    target_end = target0 + args.shards * args.pairs_per_shard
    assert sorted(pair["A0"]["training_world_seed"] for pair in pairs) == list(range(train0, train_end))
    assert sorted(pair["A0"]["seed"] for pair in pairs) == list(range(target0, target_end))
    assert len({(pair["A0"]["training_world_seed"], pair["A0"]["seed"]) for pair in pairs}) == len(pairs)

    errors = []
    counts = {"episodes": 0, "memory_journals": 0}
    with ProcessPoolExecutor(max_workers=min(16, os.cpu_count() or 1)) as pool:
        for job_id, job_errors, job_counts in pool.map(verify_arm, jobs):
            errors.extend(f"{job_id}: {error}" for error in job_errors)
            for key in counts:
                counts[key] += job_counts[key]
    assert not errors, "\n".join(errors[:30])
    assert counts == {"episodes": expected_episodes, "memory_journals": expected_journals}, counts

    recomputed = summarise(pairs, "formal", 0.05, 5.0)
    summary = payload["summary"]
    assert summary["training_lives_with_damage"] == sum(pair["A0"]["training_damage_events"] > 0 for pair in pairs)
    assert summary["A0_total_damage_events"] == sum(pair["A0"]["damage_events"] for pair in pairs)
    assert summary["A1_total_damage_events"] == sum(pair["A1"]["damage_events"] for pair in pairs)
    assert summary["A1_total_transfer_vetoes"] == sum(pair["A1"]["transfer_vetoes"] for pair in pairs)
    assert summary["A1_total_target_only_vetoes"] == sum(pair["A1"]["target_only_vetoes"] for pair in pairs)
    assert summary["engagement_passed"] == transfer_engagement_gate_v4(summary)
    for key, value in recomputed.items():
        if key == "verdict":
            # The merge flips the formal verdict to INDETERMINATE when the
            # engagement gate fails; the machine verdict is stored separately.
            expected_verdict = value if summary["engagement_passed"] else "INDETERMINATE"
            assert summary["verdict"] == expected_verdict, ("verdict", summary["verdict"], expected_verdict)
        else:
            assert summary[key] == value, (key, summary[key], value)
    assert summary["machine_verdict_before_engagement_gate"] == recomputed["verdict"]
    assert summary["component_verdict"] == component_verdict(recomputed["damage_difference_ci95"])
    assert summary["component_verdict_reference_bounds"] == {
        "minimum_effect": 0.05,
        "v5_damage_ci_lower_bound": V5_DAMAGE_CI_LOWER,
    }

    report = {
        "passed": True,
        "ablated_component": name,
        "pairs": len(pairs),
        "shards": len(payload["shard_summary_sha256"]),
        **counts,
        "all_episode_chains_verified": True,
        "all_memory_chains_verified": True,
        "all_replayed": True,
        "merged_summary_sha256": hashlib.sha256(merged_raw).hexdigest(),
        "machine_verdict_before_engagement_gate": summary["machine_verdict_before_engagement_gate"],
        "verdict": summary["verdict"],
        "component_verdict": summary["component_verdict"],
    }
    report_path = out_dir / "local_verification.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
