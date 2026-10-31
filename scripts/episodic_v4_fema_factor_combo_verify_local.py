"""Independently replay every factor-combination pilot episode and recompute every comparison.

Mirror of ``scripts/episodic_v4_fema_factor_verify_local.py`` (bilateral
verification, same script on the server and locally): episode chains, stepwise
replay consistent with the merged summary field-by-field, memory hash chains,
independent recomputation of the ``base_vs_a0`` / ``<arm>_vs_a0`` /
``<arm>_vs_base`` comparisons through the combo merge script's single
implementation, and the A0 cross-check across arms -- parameterized per arm
(``--arm <name>`` verifies the arm's merged artifact against its shard root)
or ``--arm all`` (every combination plus the deliverable
``results/factor_combo_comparisons.json``).

The episode-path layout it expects is the runner's (summary.json + per-arm
per-life episode/memory logs under the arm's shard root
``<source-parent>/factor_combo_<arm>_shards/shard_i/{A0,A1}/``; the reused
BASE root keeps the factor-decomposition layout
``<base-source>/shard_i/{A0,A1}/``).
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
from scripts.episodic_action_probe import damage_events_per_hundred  # noqa: E402
from scripts.episodic_v4_fema_factor_combo_merge import (  # noqa: E402
    BASE_SOURCE_DEFAULT,
    COMBO_ARMS,
    EXPECTED_CHECKPOINT,
    FACTOR_FIELDS,
    FEMA_K,
    PROJECTOR_VERSION,
    COMBO_ARM_FACTOR_STATE,
    check_pair,
    check_shard_protocol,
    cross_check_a0,
    interaction_scan,
    vs_base_comparison,
    vs_a0_comparison,
)

from viability_agi.episodic_journal import EpisodicJournal  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.replay import replay  # noqa: E402


def shard_root_for(name: str, *, base_source: Path, source_parent: Path) -> Path:
    if name == "base":
        return base_source
    return source_parent / f"factor_combo_{name}_shards"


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


def build_jobs(shard_root: Path, pairs: list[dict], *, arm: str, pairs_per_shard: int,
               train0: int, target0: int, where: str) -> list[dict]:
    """Episode/memory jobs for one arm's pairs, with path-set equality checks."""
    jobs = []
    job_episode_paths = set()
    job_memory_paths = set()
    for index, pair in enumerate(pairs):
        shard = shard_root / f"shard_{index // pairs_per_shard}"
        for arm_id in ("A0", "A1"):
            item = pair[arm_id]
            train = item["training_world_seed"]
            target = item["seed"]
            assert item["arm"] == arm_id and item["projector_version"] == PROJECTOR_VERSION
            assert item["training_world_seed"] == train0 + index, f"{where} pair {index}: training seed"
            assert item["seed"] == target0 + index, f"{where} pair {index}: target seed"
            training_path = shard / arm_id / f"training-{train}.jsonl"
            target_path = shard / arm_id / f"target-{target}.jsonl"
            memory_path = shard / arm_id / f"life-{train}-{target}.memory.jsonl"
            job_episode_paths.update((training_path, target_path))
            job_memory_paths.add(memory_path)
            jobs.append({
                "id": f"{where}/shard_{index // pairs_per_shard}/{arm_id}/{train}->{target}",
                "arm": arm_id,
                "training_seed": train,
                "target_seed": target,
                "training_path": str(training_path),
                "target_path": str(target_path),
                "memory_path": str(memory_path),
                "expected": item,
            })
    actual_episode_paths = set(shard_root.glob("shard_*/A*/training-*.jsonl")) | set(
        shard_root.glob("shard_*/A*/target-*.jsonl")
    )
    actual_memory_paths = set(shard_root.glob("shard_*/A*/life-*.memory.jsonl"))
    assert job_episode_paths == actual_episode_paths, f"{where}: episode path set mismatch"
    assert job_memory_paths == actual_memory_paths, f"{where}: memory path set mismatch"
    return jobs


