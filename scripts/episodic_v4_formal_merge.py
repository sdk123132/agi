"""Validate and merge the preregistered 48-shard v4 formal experiment."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.episodic_action_probe import summarise  # noqa: E402
from scripts.episodic_cross_world_v4_probe import transfer_engagement_gate_v4  # noqa: E402

SOURCE = ROOT / "results" / "episodic_v4_formal_shards"
OUT = ROOT / "results" / "episodic_v4_formal_merged"
EXPECTED_CHECKPOINT = "ccfef8030fcc4913bb3e07356d50d7618da1ece5b0817275b95074432271da0e"


def main() -> int:
    expected_names = {f"shard_{i}" for i in range(48)}
    actual_names = {path.name for path in SOURCE.glob("shard_*") if path.is_dir()}
    assert actual_names == expected_names, (actual_names, expected_names)
    payloads = []
    shard_hashes = {}
    for i in range(48):
        path = SOURCE / f"shard_{i}" / "summary.json"
        raw = path.read_bytes()
        shard_hashes[f"shard_{i}"] = hashlib.sha256(raw).hexdigest()
        payloads.append(json.loads(raw))

    pairs = []
    for i, payload in enumerate(payloads):
        protocol = payload["protocol"]
        assert protocol["mode"] == "formal"
        assert protocol["training_seed_start"] == 670000 + i * 5
        assert protocol["target_seed_start"] == 671000 + i * 5
        assert protocol["pairs"] == 5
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
        assert len(payload["pairs"]) == 5
        for offset, pair in enumerate(payload["pairs"]):
            assert set(pair) == {"A0", "A1"}
            for arm in ("A0", "A1"):
                item = pair[arm]
                assert item["arm"] == arm
                assert item["training_world_seed"] == 670000 + i * 5 + offset
                assert item["seed"] == 671000 + i * 5 + offset
                assert item["projector_version"] == "episodic-projector-v4"
                assert item["episode_chain_verified"] is True
                assert item["memory_chain_verified"] is True
                assert item["replayed"] is True
                assert item["training_replayed"] is True
                assert item["target_replayed"] is True
            assert pair["A0"]["training_action_sequence"] == pair["A1"]["training_action_sequence"]
        pairs.extend(payload["pairs"])

    assert len(pairs) == 240
    assert sorted(pair["A0"]["training_world_seed"] for pair in pairs) == list(range(670000, 670240))
    assert sorted(pair["A0"]["seed"] for pair in pairs) == list(range(671000, 671240))
    assert len({(pair["A0"]["training_world_seed"], pair["A0"]["seed"]) for pair in pairs}) == 240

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

    OUT.mkdir(parents=True, exist_ok=False)
    result = {
        "protocol": {
            "mode": "formal",
            "condition": "cross_world_p_hazard_without_geometric_veto_v4",
            "projector_version": "episodic-projector-v4",
            "training_seed_range": [670000, 670239],
            "target_seed_range": [671000, 671239],
            "pairs": 240,
            "shards": 48,
            "pairs_per_shard": 5,
            "horizon": 300,
            "checkpoint_sha256": EXPECTED_CHECKPOINT,
            "online_learning": False,
        },
        "summary": summary,
        "shard_summary_sha256": shard_hashes,
        "pairs": pairs,
    }
    raw = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    (OUT / "summary.json").write_bytes(raw)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"MERGED_PAIRS={len(pairs)}")
    print(f"MERGED_SHARDS={len(payloads)}")
    print(f"MERGED_SUMMARY_SHA256={hashlib.sha256(raw).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
