"""Independently replay every FEMA-comparison formal episode and verify every memory chain.

Mirror of ``scripts/episodic_v4_ablation_verify_local.py`` (preregistration §5:
bilateral verification — server + local, same script): episode chains, stepwise
replay consistent with the merged summary field-by-field, memory hash chains,
independent recomputation of ``summarise``, the participation gates and all
three registered comparisons — parameterized per variant (``--variant v41`` /
``fema`` / ``fema_akoff``, docs/50 §A) and seed segment (preregistration §3).
The variant identity assertions (``ablated_component`` / ``fema_baseline`` /
``fema_k``) are an independent recheck of the merge script's protocol
assertions; the three-state outputs are re-derived through the merge script's
single registered implementation. The other variant's shards are
protocol-checked, hash-checked and cross-checked for identical A0 records; its
episodes are fully replayed by the other variant's own invocation of this
script. For ``fema_akoff`` the other side is the registered v41 merged
artifact itself (V41 is never re-run): its file hash is checked against the
``other_variant`` provenance in the fema_akoff merged summary, its registered
``v41_vs_a0`` block is re-derived from its stored pairs, and the
``fema_akoff_comparisons.json`` deliverable is checked against the
recomputation.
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
from scripts.episodic_v4_fema_merge import (  # noqa: E402
    COMPARISONS_OUT,
    PROJECTOR_VERSION,
    THREE_STATE,
    VARIANT_MERGED,
    VARIANT_SOURCE,
    V41_MERGED_SOURCE,
    build_comparisons,
    check_merged_protocol,
    check_pair,
    check_shard_protocol,
    cross_check_a0,
    engagement_block,
    final_state,
)
from viability_agi.episodic_journal import EpisodicJournal  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.replay import replay  # noqa: E402


def check_protocol(protocol: dict, *, variant: str, mode: str, train0: int, target0: int,
                   shards: int, pairs_per_shard: int, where: str) -> None:
    """Shard-level protocol identity; seed starts are checked by the caller."""
    check_shard_protocol(protocol, variant=variant, mode=mode, pairs_per_shard=pairs_per_shard, where=where)
    assert protocol["pairs"] == pairs_per_shard, f"{where}: pairs"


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
    parser.add_argument("--variant", choices=("v41", "fema", "fema_akoff"), required=True)
    parser.add_argument("--shards", type=int, default=30)
    parser.add_argument("--pairs-per-shard", type=int, default=100)
    parser.add_argument("--train0", type=int, default=990000)
    parser.add_argument("--target0", type=int, default=995000)
    parser.add_argument("--source", default=None,
                        help="own-variant shard root (default: results/<VARIANT_SOURCE[variant]>, same rule as the merge script)")
    parser.add_argument("--source-other", default=None,
                        help="other-variant shard root (default: results/<VARIANT_SOURCE[other]>, same rule as the merge script); "
                             "for fema_akoff the path of the v41 merged summary.json (default: results/<V41_MERGED_SOURCE>)")
    parser.add_argument("--out", default=None,
                        help="merged directory (default: results/<VARIANT_MERGED[variant]>, same rule as the merge script)")
    parser.add_argument("--expect-mode", choices=("formal", "pilot"), default="formal",
                        help="'pilot' exists only for dev smoke of this verifier; formal runs use the default")
    args = parser.parse_args()
    variant = args.variant
    other = "fema" if variant == "v41" else "v41"
    train0, target0 = args.train0, args.target0
    source = Path(args.source) if args.source else ROOT / "results" / VARIANT_SOURCE[variant]
    if variant == "fema_akoff":
        source_other = Path(args.source_other) if args.source_other else ROOT / "results" / V41_MERGED_SOURCE
    else:
        source_other = Path(args.source_other) if args.source_other else ROOT / "results" / VARIANT_SOURCE[other]
    out_dir = Path(args.out) if args.out else ROOT / "results" / VARIANT_MERGED[variant]
    merged_path = out_dir / "summary.json"
    expected_episodes = args.shards * args.pairs_per_shard * 4  # pairs * arms * (training+target)
    expected_journals = args.shards * args.pairs_per_shard * 2

    merged_raw = merged_path.read_bytes()
    payload = json.loads(merged_raw)
    pairs = payload["pairs"]
    assert len(pairs) == args.shards * args.pairs_per_shard, len(pairs)
    check_merged_protocol(
        payload["protocol"], variant=variant, mode=args.expect_mode, train0=train0, target0=target0,
        shards=args.shards, pairs_per_shard=args.pairs_per_shard, where="merged protocol",
    )

    jobs = []
    job_episode_paths = set()
    job_memory_paths = set()
    for index, pair in enumerate(pairs):
        shard = source / f"shard_{index // args.pairs_per_shard}"
        check_pair(pair, variant=variant, where=f"shard_{index // args.pairs_per_shard} offset {index % args.pairs_per_shard}")
        for arm in ("A0", "A1"):
            item = pair[arm]
            train = item["training_world_seed"]
            target = item["seed"]
            assert item["arm"] == arm and item["projector_version"] == PROJECTOR_VERSION
            assert item["training_world_seed"] == train0 + index, f"pair {index}: training seed"
            assert item["seed"] == target0 + index, f"pair {index}: target seed"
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

    actual_episode_paths = set(source.glob("shard_*/A*/training-*.jsonl")) | set(source.glob("shard_*/A*/target-*.jsonl"))
    actual_memory_paths = set(source.glob("shard_*/A*/life-*.memory.jsonl"))
    assert job_episode_paths == actual_episode_paths
    assert job_memory_paths == actual_memory_paths
    for name_shard, expected_hash in payload["shard_summary_sha256"].items():
        assert hashlib.sha256((source / name_shard / "summary.json").read_bytes()).hexdigest() == expected_hash
    if variant == "fema_akoff":
        for name, expected_hash in payload["cross_variant_merged_summary_sha256"].items():
            assert hashlib.sha256(source_other.read_bytes()).hexdigest() == expected_hash
    else:
        for name_shard, expected_hash in payload["cross_variant_shard_summary_sha256"].items():
            assert hashlib.sha256((source_other / name_shard / "summary.json").read_bytes()).hexdigest() == expected_hash
    train_end = train0 + args.shards * args.pairs_per_shard
    target_end = target0 + args.shards * args.pairs_per_shard

    # Own variant: full shard protocol recheck (independent of the merge run).
    own_pairs = []
    for i in range(args.shards):
        shard_payload = json.loads((source / f"shard_{i}" / "summary.json").read_bytes())
        check_protocol(
            shard_payload["protocol"], variant=variant, mode=args.expect_mode, train0=train0, target0=target0,
            shards=args.shards, pairs_per_shard=args.pairs_per_shard, where=f"shard_{i} protocol",
        )
        assert shard_payload["protocol"]["training_seed_start"] == train0 + i * args.pairs_per_shard, f"shard_{i}: training seeds"
        assert shard_payload["protocol"]["target_seed_start"] == target0 + i * args.pairs_per_shard, f"shard_{i}: target seeds"
        assert shard_payload["summary"]["all_episode_chains_verified"] is True, f"shard_{i}: episode chains"
        assert shard_payload["summary"]["all_memory_chains_verified"] is True, f"shard_{i}: memory chains"
        assert shard_payload["summary"]["all_replayed"] is True, f"shard_{i}: replay"
        own_pairs.extend(shard_payload["pairs"])
    assert own_pairs == pairs, "merged pairs differ from the shard payloads"

    # Other variant: protocol + hash recheck (its episodes are replayed by its
    # own invocation of this script on the same side). For fema_akoff the
    # other side is the registered v41 merged artifact itself (docs/50 §A:
    # V41 is never re-run), so the whole-artifact protocol check replaces the
    # per-shard loop.
    other_merged = None
    if variant == "fema_akoff":
        other_raw = source_other.read_bytes()
        other_merged = json.loads(other_raw)
        check_merged_protocol(
            other_merged["protocol"], variant="v41", mode="formal", train0=train0, target0=target0,
            shards=args.shards, pairs_per_shard=args.pairs_per_shard, where="v41 merged protocol",
        )
        other_pairs = other_merged["pairs"]
    else:
        for i in range(args.shards):
            shard_payload = json.loads((source_other / f"shard_{i}" / "summary.json").read_bytes())
            check_protocol(
                shard_payload["protocol"], variant=other, mode=args.expect_mode, train0=train0, target0=target0,
                shards=args.shards, pairs_per_shard=args.pairs_per_shard, where=f"other shard_{i} protocol",
            )
            assert shard_payload["protocol"]["training_seed_start"] == train0 + i * args.pairs_per_shard, f"other shard_{i}: training seeds"
            assert shard_payload["protocol"]["target_seed_start"] == target0 + i * args.pairs_per_shard, f"other shard_{i}: target seeds"
            assert shard_payload["summary"]["all_episode_chains_verified"] is True, f"other shard_{i}: episode chains"
            assert shard_payload["summary"]["all_memory_chains_verified"] is True, f"other shard_{i}: memory chains"
            assert shard_payload["summary"]["all_replayed"] is True, f"other shard_{i}: replay"
            other_pairs.extend(shard_payload["pairs"])
    assert len(other_pairs) == args.shards * args.pairs_per_shard
    assert sorted(other_pair["A0"]["training_world_seed"] for other_pair in other_pairs) == list(range(train0, train_end))
    assert sorted(other_pair["A0"]["seed"] for other_pair in other_pairs) == list(range(target0, target_end))
    assert sorted(pair["A0"]["training_world_seed"] for pair in pairs) == list(range(train0, train_end))
    assert sorted(pair["A0"]["seed"] for pair in pairs) == list(range(target0, target_end))
    assert len({(pair["A0"]["training_world_seed"], pair["A0"]["seed"]) for pair in pairs}) == len(pairs)
    cross_check_a0(pairs, other_pairs) if variant == "v41" else cross_check_a0(other_pairs, pairs)

    errors = []
    counts = {"episodes": 0, "memory_journals": 0}
    with ProcessPoolExecutor(max_workers=min(16, os.cpu_count() or 1)) as pool:
        for job_id, job_errors, job_counts in pool.map(verify_arm, jobs):
            errors.extend(f"{job_id}: {error}" for error in job_errors)
            for key in counts:
                counts[key] += job_counts[key]
    assert not errors, "\n".join(errors[:30])
    assert counts == {"episodes": expected_episodes, "memory_journals": expected_journals}, counts

    # Independent recomputation of the primary summary (registered v4 semantics).
    recomputed = summarise(pairs, args.expect_mode, 0.05, 5.0)
    summary = payload["summary"]
    gate = engagement_block(pairs)
    for key in ("training_lives_with_damage", "A0_total_damage_events", "A1_total_damage_events",
                "A1_total_transfer_vetoes", "A1_total_target_only_vetoes", "engagement_passed"):
        assert summary[key] == gate[key], (key, summary[key], gate[key])
    for key, value in recomputed.items():
        if key == "verdict":
            # The merge flips the formal verdict to INDETERMINATE when the
            # participation gate fails; the machine verdict is stored separately.
            expected_verdict = value if summary["engagement_passed"] else "INDETERMINATE"
            assert summary["verdict"] == expected_verdict, ("verdict", summary["verdict"], expected_verdict)
        else:
            assert summary[key] == value, (key, summary[key], value)
    if args.expect_mode == "formal":
        assert summary["machine_verdict_before_engagement_gate"] == recomputed["verdict"]
        assert summary["three_state"] == THREE_STATE[summary["verdict"]]
    else:
        expected = final_state(recomputed["damage_difference_ci95"], recomputed["steps_difference_ci95"],
                               summary["engagement_passed"], args.expect_mode)
        assert summary["three_state"] == expected["three_state"]
    assert summary["protection_passed"] == (recomputed["steps_difference_ci95"][0] >= -5.0)

    # Independent recomputation of all three registered comparisons.
    if variant == "v41":
        recomputed_comparisons = build_comparisons(pairs, other_pairs, args.expect_mode)
    else:
        recomputed_comparisons = build_comparisons(other_pairs, pairs, args.expect_mode, fema_name=variant)
    assert payload["registered_comparisons"] == recomputed_comparisons, "registered comparisons differ on recomputation"
    if variant == "fema_akoff":
        # docs/50 §A recheck: the V41-vs-A0 block recomputed from the reused
        # merged pairs must equal the registered block in that artifact, and
        # the comparisons deliverable must match the recomputation.
        assert recomputed_comparisons["v41_vs_a0"] == other_merged["registered_comparisons"]["v41_vs_a0"], (
            "v41_vs_a0 recomputation differs from the registered v41 merged artifact"
        )
        comparisons_path = ROOT / "results" / COMPARISONS_OUT["fema_akoff"]
        comparisons_payload = json.loads(comparisons_path.read_bytes())
        assert comparisons_payload["comparisons"] == recomputed_comparisons, "fema_akoff comparisons JSON differs"
        assert comparisons_payload["protocol"]["other_sha256"] == hashlib.sha256(other_raw).hexdigest(), (
            "fema_akoff comparisons JSON: other_sha256"
        )
        assert comparisons_payload["protocol"]["merged_summary_sha256"] == hashlib.sha256(merged_raw).hexdigest(), (
            "fema_akoff comparisons JSON: merged_summary_sha256"
        )

    report = {
        "passed": True,
        "variant": variant,
        "pairs": len(pairs),
        "shards": len(payload["shard_summary_sha256"]),
        **counts,
        "all_episode_chains_verified": True,
        "all_memory_chains_verified": True,
        "all_replayed": True,
        "cross_variant_shards_protocol_and_hash_verified": True,
        "A0_records_identical_across_variants": True,
        "registered_comparisons_recomputed": True,
        "merged_summary_sha256": hashlib.sha256(merged_raw).hexdigest(),
        "machine_verdict_before_engagement_gate": summary.get("machine_verdict_before_engagement_gate"),
        "verdict": summary.get("verdict"),
        "three_states": {label: comp["three_state"] for label, comp in payload["registered_comparisons"].items()},
    }
    report_path = out_dir / "local_verification.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
