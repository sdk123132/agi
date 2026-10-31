"""Validate and merge the preregistered FEMA five-factor decomposition.

Mirror of ``scripts/episodic_v4_fema_merge.py`` (registered CI/verdict
machinery: same ``summarise``, same ``paired_bootstrap_ci``, same engagement
gate, same thresholds), with the factor-add-back assertions replacing the
variant assertions
(docs/superpowers/specs/2026-11-01-episodic-fema-factor-decomposition-preregistration.md
§2/§4/§5).

One invocation per arm via ``--arm <name>`` validates that arm's shard root
(``results/factor_decomp/<arm>_shards``: protocol factor fields exactly the
registered arm state) plus the BASE root, cross-checks the two runs' A0
records bit-for-bit (§2: same seeds, bit-identical memory-less control), and
writes a merged artifact ``results/factor_decomp_merged/<arm>/summary.json``
holding the arm's comparisons and both arms' pairs. ``--arm all`` does this
for every arm in one deterministic block and additionally writes the
deliverable ``results/fema_factor_decomp_comparisons.json`` with every
registered comparison computed once:

- ``<arm>_vs_base`` (the factor attribution, §4): paired damage-rate
  difference ``benefit_difference = A1_base - A1_<arm>`` per pair (positive =
  adding the factor raises the benefit over the FEMA-akoff base), 95% CI via
  the imported ``paired_bootstrap_ci``. Attribution: ``harmful`` when the
  benefit drops and the CI excludes 0 (upper bound < 0), ``beneficial`` when
  it rises and the CI lower bound > 0, otherwise ``indeterminate`` (not
  evidence of no difference). The paired survival difference
  ``steps_difference_arm_minus_base`` is reported alongside with its CI and
  the registered -5 protection line.
- ``<arm>_vs_a0`` / ``base_vs_a0``: the registered three-state comparison of
  each memory arm against its own A0 (same ``summarise`` semantics as every
  registered cross-world artifact).

The merged artifacts assert ``all_episode_chains_verified`` /
``all_memory_chains_verified`` / ``all_replayed`` per shard (§5: chain +
replay pass) before any comparison is computed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.episodic_action_probe import paired_bootstrap_ci, summarise  # noqa: E402
from scripts.episodic_cross_world_v4_probe import transfer_engagement_gate_v4  # noqa: E402

EXPECTED_CHECKPOINT = "ccfef8030fcc4913bb3e07356d50d7618da1ece5b0817275b95074432271da0e"
PROJECTOR_VERSION = "episodic-projector-v4"
CONDITION = "cross_world_p_hazard_without_geometric_veto_v4"
MINIMUM_EFFECT = 0.05
SURVIVAL_MARGIN = 5.0
FEMA_K = 3
PREREGISTRATION = "docs/superpowers/specs/2026-11-01-episodic-fema-factor-decomposition-preregistration.md"

ARMS = ("base", "ce", "mds", "clock", "recall", "decision")
FACTOR_FIELDS = (
    "fema_veto_rule",
    "fema_counterevidence",
    "fema_min_damage_support",
    "fema_life_clock",
    "fema_recall_mode",
    "fema_decision_mode",
)
# Preregistration §2: the exact factor state of every arm (all six share
# fema_baseline=True, fema_k=3, fema_ablate_action_key=True; the switches not
# named here are at their base values). For the F_DECISION arm the v4.1
# decision carries counterevidence=True / min_damage_support=2 in the
# adapter-record fields while the ``fema_counterevidence`` switch itself
# stays off -- both facts are asserted.
ARM_FACTOR_STATE = {
    "base": {
        "fema_veto_rule": "damage_ge_safe",
        "fema_counterevidence": False,
        "fema_min_damage_support": 0,
        "fema_life_clock": False,
        "fema_recall_mode": "fema_knn",
        "fema_decision_mode": "fema_vote",
        "counterevidence": False,
        "min_damage_support": 0,
    },
    "ce": {
        "fema_veto_rule": "damage_gt_safe",
        "fema_counterevidence": True,
        "fema_min_damage_support": 0,
        "fema_life_clock": False,
        "fema_recall_mode": "fema_knn",
        "fema_decision_mode": "fema_vote",
        "counterevidence": True,
        "min_damage_support": 0,
    },
    "mds": {
        "fema_veto_rule": "damage_ge_safe",
        "fema_counterevidence": False,
        "fema_min_damage_support": 2,
        "fema_life_clock": False,
        "fema_recall_mode": "fema_knn",
        "fema_decision_mode": "fema_vote",
        "counterevidence": False,
        "min_damage_support": 2,
    },
    "clock": {
        "fema_veto_rule": "damage_ge_safe",
        "fema_counterevidence": False,
        "fema_min_damage_support": 0,
        "fema_life_clock": True,
        "fema_recall_mode": "fema_knn",
        "fema_decision_mode": "fema_vote",
        "counterevidence": False,
        "min_damage_support": 0,
    },
    "recall": {
        "fema_veto_rule": "damage_ge_safe",
        "fema_counterevidence": False,
        "fema_min_damage_support": 0,
        "fema_life_clock": False,
        "fema_recall_mode": "v41_key",
        "fema_decision_mode": "fema_vote",
        "counterevidence": False,
        "min_damage_support": 0,
    },
    "decision": {
        "fema_veto_rule": "damage_ge_safe",
        "fema_counterevidence": False,
        "fema_min_damage_support": 0,
        "fema_life_clock": False,
        "fema_recall_mode": "fema_knn",
        "fema_decision_mode": "v41_allowed_set",
        "counterevidence": True,
        "min_damage_support": 2,
    },
}

THREE_STATE = {
    "BENEFIT": "pass",
    "BELOW_REGISTERED_BENEFIT": "confirmed_failure",
    "INDETERMINATE": "indeterminate",
}


def check_shard_protocol(protocol: dict, *, arm: str, mode: str, pairs_per_shard: int, where: str) -> None:
    """Arm identity + registered configuration, applied to every shard root."""
    state = ARM_FACTOR_STATE[arm]
    assert protocol["mode"] == mode, f"{where}: mode"
    assert protocol["condition"] == CONDITION, f"{where}: condition"
    assert protocol["projector_version"] == PROJECTOR_VERSION, f"{where}: projector_version"
    assert protocol["horizon"] == 300, f"{where}: horizon"
    assert protocol["checkpoint_sha256"] == EXPECTED_CHECKPOINT, f"{where}: checkpoint_sha256"
    assert protocol["geometric_hazard_veto"] is False, f"{where}: geometric_hazard_veto"
    assert protocol["online_learning"] is False, f"{where}: online_learning"
    assert protocol["pairs"] == pairs_per_shard, f"{where}: pairs"
    assert protocol.get("ablated_component") is None, f"{where}: no component may be ablated"
    assert protocol["fema_baseline"] is True, f"{where}: fema_baseline"
    assert protocol["fema_k"] == FEMA_K, f"{where}: fema_k"
    assert protocol["fema_ablate_action_key"] is True, f"{where}: fema_ablate_action_key"
    assert protocol["continuous_life_clock"] is True, f"{where}: continuous_life_clock"
    assert protocol["action_aware_stationary_key"] is False, f"{where}: action_aware_stationary_key"
    assert protocol["body_contact_distance_band"] is True, f"{where}: body_contact_distance_band"
    for field in FACTOR_FIELDS:
        assert protocol[field] == state[field], f"{where}: {field}={protocol[field]!r} != {state[field]!r}"


def check_pair(pair: dict, *, arm: str, where: str) -> None:
    assert set(pair) == {"A0", "A1"}, f"{where}: pair keys"
    state = ARM_FACTOR_STATE[arm]
    for arm_id in ("A0", "A1"):
        item = pair[arm_id]
        assert item["arm"] == arm_id, f"{where}: {arm_id} arm id"
        assert item["projector_version"] == PROJECTOR_VERSION, f"{where}: {arm_id} projector_version"
        assert item["episode_chain_verified"] is True, f"{where}: {arm_id} episode chain"
        assert item["memory_chain_verified"] is True, f"{where}: {arm_id} memory chain"
        assert item["replayed"] is True, f"{where}: {arm_id} replay"
        assert item["training_replayed"] is True, f"{where}: {arm_id} training replay"
        assert item["target_replayed"] is True, f"{where}: {arm_id} target replay"
    assert pair["A0"]["training_action_sequence"] == pair["A1"]["training_action_sequence"], (
        f"{where}: training action sequences differ"
    )
    a0 = pair["A0"]
    assert a0["recall_scope"] == "none", f"{where}: A0 recall_scope"
    assert a0["counterevidence"] is False, f"{where}: A0 counterevidence"
    assert a0["min_damage_support"] == 0, f"{where}: A0 min_damage_support"
    assert a0["life_step_offset"] == 0, f"{where}: A0 life_step_offset"
    assert "fema_baseline" not in a0, f"{where}: A0 must not carry fema fields"
    a1 = pair["A1"]
    assert a1["recall_scope"] == "life", f"{where}: A1 recall_scope"
    assert a1["fema_baseline"] is True, f"{where}: A1 fema_baseline"
    assert a1["fema_k"] == FEMA_K, f"{where}: A1 fema_k"
    assert a1["fema_ablate_action_key"] is True, f"{where}: A1 fema_ablate_action_key"
    for field in FACTOR_FIELDS:
        assert a1[field] == state[field], f"{where}: A1 {field}={a1[field]!r} != {state[field]!r}"
    assert a1["counterevidence"] is state["counterevidence"], f"{where}: A1 counterevidence"
    assert a1["min_damage_support"] == state["min_damage_support"], f"{where}: A1 min_damage_support"
    if arm == "clock":
        assert a1["life_step_offset"] == a1["training_steps"], (
            f"{where}: clock arm must run the continuous clock (life_step_offset == training_steps)"
        )
    else:
        assert a1["life_step_offset"] == 0, f"{where}: A1 life_step_offset must be 0"


def load_shards(source: Path, *, arm: str, mode: str, shards: int, pairs_per_shard: int,
                train0: int, target0: int) -> tuple[list[dict], dict[str, str], list[dict]]:
    expected_names = {f"shard_{i}" for i in range(shards)}
    actual_names = {path.name for path in source.glob("shard_*") if path.is_dir()}
    assert actual_names == expected_names, (
        f"{source}: missing={sorted(expected_names - actual_names)[:10]} "
        f"extra={sorted(actual_names - expected_names)[:10]}"
    )
    payloads = []
    shard_hashes = {}
    for i in range(shards):
        path = source / f"shard_{i}" / "summary.json"
        raw = path.read_bytes()
        shard_hashes[f"shard_{i}"] = hashlib.sha256(raw).hexdigest()
        payload = json.loads(raw)
        protocol = payload["protocol"]
        check_shard_protocol(
            protocol, arm=arm, mode=mode, pairs_per_shard=pairs_per_shard,
            where=f"{source.name}/shard_{i} protocol",
        )
        assert protocol["training_seed_start"] == train0 + i * pairs_per_shard, f"shard_{i}: training seeds"
        assert protocol["target_seed_start"] == target0 + i * pairs_per_shard, f"shard_{i}: target seeds"
        summary = payload["summary"]
        assert summary["all_episode_chains_verified"] is True, f"shard_{i}: episode chains"
        assert summary["all_memory_chains_verified"] is True, f"shard_{i}: memory chains"
        assert summary["all_replayed"] is True, f"shard_{i}: replay"
        assert len(payload["pairs"]) == pairs_per_shard, f"shard_{i}: pairs length"
        for offset, pair in enumerate(payload["pairs"]):
            check_pair(pair, arm=arm, where=f"shard_{i} offset {offset}")
            for arm_id in ("A0", "A1"):
                item = pair[arm_id]
                assert item["training_world_seed"] == train0 + i * pairs_per_shard + offset, (
                    f"shard_{i} offset {offset}: training seed"
                )
                assert item["seed"] == target0 + i * pairs_per_shard + offset, (
                    f"shard_{i} offset {offset}: target seed"
                )
        payloads.append(payload)
    pairs = [pair for payload in payloads for pair in payload["pairs"]]
    train_end = train0 + shards * pairs_per_shard
    target_end = target0 + shards * pairs_per_shard
    assert sorted(pair["A0"]["training_world_seed"] for pair in pairs) == list(range(train0, train_end))
    assert sorted(pair["A0"]["seed"] for pair in pairs) == list(range(target0, target_end))
    assert len({(pair["A0"]["training_world_seed"], pair["A0"]["seed"]) for pair in pairs}) == shards * pairs_per_shard
    return payloads, shard_hashes, pairs


def cross_check_a0(pairs_by_arm: dict[str, list[dict]]) -> None:
    """Preregistration §2: every run carries its own A0, bit-identical everywhere."""
    reference_arm, reference = next(iter(pairs_by_arm.items()))
    reference_by_key = {
        (pair["A0"]["training_world_seed"], pair["A0"]["seed"]): pair["A0"] for pair in reference
    }
    for arm, pairs in pairs_by_arm.items():
        by_key = {(pair["A0"]["training_world_seed"], pair["A0"]["seed"]): pair["A0"] for pair in pairs}
        assert set(by_key) == set(reference_by_key), f"{arm}: seed coverage differs (A0 cross-check)"
        for key in sorted(by_key):
            assert by_key[key] == reference_by_key[key], f"A0 records differ between {reference_arm} and {arm} at {key}"


def engagement_block(pairs: list[dict]) -> dict:
    block = {
        "training_lives_with_damage": sum(pair["A0"]["training_damage_events"] > 0 for pair in pairs),
        "A0_total_damage_events": sum(pair["A0"]["damage_events"] for pair in pairs),
        "A1_total_damage_events": sum(pair["A1"]["damage_events"] for pair in pairs),
        "A1_total_transfer_vetoes": sum(pair["A1"]["transfer_vetoes"] for pair in pairs),
        "A1_total_target_only_vetoes": sum(pair["A1"]["target_only_vetoes"] for pair in pairs),
    }
    block["engagement_passed"] = transfer_engagement_gate_v4(block)
    return block


def vs_a0_comparison(pairs: list[dict], mode: str, label: str) -> dict:
    """Registered three-state comparison of one memory arm against its own A0."""
    comp = summarise(pairs, mode, MINIMUM_EFFECT, SURVIVAL_MARGIN)
    gate = engagement_block(pairs)
    comp.update(gate)
    protection = comp["steps_difference_ci95"][0] >= -SURVIVAL_MARGIN
    if mode == "formal":
        assert comp["survival_protection_passed"] == protection, f"{label}: protection"
    comp["protection_passed"] = protection
    damage_ci = comp["damage_difference_ci95"]
    steps_ci = comp["steps_difference_ci95"]
    machine = (
        "BENEFIT"
        if damage_ci[0] >= MINIMUM_EFFECT and protection
        else ("BELOW_REGISTERED_BENEFIT" if damage_ci[1] < MINIMUM_EFFECT else "INDETERMINATE")
    )
    state = THREE_STATE[machine]
    comp["three_state"] = state
    if mode == "formal":
        comp["machine_verdict"] = machine
    return comp


def vs_base_comparison(base_pairs: list[dict], arm_pairs: list[dict], mode: str, arm: str) -> dict:
    """The factor attribution comparison (preregistration §4).

    Pairs are matched by (training_world_seed, seed) -- all arms share the seed
    block. ``benefit_difference = A1_base - A1_arm`` per 100 steps: positive =
    adding the factor raises the damage benefit over the FEMA-akoff base.
    Attribution (§4): ``harmful`` when the benefit falls and the CI excludes 0
    (upper bound < 0); ``beneficial`` when it rises and the CI lower bound > 0;
    otherwise ``indeterminate`` -- which is not evidence of no difference.
    The paired survival difference is reported alongside with its CI and the
    registered -5 line.
    """
    base_by_key = {(pair["A0"]["training_world_seed"], pair["A0"]["seed"]): pair for pair in base_pairs}
    arm_by_key = {(pair["A0"]["training_world_seed"], pair["A0"]["seed"]): pair for pair in arm_pairs}
    assert set(base_by_key) == set(arm_by_key), f"{arm}: seed coverage differs (vs base)"
    keys = sorted(base_by_key)
    benefit_diffs = [
        base_by_key[key]["A1"]["damage_events_per_hundred"] - arm_by_key[key]["A1"]["damage_events_per_hundred"]
        for key in keys
    ]
    steps_diffs = [
        arm_by_key[key]["A1"]["steps"] - base_by_key[key]["A1"]["steps"]
        for key in keys
    ]
    benefit_ci = paired_bootstrap_ci(benefit_diffs)
    steps_ci = paired_bootstrap_ci(steps_diffs)
    mean = statistics.fmean(benefit_diffs)
    if mean < 0.0 and benefit_ci[1] < 0.0:
        attribution = "harmful"
    elif mean > 0.0 and benefit_ci[0] > 0.0:
        attribution = "beneficial"
    else:
        attribution = "indeterminate"
    return {
        "pairs": len(keys),
        "benefit_difference_base_minus_arm": mean,
        "benefit_difference_ci95": list(benefit_ci),
        "benefit_paired_sd": statistics.stdev(benefit_diffs) if len(benefit_diffs) > 1 else 0.0,
        "base_mean_damage_rate": statistics.fmean(base_by_key[key]["A1"]["damage_events_per_hundred"] for key in keys),
        "arm_mean_damage_rate": statistics.fmean(arm_by_key[key]["A1"]["damage_events_per_hundred"] for key in keys),
        "steps_difference_arm_minus_base": statistics.fmean(steps_diffs),
        "steps_difference_ci95": list(steps_ci),
        "protection_passed": steps_ci[0] >= -SURVIVAL_MARGIN,
        "factor_attribution": attribution,
        "direction": (
            "benefit_difference = A1_base - A1_arm per 100 steps (positive: adding the factor raises the "
            "damage benefit over the FEMA-akoff base); steps_difference = A1_arm - A1_base"
        ),
        "attribution_rule": (
            "harmful: benefit_difference < 0 and CI95 upper < 0; beneficial: benefit_difference > 0 and "
            "CI95 lower > 0; indeterminate otherwise (not evidence of no difference)"
        ),
    }


def merged_protocol(arm: str, mode: str, train0: int, target0: int, shards: int, pairs_per_shard: int,
                    shard_hashes: dict[str, dict[str, str]]) -> dict:
    train_end = train0 + shards * pairs_per_shard
    target_end = target0 + shards * pairs_per_shard
    return {
        "mode": mode,
        "condition": CONDITION,
        "projector_version": PROJECTOR_VERSION,
        "preregistration": PREREGISTRATION,
        "arm": arm,
        **({} if arm == "all" else {"arm_factor_state": dict(ARM_FACTOR_STATE[arm])}),
        "all_arms_factor_state": {name: dict(state) for name, state in ARM_FACTOR_STATE.items()},
        "fema_baseline": True,
        "fema_k": FEMA_K,
        "fema_ablate_action_key": True,
        "geometric_hazard_veto": False,
        "training_seed_range": [train0, train_end - 1],
        "target_seed_range": [target0, target_end - 1],
        "pairs": shards * pairs_per_shard,
        "shards": shards,
        "pairs_per_shard": pairs_per_shard,
        "horizon": 300,
        "checkpoint_sha256": EXPECTED_CHECKPOINT,
        "online_learning": False,
        "A0_records_identical_across_arms": True,
        "shard_summary_sha256": shard_hashes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", choices=ARMS + ("all",), required=True)
    parser.add_argument("--shards", type=int, default=10)
    parser.add_argument("--pairs-per-shard", type=int, default=100)
    parser.add_argument("--train0", type=int, default=998000)
    parser.add_argument("--target0", type=int, default=999000)
    parser.add_argument("--source-root", default=None,
                        help="shard root (default: results/factor_decomp; shards at <root>/<arm>_shards)")
    parser.add_argument("--merged-root", default=None,
                        help="per-arm merged artifact root (default: results/factor_decomp_merged)")
    parser.add_argument("--out", default=None,
                        help="deliverable path for --arm all (default: results/fema_factor_decomp_comparisons.json)")
    parser.add_argument("--expect-mode", choices=("formal", "pilot"), default="formal",
                        help="'pilot' exists only for dev smoke of this merger; formal runs use the default")
    args = parser.parse_args()
    mode = args.expect_mode
    source_root = Path(args.source_root) if args.source_root else ROOT / "results" / "factor_decomp"
    merged_root = Path(args.merged_root) if args.merged_root else ROOT / "results" / "factor_decomp_merged"
    arms = list(ARMS) if args.arm == "all" else [args.arm]
    if "base" not in arms:
        arms = ["base"] + arms

    loaded = {}
    for arm in arms:
        payloads, hashes, pairs = load_shards(
            source_root / f"{arm}_shards", arm=arm, mode=mode, shards=args.shards,
            pairs_per_shard=args.pairs_per_shard, train0=args.train0, target0=args.target0,
        )
        loaded[arm] = {"payloads": payloads, "hashes": hashes, "pairs": pairs}
    cross_check_a0({arm: data["pairs"] for arm, data in loaded.items()})

    base_pairs = loaded["base"]["pairs"]
    comparisons: dict[str, dict] = {
        "base_vs_a0": vs_a0_comparison(base_pairs, mode, "base_vs_a0"),
    }
    for arm in arms:
        if arm == "base":
            continue
        arm_pairs = loaded[arm]["pairs"]
        comparisons[f"{arm}_vs_base"] = vs_base_comparison(base_pairs, arm_pairs, mode, arm)
        comparisons[f"{arm}_vs_a0"] = vs_a0_comparison(arm_pairs, mode, f"{arm}_vs_a0")

    shard_hashes = {arm: loaded[arm]["hashes"] for arm in arms}

    def write_arm_artifact(arm: str) -> Path:
        """Per-arm merged artifact: the arm's comparisons plus both arms' pairs."""
        include = [arm] + (["base"] if arm != "base" else [])
        arm_comparisons = {"base_vs_a0": comparisons["base_vs_a0"]}
        if arm != "base":
            arm_comparisons[f"{arm}_vs_base"] = comparisons[f"{arm}_vs_base"]
            arm_comparisons[f"{arm}_vs_a0"] = comparisons[f"{arm}_vs_a0"]
        out_dir = merged_root / arm
        out_dir.mkdir(parents=True, exist_ok=True)
        result = {
            "protocol": merged_protocol(arm, mode, args.train0, args.target0, args.shards,
                                        args.pairs_per_shard, {name: shard_hashes[name] for name in include}),
            "comparisons": arm_comparisons,
            "pairs": {name: loaded[name]["pairs"] for name in include},
        }
        raw = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        (out_dir / "summary.json").write_bytes(raw)
        return out_dir / "summary.json"

    if args.arm != "all":
        out_path = write_arm_artifact(args.arm)
        print(json.dumps(comparisons, ensure_ascii=False, indent=2))
        print(f"MERGED_PATH={out_path}")
        return 0

    # --arm all: per-arm merged artifacts (each arm's comparisons + both arms'
    # pairs) plus the deliverable comparisons JSON, everything computed once.
    for arm in ARMS:
        write_arm_artifact(arm)
    out = Path(args.out) if args.out else ROOT / "results" / "fema_factor_decomp_comparisons.json"
    protocol = merged_protocol("all", mode, args.train0, args.target0, args.shards, args.pairs_per_shard, shard_hashes)
    protocol["arms"] = list(ARMS)
    protocol["engagement_passed_by_arm"] = {
        arm: engagement_block(loaded[arm]["pairs"])["engagement_passed"] for arm in ARMS
    }
    result = {
        "protocol": protocol,
        "comparisons": comparisons,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for label, comp in comparisons.items():
        if "factor_attribution" in comp:
            print(f"ATTRIBUTION_{label}={comp['factor_attribution']}")
        elif "three_state" in comp:
            print(f"THREE_STATE_{label}={comp['three_state']}")
    print(f"COMPARISONS_JSON={out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
