"""Validate and merge one preregistered v4 single-component ablation experiment.

Mirror of ``scripts/episodic_v5_formal_merge.py`` (registered v4 verdict
semantics: same ``summarise``, same engagement gate, same thresholds), with the
shard layout, seed segments and protocol assertions parameterized per
ablation. The component verdict (NECESSARY / PARTIAL / DISPENSABLE /
INDETERMINATE) is a mechanical rule on the merged damage CI, registered in the
ablation preregistration; it never modifies the formal verdict fields.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.episodic_action_probe import summarise  # noqa: E402
from scripts.episodic_cross_world_v4_probe import transfer_engagement_gate_v4  # noqa: E402
from scripts.episodic_v5_formal_merge import cuped  # noqa: E402

EXPECTED_CHECKPOINT = "ccfef8030fcc4913bb3e07356d50d7618da1ece5b0817275b95074432271da0e"
PROJECTOR_VERSION = "episodic-projector-v4"
MINIMUM_EFFECT = 0.05
SURVIVAL_MARGIN = 5.0
# v5 formal damage-difference CI lower bound (docs/33 §1, merged summary
# 84380bb5…651d): the "full benefit retained" reference for PARTIAL.
V5_DAMAGE_CI_LOWER = 0.7811

ABLATION_FIELD = {
    "clock": "continuous_life_clock",
    "action_key": "action_aware_stationary_key",
    "distance_band": "body_contact_distance_band",
}


def component_verdict(damage_ci: list[float]) -> str:
    """Registered mechanical rule, evaluated in this order (mutually exclusive).

    NECESSARY    : CI upper bound < 0.05            (benefit conclusively gone)
    PARTIAL      : 0.05 <= CI upper < 0.7811        (below the v5 main-effect lower bound)
    DISPENSABLE  : CI lower bound >= 0.05           (benefit survives removal)
    INDETERMINATE: otherwise (CI spans both thresholds; unresolvable width)
    """
    low, high = damage_ci
    if high < MINIMUM_EFFECT:
        return "NECESSARY"
    if MINIMUM_EFFECT <= high < V5_DAMAGE_CI_LOWER:
        return "PARTIAL"
    if low >= MINIMUM_EFFECT:
        return "DISPENSABLE"
    return "INDETERMINATE"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ablate", choices=sorted(ABLATION_FIELD), required=True)
    parser.add_argument("--shards", type=int, required=True)
    parser.add_argument("--pairs-per-shard", type=int, required=True)
    parser.add_argument("--train0", type=int, required=True)
    parser.add_argument("--target0", type=int, required=True)
    parser.add_argument("--source", default=None,
                        help="shard root (default: results/episodic_v4_ablation_<name>_shards)")
    parser.add_argument("--out", default=None,
                        help="output directory (default: results/episodic_v4_ablation_<name>_merged)")
    parser.add_argument("--expect-mode", choices=("formal", "pilot"), default="formal",
                        help="'pilot' exists only for dev smoke of this merger; formal runs use the default")
    args = parser.parse_args()
    name = args.ablate
    source = Path(args.source) if args.source else ROOT / "results" / f"episodic_v4_ablation_{name}_shards"
    out = Path(args.out) if args.out else ROOT / "results" / f"episodic_v4_ablation_{name}_merged"
    ablated_field = ABLATION_FIELD[name]
    train_end = args.train0 + args.shards * args.pairs_per_shard
    target_end = args.target0 + args.shards * args.pairs_per_shard

    expected_names = {f"shard_{i}" for i in range(args.shards)}
    actual_names = {path.name for path in source.glob("shard_*") if path.is_dir()}
    assert actual_names == expected_names, (
        f"missing={sorted(expected_names - actual_names)[:10]} "
        f"extra={sorted(actual_names - expected_names)[:10]}"
    )
    payloads = []
    shard_hashes = {}
    for i in range(args.shards):
        path = source / f"shard_{i}" / "summary.json"
        raw = path.read_bytes()
        shard_hashes[f"shard_{i}"] = hashlib.sha256(raw).hexdigest()
        payloads.append(json.loads(raw))

    pairs = []
    for i, payload in enumerate(payloads):
        protocol = payload["protocol"]
        assert protocol["mode"] == args.expect_mode
        assert protocol["ablated_component"] == name
        assert protocol[ablated_field] is False
        for other in ABLATION_FIELD.values():
            if other != ablated_field:
                assert protocol[other] is True, f"{other} must stay enabled in the {name} ablation"
        assert protocol["training_seed_start"] == args.train0 + i * args.pairs_per_shard
        assert protocol["target_seed_start"] == args.target0 + i * args.pairs_per_shard
        assert protocol["pairs"] == args.pairs_per_shard
        assert protocol["horizon"] == 300
        assert protocol["checkpoint_sha256"] == EXPECTED_CHECKPOINT
        assert protocol["projector_version"] == PROJECTOR_VERSION
        assert protocol["geometric_hazard_veto"] is False
        assert protocol["online_learning"] is False
        assert payload["summary"]["all_episode_chains_verified"] is True
        assert payload["summary"]["all_memory_chains_verified"] is True
        assert payload["summary"]["all_replayed"] is True
        assert len(payload["pairs"]) == args.pairs_per_shard
        for offset, pair in enumerate(payload["pairs"]):
            assert set(pair) == {"A0", "A1"}
            for arm in ("A0", "A1"):
                item = pair[arm]
                assert item["arm"] == arm
                assert item["training_world_seed"] == args.train0 + i * args.pairs_per_shard + offset
                assert item["seed"] == args.target0 + i * args.pairs_per_shard + offset
                assert item["projector_version"] == PROJECTOR_VERSION
                assert item["episode_chain_verified"] is True
                assert item["memory_chain_verified"] is True
                assert item["replayed"] is True
                assert item["training_replayed"] is True
                assert item["target_replayed"] is True
            assert pair["A0"]["training_action_sequence"] == pair["A1"]["training_action_sequence"]
            # A0 = frozen memory-less control, identical to v4/v5 semantics.
            assert pair["A0"]["recall_scope"] == "none"
            assert pair["A0"]["counterevidence"] is False
            assert pair["A0"]["min_damage_support"] == 0
            assert pair["A0"]["life_step_offset"] == 0
            # A1 = full v4 memory with exactly one component disabled.
            a1 = pair["A1"]
            assert a1["recall_scope"] == "life"
            assert a1["counterevidence"] is True
            assert a1["min_damage_support"] == 2
            if name == "clock":
                assert a1["life_step_offset"] == 0, "clock ablation must run with life_step_offset=0"
            else:
                assert a1["life_step_offset"] == a1["training_steps"], (
                    f"{name} ablation must keep the continuous life clock (life_step_offset == training_steps)"
                )
        pairs.extend(payload["pairs"])

    assert len(pairs) == args.shards * args.pairs_per_shard
    assert sorted(pair["A0"]["training_world_seed"] for pair in pairs) == list(range(args.train0, train_end))
    assert sorted(pair["A0"]["seed"] for pair in pairs) == list(range(args.target0, target_end))
    assert len({(pair["A0"]["training_world_seed"], pair["A0"]["seed"]) for pair in pairs}) == args.shards * args.pairs_per_shard

    # ---- primary verdict (registered v4 semantics, untouched) ----
    summary = summarise(pairs, "formal", MINIMUM_EFFECT, SURVIVAL_MARGIN)
    summary["training_lives_with_damage"] = sum(pair["A0"]["training_damage_events"] > 0 for pair in pairs)
    summary["A0_total_damage_events"] = sum(pair["A0"]["damage_events"] for pair in pairs)
    summary["A1_total_damage_events"] = sum(pair["A1"]["damage_events"] for pair in pairs)
    summary["A1_total_transfer_vetoes"] = sum(pair["A1"]["transfer_vetoes"] for pair in pairs)
    summary["A1_total_target_only_vetoes"] = sum(pair["A1"]["target_only_vetoes"] for pair in pairs)
    summary["engagement_passed"] = transfer_engagement_gate_v4(summary)
    summary["machine_verdict_before_engagement_gate"] = summary["verdict"]
    if not summary["engagement_passed"]:
        summary["verdict"] = "INDETERMINATE"
    # ---- registered component verdict: mechanical rule on the damage CI ----
    summary["component_verdict"] = component_verdict(summary["damage_difference_ci95"])
    summary["component_verdict_reference_bounds"] = {
        "minimum_effect": MINIMUM_EFFECT,
        "v5_damage_ci_lower_bound": V5_DAMAGE_CI_LOWER,
    }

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
        "note": "Pre-registered descriptive analyses; never modify the primary verdict or component verdict above.",
        "cuped_damage_adjusted": cuped(damage_differences, training_damage_rates),
        "cuped_steps_adjusted": cuped(step_differences, training_steps_list),
    }

    out.mkdir(parents=True, exist_ok=False)
    result = {
        "protocol": {
            "mode": args.expect_mode,
            "condition": "cross_world_p_hazard_without_geometric_veto_v4",
            "projector_version": PROJECTOR_VERSION,
            "ablated_component": name,
            "continuous_life_clock": name != "clock",
            "action_aware_stationary_key": name != "action_key",
            "body_contact_distance_band": name != "distance_band",
            "geometric_hazard_veto": False,
            "training_seed_range": [args.train0, train_end - 1],
            "target_seed_range": [args.target0, target_end - 1],
            "pairs": args.shards * args.pairs_per_shard,
            "shards": args.shards,
            "pairs_per_shard": args.pairs_per_shard,
            "horizon": 300,
            "checkpoint_sha256": EXPECTED_CHECKPOINT,
            "online_learning": False,
            "preregistration": "docs/superpowers/specs/2026-10-31-episodic-v4-ablation-preregistration.md",
        },
        "summary": summary,
        "secondary_analyses": secondary,
        "shard_summary_sha256": shard_hashes,
        "pairs": pairs,
    }
    raw = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    (out / "summary.json").write_bytes(raw)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("SECONDARY=" + json.dumps(secondary, ensure_ascii=False))
    print(f"MERGED_PAIRS={len(pairs)}")
    print(f"MERGED_SHARDS={len(payloads)}")
    print(f"COMPONENT_VERDICT={summary['component_verdict']}")
    print(f"MERGED_SUMMARY_SHA256={hashlib.sha256(raw).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
