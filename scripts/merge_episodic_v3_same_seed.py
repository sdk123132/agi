"""Merge the same-seed v3 control and contrast it with the completed v4 pilot."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import statistics
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.episodic_action_probe import paired_bootstrap_ci, summarise  # noqa: E402


def main() -> int:
    paths = sorted((PROJECT_ROOT / "results" / "episodic_v3_same_seed_shards").glob("shard_*/summary.json"))
    if len(paths) != 4:
        raise SystemExit(f"expected four v3 control shards, found {len(paths)}")
    payloads = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    pairs = [pair for payload in payloads for pair in payload["pairs"]]
    assert len(pairs) == 20
    pairs = sorted(pairs, key=lambda pair: pair["A0"]["seed"])
    v4_payload = json.loads((PROJECT_ROOT / "results" / "episodic_v4_pilot_merged" / "summary.json").read_text(encoding="utf-8"))
    v4_pairs = sorted(v4_payload["pairs"], key=lambda pair: pair["A0"]["seed"])
    assert [pair["A0"]["seed"] for pair in pairs] == [pair["A0"]["seed"] for pair in v4_pairs]
    for v3_pair, v4_pair in zip(pairs, v4_pairs, strict=True):
        assert v3_pair["A0"]["damage_events_per_hundred"] == v4_pair["A0"]["damage_events_per_hundred"]
        assert v3_pair["A0"]["steps"] == v4_pair["A0"]["steps"]
        assert v3_pair["A0"]["training_action_sequence"] == v3_pair["A1"]["training_action_sequence"]
        assert all(v3_pair[arm]["replayed"] and v3_pair[arm]["memory_chain_verified"] for arm in ("A0", "A1"))
    v3_summary = summarise(pairs, "pilot", 0.05, 5.0)
    v3_summary.update({
        "training_lives_with_damage": sum(pair["A0"]["training_damage_events"] > 0 for pair in pairs),
        "A0_total_damage_events": sum(pair["A0"]["damage_events"] for pair in pairs),
        "A1_total_damage_events": sum(pair["A1"]["damage_events"] for pair in pairs),
        "pilot_not_formal_verdict": True,
    })
    damage_differences = [
        v3_pair["A1"]["damage_events_per_hundred"] - v4_pair["A1"]["damage_events_per_hundred"]
        for v3_pair, v4_pair in zip(pairs, v4_pairs, strict=True)
    ]
    step_differences = [
        v4_pair["A1"]["steps"] - v3_pair["A1"]["steps"]
        for v3_pair, v4_pair in zip(pairs, v4_pairs, strict=True)
    ]
    contrast = {
        "damage_effect_v4_minus_v3": statistics.fmean(damage_differences),
        "damage_effect_v4_minus_v3_ci95": list(paired_bootstrap_ci(damage_differences)),
        "steps_v4_minus_v3": statistics.fmean(step_differences),
        "steps_v4_minus_v3_ci95": list(paired_bootstrap_ci(step_differences)),
        "interpretation": "same-seed post-hoc pilot contrast, not a preregistered formal ablation",
    }
    out = PROJECT_ROOT / "results" / "episodic_same_seed_control_merged"
    if out.exists():
        raise SystemExit("refusing to overwrite control output")
    out.mkdir(parents=True)
    result = {
        "protocol": {
            "mode": "same_seed_post_hoc_pilot_control",
            "pairs": 20,
            "source_summary_sha256": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths},
            "v4_summary_sha256": hashlib.sha256((PROJECT_ROOT / "results" / "episodic_v4_pilot_merged" / "summary.json").read_bytes()).hexdigest(),
        },
        "v3_summary": v3_summary,
        "v4_summary": v4_payload["summary"],
        "v4_minus_v3": contrast,
        "v3_pairs": pairs,
    }
    (out / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("V3 SAME-SEED CONTROL")
    print(json.dumps(v3_summary, ensure_ascii=False, indent=2))
    print("V4 MINUS V3")
    print(json.dumps(contrast, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