def verify_one_arm(arm: str, *, base_source: Path, source_parent: Path, merged_root: Path,
                   shards: int, pairs_per_shard: int, train0: int, target0: int, mode: str,
                   workers: int, replay_base: bool | None = None) -> tuple[dict, list[dict], dict[str, dict]]:
    """Replay one arm (and the reused BASE root for the standalone per-arm mode).

    ``replay_base`` defaults to True for the standalone per-arm invocation and
    False under ``--arm all`` (the base root is replayed exactly once there).
    The base shard payloads are always re-read and protocol-checked; only the
    replay work is conditional.
    """
    if replay_base is None:
        replay_base = True
    include_replay = [arm] + (["base"] if arm != "base" and replay_base else [])
    merged_path = merged_root / arm / "summary.json"
    merged_raw = merged_path.read_bytes()
    payload = json.loads(merged_raw)
    protocol = payload["protocol"]
    assert protocol["arm"] == arm, "merged protocol: arm"
    assert protocol["mode"] == mode, "merged protocol: mode"
    assert protocol["checkpoint_sha256"] == EXPECTED_CHECKPOINT, "merged protocol: checkpoint"
    assert protocol["preregistration"], "merged protocol: preregistration"
    assert protocol["fema_baseline"] is True and protocol["fema_k"] == FEMA_K, "merged protocol: fema identity"
    assert protocol["base_source"].endswith(BASE_SOURCE_DEFAULT), "merged protocol: base_source"
    for field in FACTOR_FIELDS:
        assert protocol["arm_factor_state"][field] == COMBO_ARM_FACTOR_STATE[arm][field], (
            f"merged protocol: arm_factor_state.{field}"
        )
    train_end = train0 + shards * pairs_per_shard
    target_end = target0 + shards * pairs_per_shard
    assert protocol["training_seed_range"] == [train0, train_end - 1], "merged protocol: training seeds"
    assert protocol["target_seed_range"] == [target0, target_end - 1], "merged protocol: target seeds"
    assert protocol["pairs"] == shards * pairs_per_shard, "merged protocol: pairs"

    # Shard re-read: protocol + factor identity + chain/replay flags, and the
    # merged pairs must equal the shard payloads byte-for-byte.
    include_arms = [arm] + (["base"] if arm != "base" else [])
    shard_pairs = {}
    for name in include_arms:
        shard_root = shard_root_for(name, base_source=base_source, source_parent=source_parent)
        own_pairs = []
        for i in range(shards):
            raw = (shard_root / f"shard_{i}" / "summary.json").read_bytes()
            assert hashlib.sha256(raw).hexdigest() == protocol["shard_summary_sha256"][name][f"shard_{i}"], (
                f"{name} shard_{i}: summary hash"
            )
            shard_payload = json.loads(raw)
            check_shard_protocol(
                shard_payload["protocol"], arm=name, mode=mode, pairs_per_shard=pairs_per_shard,
                where=f"{name} shard_{i} protocol",
            )
            assert shard_payload["protocol"]["training_seed_start"] == train0 + i * pairs_per_shard
            assert shard_payload["protocol"]["target_seed_start"] == target0 + i * pairs_per_shard
            assert shard_payload["summary"]["all_episode_chains_verified"] is True, f"{name} shard_{i}: chains"
            assert shard_payload["summary"]["all_memory_chains_verified"] is True, f"{name} shard_{i}: memory chains"
            assert shard_payload["summary"]["all_replayed"] is True, f"{name} shard_{i}: replay"
            for offset, pair in enumerate(shard_payload["pairs"]):
                check_pair(pair, arm=name, where=f"{name} shard_{i} offset {offset}")
            own_pairs.extend(shard_payload["pairs"])
        shard_pairs[name] = own_pairs
    for name in include_arms:
        assert payload["pairs"][name] == shard_pairs[name], f"merged pairs differ from the {name} shard payloads"
    cross_check_a0(shard_pairs)

    # Full replay of every episode in the included roots (base only once per run).
    jobs = []
    for name in include_replay:
        jobs.extend(build_jobs(
            shard_root_for(name, base_source=base_source, source_parent=source_parent),
            shard_pairs[name], arm=name,
            pairs_per_shard=pairs_per_shard, train0=train0, target0=target0, where=name,
        ))
    errors = []
    counts = {"episodes": 0, "memory_journals": 0}
    expected_episodes = len(include_replay) * shards * pairs_per_shard * 4  # pairs * (A0+A1) * (training+target)
    expected_journals = len(include_replay) * shards * pairs_per_shard * 2  # pairs * (A0+A1)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for job_id, job_errors, job_counts in pool.map(verify_arm, jobs):
            errors.extend(f"{job_id}: {error}" for error in job_errors)
            for key in counts:
                counts[key] += job_counts[key]
    assert not errors, "\n".join(errors[:30])
    assert counts == {"episodes": expected_episodes, "memory_journals": expected_journals}, counts

    # Independent recomputation of the comparisons through the merge module.
    recomputed = {
        "base_vs_a0": vs_a0_comparison(shard_pairs["base"], mode, "base_vs_a0"),
    }
    if arm != "base":
        recomputed[f"{arm}_vs_base"] = vs_base_comparison(shard_pairs["base"], shard_pairs[arm], mode, arm)
        recomputed[f"{arm}_vs_a0"] = vs_a0_comparison(shard_pairs[arm], mode, f"{arm}_vs_a0")
    assert payload["comparisons"] == recomputed, f"{arm}: comparisons differ on recomputation"

    report = {
        "passed": True,
        "arm": arm,
        "pairs_per_arm": shards * pairs_per_shard,
        "arms_replayed": include_replay,
        **counts,
        "all_episode_chains_verified": True,
        "all_memory_chains_verified": True,
        "all_replayed": True,
        "A0_records_identical_across_arms": True,
        "comparisons_recomputed": sorted(recomputed),
        "merged_summary_sha256": hashlib.sha256(merged_raw).hexdigest(),
        "factor_attribution": {
            label: comp["factor_attribution"]
            for label, comp in payload["comparisons"].items()
            if "factor_attribution" in comp
        },
        "three_states": {
            label: comp["three_state"] for label, comp in payload["comparisons"].items() if "three_state" in comp
        },
    }
    report_path = merged_root / arm / "local_verification.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report, shard_pairs[arm], protocol["shard_summary_sha256"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", choices=list(COMBO_ARMS) + ["all"], required=True)
    parser.add_argument("--shards", type=int, default=10)
    parser.add_argument("--pairs-per-shard", type=int, default=100)
    parser.add_argument("--train0", type=int, default=998000)
    parser.add_argument("--target0", type=int, default=999000)
    parser.add_argument("--base-source", default=None,
                        help=f"reused BASE shard root (default: {BASE_SOURCE_DEFAULT})")
    parser.add_argument("--source-parent", default=None,
                        help="parent of the combination shard roots (default: results)")
    parser.add_argument("--merged-root", default=None)
    parser.add_argument("--out", default=None,
                        help="deliverable comparisons JSON for --arm all "
                             "(default: results/factor_combo_comparisons.json)")
    parser.add_argument("--workers", type=int, default=min(16, os.cpu_count() or 1))
    parser.add_argument("--expect-mode", choices=("formal", "pilot"), default="formal")
    args = parser.parse_args()
    base_source = Path(args.base_source) if args.base_source else ROOT / BASE_SOURCE_DEFAULT
    source_parent = Path(args.source_parent) if args.source_parent else ROOT / "results"
    merged_root = Path(args.merged_root) if args.merged_root else ROOT / "results" / "factor_combo_merged"
    arms = list(COMBO_ARMS) if args.arm == "all" else [args.arm]

    all_reports = {}
    base_pairs = None
    for arm in arms:
        report, pairs, hashes = verify_one_arm(
            arm,
            base_source=base_source,
            source_parent=source_parent,
            merged_root=merged_root,
            shards=args.shards,
            pairs_per_shard=args.pairs_per_shard,
            train0=args.train0,
            target0=args.target0,
            mode=args.expect_mode,
            workers=args.workers,
            replay_base=False if args.arm == "all" else None,
        )
        all_reports[arm] = report
        if arm == "base":
            base_pairs = pairs
        print(f"VERIFIED_ARM={arm} episodes={report['episodes']}")

    if args.arm == "all":
        # The deliverable JSON must match the recomputation from the replayed pairs.
        comparisons_path = Path(args.out) if args.out else ROOT / "results" / "factor_combo_comparisons.json"
        payload = json.loads(comparisons_path.read_bytes())
        recomputed = {"base_vs_a0": vs_a0_comparison(base_pairs, args.expect_mode, "base_vs_a0")}
        for arm in COMBO_ARMS:
            arm_pairs = _pairs_from_shards(
                shard_root_for(arm, base_source=base_source, source_parent=source_parent),
                args.shards, args.pairs_per_shard,
            )
            recomputed[f"{arm}_vs_base"] = vs_base_comparison(base_pairs, arm_pairs, args.expect_mode, arm)
            recomputed[f"{arm}_vs_a0"] = vs_a0_comparison(arm_pairs, args.expect_mode, f"{arm}_vs_a0")
        assert payload["comparisons"] == recomputed, "deliverable comparisons differ on recomputation"
        assert payload["interaction_scan"] == interaction_scan(recomputed), "interaction scan differs on recomputation"
        for arm in ["base"] + list(COMBO_ARMS):
            shard_root = shard_root_for(arm, base_source=base_source, source_parent=source_parent)
            assert payload["protocol"]["shard_summary_sha256"][arm] == _shard_hashes(shard_root, args.shards), (
                f"{arm}: shard hashes in the deliverable differ"
            )
        report_path = comparisons_path.parent / "factor_combo_verify_report.json"
        report_path.write_text(
            json.dumps({"passed": True, "arms": all_reports}, indent=2) + "\n", encoding="utf-8"
        )
        print(f"VERIFY_REPORT={report_path}")
    print(json.dumps({"passed": True, "arms": all_reports}, indent=2))
    return 0


def _pairs_from_shards(shard_root: Path, shards: int, pairs_per_shard: int) -> list[dict]:
    pairs = []
    for i in range(shards):
        pairs.extend(json.loads((shard_root / f"shard_{i}" / "summary.json").read_bytes())["pairs"])
    return pairs


def _shard_hashes(shard_root: Path, shards: int) -> dict[str, str]:
    return {
        f"shard_{i}": hashlib.sha256((shard_root / f"shard_{i}" / "summary.json").read_bytes()).hexdigest()
        for i in range(shards)
    }


if __name__ == "__main__":
    raise SystemExit(main())
