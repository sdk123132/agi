"""Merge complete, disjoint v4 pilot shards without changing their pilot status."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.episodic_action_probe import summarise  # noqa: E402
from scripts.episodic_cross_world_v4_probe import transfer_engagement_gate_v4  # noqa: E402


def main() -> int:
    shards = PROJECT_ROOT / "results" / "episodic_v4_pilot_shards"
    paths = sorted(shards.glob("shard_*/summary.json"))
    if len(paths) != 4:
        raise SystemExit(f"expected four complete shards, found {len(paths)}")
    payloads = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    pairs = [pair for payload in payloads for pair in payload["pairs"]]
    assert len(pairs) == 20
    assert sorted(pair["A0"]["training_world_seed"] for pair in pairs) == list(range(660000, 660020))
    assert sorted(pair["A0"]["seed"] for pair in pairs) == list(range(661000, 661020))
    assert all(pair["A0"]["training_action_sequence"] == pair["A1"]["training_action_sequence"] for pair in pairs)
    assert all(pair[arm]["replayed"] and pair[arm]["memory_chain_verified"] for pair in pairs for arm in ("A0", "A1"))
    summary = summarise(pairs, "pilot", 0.05, 5.0)
    summary.update({
        "training_lives_with_damage": sum(pair["A0"]["training_damage_events"] > 0 for pair in pairs),
        "A0_total_damage_events": sum(pair["A0"]["damage_events"] for pair in pairs),
        "A1_total_damage_events": sum(pair["A1"]["damage_events"] for pair in pairs),
        "A1_total_transfer_vetoes": sum(pair["A1"]["transfer_vetoes"] for pair in pairs),
        "A1_total_target_only_vetoes": sum(pair["A1"]["target_only_vetoes"] for pair in pairs),
        "pilot_not_formal_verdict": True,
    })
    summary["engagement_passed"] = transfer_engagement_gate_v4(summary)
    out = PROJECT_ROOT / "results" / "episodic_v4_pilot_merged"
    if out.exists():
        raise SystemExit("refusing to overwrite merged output")
    out.mkdir(parents=True)
    result = {
        "protocol": {
            "mode": "pilot",
            "projector_version": "episodic-projector-v4",
            "pairs": 20,
            "shards": 4,
            "training_seeds": [660000, 660019],
            "target_seeds": [661000, 661019],
            "source_summary_sha256": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths},
        },
        "summary": summary,
        "pairs": pairs,
    }
    (out / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
