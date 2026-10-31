"""Validate and merge the preregistered 200-shard v5 power-replication formal experiment.

Primary verdict logic is byte-for-byte the registered v4 semantics
(same summarise, same engagement gate, same thresholds). Secondary
pre-registered analyses (CUPED adjustment, v4+v5 meta-analysis) are
computed into a separate block and never feed the verdict.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.episodic_action_probe import summarise  # noqa: E402
from scripts.episodic_cross_world_v4_probe import transfer_engagement_gate_v4  # noqa: E402

SOURCE = ROOT / "results" / "episodic_v5_formal_shards"
OUT = ROOT / "results" / "episodic_v5_formal_merged"
EXPECTED_CHECKPOINT = "ccfef8030fcc4913bb3e07356d50d7618da1ece5b0817275b95074432271da0e"
SHARDS = 200
PAIRS_PER_SHARD = 100
TRAIN0 = 680_000
TARGET0 = 701_000


def bootstrap_ci(differences: list[float], resamples: int = 20_000) -> tuple[float, float]:
    """Identical algorithm to viability_agi.stats.paired_bootstrap_ci (fixed RNG seed)."""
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


def cuped(values: list[float], covariates: list[float]) -> dict:
    """Pre-registered CUPED adjustment: v - theta*(x - mean(x))."""
    assert len(values) == len(covariates) and values
    mean_v = statistics.fmean(values)
    mean_x = statistics.fmean(covariates)
    var_x = sum((x - mean_x) ** 2 for x in covariates)
    if var_x == 0:
        theta = 0.0
    else:
        theta = sum((v - mean_v) * (x - mean_x) for v, x in zip(values, covariates)) / var_x
    adjusted = [v - theta * (x - mean_x) for v, x in zip(values, covariates)]
    adjusted_mean = statistics.fmean(adjusted)
    low, high = bootstrap_ci(adjusted)
    return {
        "theta": theta,
        "covariate_mean": mean_x,
        "unadjusted_mean": mean_v,
        "adjusted_mean": adjusted_mean,
        "adjusted_ci95": [low, high],
        "variance_reduction_pct": (
            100.0 * (1.0 - statistics.pvariance(adjusted) / statistics.pvariance(values))
            if statistics.pvariance(values) > 0
            else 0.0
        ),
    }


def main() -> int:
    expected_names = {f"shard_{i}" for i in range(SHARDS)}
    actual_names = {path.name for path in SOURCE.glob("shard_*") if path.is_dir()}
    assert actual_names == expected_names, (
        f"missing={sorted(expected_names - actual_names)[:10]} "
        f"extra={sorted(actual_names - expected_names)[:10]}"
    )
    payloads = []
    shard_hashes = {}
    for i in range(SHARDS):
        path = SOURCE / f"shard_{i}" / "summary.json"
        raw = path.read_bytes()
        shard_hashes[f"shard_{i}"] = hashlib.sha256(raw).hexdigest()
        payloads.append(json.loads(raw))

    pairs = []
    for i, payload in enumerate(payloads):
        protocol = payload["protocol"]
        assert protocol["mode"] == "formal"
        assert protocol["training_seed_start"] == TRAIN0 + i * PAIRS_PER_SHARD
        assert protocol["target_seed_start"] == TARGET0 + i * PAIRS_PER_SHARD
        assert protocol["pairs"] == PAIRS_PER_SHARD
        assert protocol["horizon"] == 300
        assert protocol["checkpoint_sha256"] == EXPECTED_CHECKPOINT
        assert protocol["projector_version"] == "episodic-projector-v4"
        assert protocol["continuous_life_clock"] is True
        assert protocol["action_aware_stationary_key"] is True
        assert protocol["body_contact_distance_band"] is True
        assert protocol["geometric_hazard_veto"] is False
        assert protocol["online_learning"] is False
        assert payload["summary"]["all_episode_chains_verified"] is True
        assert payload["summary"]["all_memory_chains_verified"] is True
        assert payload["summary"]["all_replayed"] is True
        assert len(payload["pairs"]) == PAIRS_PER_SHARD
        for offset, pair in enumerate(payload["pairs"]):
            assert set(pair) == {"A0", "A1"}
            for arm in ("A0", "A1"):
                item = pair[arm]
                assert item["arm"] == arm
                assert item["training_world_seed"] == TRAIN0 + i * PAIRS_PER_SHARD + offset
                assert item["seed"] == TARGET0 + i * PAIRS_PER_SHARD + offset
                assert item["projector_version"] == "episodic-projector-v4"
                assert item["episode_chain_verified"] is True
                assert item["memory_chain_verified"] is True
                assert item["replayed"] is True
                assert item["training_replayed"] is True
                assert item["target_replayed"] is True
            assert pair["A0"]["training_action_sequence"] == pair["A1"]["training_action_sequence"]
        pairs.extend(payload["pairs"])

    train_end = TRAIN0 + SHARDS * PAIRS_PER_SHARD
    target_end = TARGET0 + SHARDS * PAIRS_PER_SHARD
    assert len(pairs) == SHARDS * PAIRS_PER_SHARD
    assert sorted(pair["A0"]["training_world_seed"] for pair in pairs) == list(range(TRAIN0, train_end))
    assert sorted(pair["A0"]["seed"] for pair in pairs) == list(range(TARGET0, target_end))
    assert len({(pair["A0"]["training_world_seed"], pair["A0"]["seed"]) for pair in pairs}) == SHARDS * PAIRS_PER_SHARD

    # ---- primary verdict (registered v4 semantics, untouched) ----
    summary = summarise(pairs, "formal", 0.05, 5.0)
    summary["training_lives_with_damage"] = sum(pair["A0"]["training_damage_events"] > 0 for pair in pairs)
    summary["A0_total_damage_events"] = sum(pair["A0"]["damage_events"] for pair in pairs)
    summary["A1_total_damage_events"] = sum(pair["A1"]["damage_events"] for pair in pairs)
    summary["A1_total_transfer_vetoes"] = sum(pair["A1"]["transfer_vetoes"] for pair in pairs)
    summary["A1_total_target_only_vetoes"] = sum(pair["A1"]["target_only_vetoes"] for pair in pairs)
    summary["engagement_passed"] = transfer_engagement_gate_v4(summary)
    summary["machine_verdict_before_engagement_gate"] = summary["verdict"]
    if not summary["engagement_passed"]:
        summary["verdict"] = "INDETERMINATE"

    # ---- pre-registered secondary analyses (descriptive only) ----
    damage_differences = [
        pair["A0"]["damage_events_per_hundred"] - pair["A1"]["damage_events_per_hundred"]
        for pair in pairs
    ]
    step_differences = [pair["A1"]["steps"] - pair["A0"]["steps"] for pair in pairs]
    training_damage_rates = []
    training_steps_list = []
    for pair in pairs:
        steps = pair["A0"]["training_steps"]
        training_steps_list.append(float(steps))
        training_damage_rates.append(
            100.0 * pair["A0"]["training_damage_events"] / steps if steps else 0.0
        )
    secondary = {
        "note": "Pre-registered descriptive analyses; never modify the primary verdict above.",
        "cuped_damage_adjusted": cuped(damage_differences, training_damage_rates),
        "cuped_steps_adjusted": cuped(step_differences, training_steps_list),
    }

    OUT.mkdir(parents=True, exist_ok=False)
    result = {
        "protocol": {
            "mode": "formal",
            "condition": "cross_world_p_hazard_without_geometric_veto_v4",
            "projector_version": "episodic-projector-v4",
            "training_seed_range": [TRAIN0, train_end - 1],
            "target_seed_range": [TARGET0, target_end - 1],
            "pairs": SHARDS * PAIRS_PER_SHARD,
            "shards": SHARDS,
            "pairs_per_shard": PAIRS_PER_SHARD,
            "horizon": 300,
            "checkpoint_sha256": EXPECTED_CHECKPOINT,
            "online_learning": False,
            "preregistration": "docs/30_跨世界v5大样本功效复制预注册.md",
        },
        "summary": summary,
        "secondary_analyses": secondary,
        "shard_summary_sha256": shard_hashes,
        "pairs": pairs,
    }
    raw = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    (OUT / "summary.json").write_bytes(raw)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("SECONDARY=" + json.dumps(secondary, ensure_ascii=False))
    print(f"MERGED_PAIRS={len(pairs)}")
    print(f"MERGED_SHARDS={len(payloads)}")
    print(f"MERGED_SUMMARY_SHA256={hashlib.sha256(raw).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
