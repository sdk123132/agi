"""Validate and merge the preregistered FEMA nearest-neighbour baseline comparison.

Mirror of ``scripts/episodic_v4_ablation_merge.py`` (registered v4 verdict
semantics: same ``summarise``, same engagement gate, same thresholds), with the
fema baseline assertions replacing the ablation assertions
(docs/superpowers/specs/2026-11-01-episodic-fema-preregistration.md §5).

One invocation per variant. ``--variant v41`` validates
``results/episodic_v41_femacomp_v41_shards`` (protocol ``ablated_component=
"action_key"``, ``action_aware_stationary_key=False``); ``--variant fema``
validates ``results/episodic_v41_femacomp_fema_shards`` (protocol
``fema_baseline=true``, ``fema_k=3``, no ablated component — the runner records
that key with JSON null, which is what "no ablated_component" means here);
``--variant fema_akoff`` (docs/50 §A) validates
``results/episodic_v41_femacomp_fema_akoff_shards`` (protocol
``fema_baseline=true`` **and** ``action_aware_stationary_key=False`` — the
alignment configuration under test) and reuses the registered V41 arm from
``results/episodic_femacomp_v41_merged/summary.json`` instead of re-reading the
v41 shards (the V41 lives are never re-run for this comparison).
Both shard roots are always read so the three registered comparisons (V41 vs
A0 / FEMA vs A0 / V41 vs FEMA — the third pairs the two variants' A1 lives by
``(training_world_seed, seed)``) plus the participation gates and the
three-state outputs (pass / confirmed_failure / indeterminate) are computed in
one block (preregistration §4). The two runs' A0 records must be identical
pair-by-pair (preregistration §2: same seeds, bit-identical memory-less
control), and the fema protocol fields both variants must agree on
(checkpoint_sha256, projector_version, horizon 300, online_learning False) are
asserted against the same constants for both roots.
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
FEMA_VETO_RULE = "damage_ge_safe"
PREREGISTRATION = "docs/superpowers/specs/2026-11-01-episodic-fema-preregistration.md"
DOCS50 = "docs/50_对齐确认与再标定双pilot预注册.md"

VARIANTS = ("v41", "fema", "fema_akoff")
VARIANT_SOURCE = {
    "v41": "episodic_v41_femacomp_v41_shards",
    "fema": "episodic_v41_femacomp_fema_shards",
    "fema_akoff": "episodic_v41_femacomp_fema_akoff_shards",
}
VARIANT_MERGED = {
    "v41": "episodic_femacomp_v41_merged",
    "fema": "episodic_femacomp_fema_merged",
    "fema_akoff": "episodic_femacomp_fema_akoff_merged",
}
# docs/50 §A: the fema_akoff three-way comparison reuses the registered V41
# arm from its merged artifact (V41 is never re-run); this file's pairs are the
# "other" side of the fema_akoff merge.
V41_MERGED_SOURCE = "episodic_femacomp_v41_merged/summary.json"
COMPARISONS_OUT = {
    "fema_akoff": "fema_akoff_comparisons.json",
}
THREE_STATE = {
    "BENEFIT": "pass",
    "BELOW_REGISTERED_BENEFIT": "confirmed_failure",
    "INDETERMINATE": "indeterminate",
}


def check_shard_protocol(protocol: dict, *, variant: str, mode: str, pairs_per_shard: int, where: str) -> None:
    """Variant identity + registered configuration, applied to both shard roots."""
    assert protocol["mode"] == mode, f"{where}: mode"
    assert protocol["condition"] == CONDITION, f"{where}: condition"
    assert protocol["projector_version"] == PROJECTOR_VERSION, f"{where}: projector_version"
    assert protocol["horizon"] == 300, f"{where}: horizon"
    assert protocol["checkpoint_sha256"] == EXPECTED_CHECKPOINT, f"{where}: checkpoint_sha256"
    assert protocol["geometric_hazard_veto"] is False, f"{where}: geometric_hazard_veto"
    assert protocol["online_learning"] is False, f"{where}: online_learning"
    assert protocol["pairs"] == pairs_per_shard, f"{where}: pairs"
    if variant == "v41":
        assert protocol["ablated_component"] == "action_key", f"{where}: ablated_component"
        assert protocol["action_aware_stationary_key"] is False, f"{where}: action_aware_stationary_key must be disabled"
        assert protocol["continuous_life_clock"] is True, f"{where}: continuous_life_clock"
        assert protocol["body_contact_distance_band"] is True, f"{where}: body_contact_distance_band"
        assert protocol["fema_baseline"] is False, f"{where}: fema_baseline"
    elif variant == "fema_akoff":
        assert protocol.get("ablated_component") is None, f"{where}: no component may be ablated in the fema arm"
        assert protocol["fema_baseline"] is True, f"{where}: fema_baseline"
        assert protocol["fema_k"] == FEMA_K, f"{where}: fema_k"
        assert protocol["fema_veto_rule"] == FEMA_VETO_RULE, f"{where}: fema_veto_rule"
        assert protocol["fema_ablate_action_key"] is True, f"{where}: fema_ablate_action_key"
        assert protocol["continuous_life_clock"] is True, f"{where}: continuous_life_clock"
        # The alignment under test (docs/50 §A): the fema arm carries the same
        # action-key configuration as the v4.1 arm.
        assert protocol["action_aware_stationary_key"] is False, f"{where}: action_aware_stationary_key must be disabled"
        assert protocol["body_contact_distance_band"] is True, f"{where}: body_contact_distance_band"
    else:
        assert protocol.get("ablated_component") is None, f"{where}: no component may be ablated in the fema arm"
        assert protocol["fema_baseline"] is True, f"{where}: fema_baseline"
        assert protocol["fema_k"] == FEMA_K, f"{where}: fema_k"
        assert protocol["fema_veto_rule"] == FEMA_VETO_RULE, f"{where}: fema_veto_rule"
        assert protocol["continuous_life_clock"] is True, f"{where}: continuous_life_clock"
        assert protocol["action_aware_stationary_key"] is True, f"{where}: action_aware_stationary_key"
        assert protocol["body_contact_distance_band"] is True, f"{where}: body_contact_distance_band"


def check_pair(pair: dict, *, variant: str, where: str) -> None:
    assert set(pair) == {"A0", "A1"}, f"{where}: pair keys"
    for arm in ("A0", "A1"):
        item = pair[arm]
        assert item["arm"] == arm, f"{where}: {arm} arm id"
        assert item["projector_version"] == PROJECTOR_VERSION, f"{where}: {arm} projector_version"
        assert item["episode_chain_verified"] is True, f"{where}: {arm} episode chain"
        assert item["memory_chain_verified"] is True, f"{where}: {arm} memory chain"
        assert item["replayed"] is True, f"{where}: {arm} replay"
        assert item["training_replayed"] is True, f"{where}: {arm} training replay"
        assert item["target_replayed"] is True, f"{where}: {arm} target replay"
    assert pair["A0"]["training_action_sequence"] == pair["A1"]["training_action_sequence"], (
        f"{where}: training action sequences differ"
    )
    # A0 = frozen memory-less control, identical to v4/v5 semantics.
    a0 = pair["A0"]
    assert a0["recall_scope"] == "none", f"{where}: A0 recall_scope"
    assert a0["counterevidence"] is False, f"{where}: A0 counterevidence"
    assert a0["min_damage_support"] == 0, f"{where}: A0 min_damage_support"
    assert a0["life_step_offset"] == 0, f"{where}: A0 life_step_offset"
    a1 = pair["A1"]
    assert a1["recall_scope"] == "life", f"{where}: A1 recall_scope"
    if variant == "v41":
        assert a1["counterevidence"] is True, f"{where}: A1 counterevidence"
        assert a1["min_damage_support"] == 2, f"{where}: A1 min_damage_support"
        assert a1["life_step_offset"] == a1["training_steps"], (
            f"{where}: v4.1 arm must keep the continuous life clock (life_step_offset == training_steps)"
        )
        assert "fema_baseline" not in a1 and "fema_k" not in a1 and "fema_veto_rule" not in a1, (
            f"{where}: v4.1 arm must not carry fema fields"
        )
    else:
        assert a1["fema_baseline"] is True, f"{where}: A1 fema_baseline"
        assert a1["fema_k"] == FEMA_K, f"{where}: A1 fema_k"
        assert a1["fema_veto_rule"] == FEMA_VETO_RULE, f"{where}: A1 fema_veto_rule"
        # FemaActionAdapter replaces the whole vetoer: the v4.1 evidence rules
        # (counterevidence / min_damage_support) are not part of this arm.
        assert a1["counterevidence"] is False, f"{where}: A1 counterevidence"
        assert a1["min_damage_support"] == 0, f"{where}: A1 min_damage_support"
        assert a1["life_step_offset"] == 0, f"{where}: A1 life_step_offset"
        if variant == "fema_akoff":
            assert a1["fema_ablate_action_key"] is True, f"{where}: A1 fema_ablate_action_key"


def load_shards(source: Path, *, variant: str, mode: str, shards: int, pairs_per_shard: int,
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
            protocol, variant=variant, mode=mode, pairs_per_shard=pairs_per_shard,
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
            check_pair(pair, variant=variant, where=f"shard_{i} offset {offset}")
            for arm in ("A0", "A1"):
                item = pair[arm]
                assert item["training_world_seed"] == train0 + i * pairs_per_shard + offset, (
                    f"shard_{i} offset {offset}: training seed"
                )
                assert item["seed"] == target0 + i * pairs_per_shard + offset, f"shard_{i} offset {offset}: target seed"
        payloads.append(payload)
    pairs = [pair for payload in payloads for pair in payload["pairs"]]
    train_end = train0 + shards * pairs_per_shard
    target_end = target0 + shards * pairs_per_shard
    assert sorted(pair["A0"]["training_world_seed"] for pair in pairs) == list(range(train0, train_end))
    assert sorted(pair["A0"]["seed"] for pair in pairs) == list(range(target0, target_end))
    assert len({(pair["A0"]["training_world_seed"], pair["A0"]["seed"]) for pair in pairs}) == shards * pairs_per_shard
    return payloads, shard_hashes, pairs


def cross_check_a0(v41_pairs: list[dict], fema_pairs: list[dict]) -> None:
    """Preregistration §2: the two runs carry their own A0, bit-identical."""
    v41_by_key = {(pair["A0"]["training_world_seed"], pair["A0"]["seed"]): pair for pair in v41_pairs}
    fema_by_key = {(pair["A0"]["training_world_seed"], pair["A0"]["seed"]): pair for pair in fema_pairs}
    assert set(v41_by_key) == set(fema_by_key), "variant seed coverage differs (A0 cross-check)"
    for key in sorted(v41_by_key):
        assert v41_by_key[key]["A0"] == fema_by_key[key]["A0"], f"A0 records differ between the two runs at {key}"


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


def machine_verdict(damage_ci: list[float], protection: bool) -> str:
    if damage_ci[0] >= MINIMUM_EFFECT and protection:
        return "BENEFIT"
    if damage_ci[1] < MINIMUM_EFFECT:
        return "BELOW_REGISTERED_BENEFIT"
    return "INDETERMINATE"


def final_state(damage_ci: list[float], steps_ci: list[float], gates_ok: bool, mode: str) -> dict:
    """Registered three-state output (pass / confirmed_failure / indeterminate).

    Same order as ``summarise`` (BENEFIT requires the 0.05 damage line AND the
    -5 survival protection line; BELOW_REGISTERED_BENEFIT is decided by the CI
    upper bound alone), with the participation gate flipping any state to
    ``indeterminate`` exactly as the ablation merge flips the formal verdict.
    """
    protection = steps_ci[0] >= -SURVIVAL_MARGIN
    machine = machine_verdict(damage_ci, protection)
    state = THREE_STATE[machine]
    if not gates_ok:
        state = "indeterminate"
    out = {"three_state": state}
    if mode == "formal":
        out["machine_verdict"] = machine
    return out


def build_comparisons(v41_pairs: list[dict], fema_pairs: list[dict], mode: str, *, fema_name: str = "fema") -> dict:
    """The three registered comparisons (preregistration §4), computed once.

    ``fema_name`` labels the non-v41 memory arm ("fema" for the registered
    femacomp, "fema_akoff" for the docs/50 §A alignment variant); the labels
    follow it (``<fema_name>_vs_a0``, ``v41_vs_<fema_name>``). Comparison 3
    pairs the two variants' A1 lives by (training_world_seed, seed); its damage
    difference is FEMA - V41 per 100 steps (positive = the v4.1 mechanism
    complexity adds benefit over the naive baseline) and its steps difference
    is V41 - FEMA (protection: CI lower bound >= -5).
    """
    comparisons = {}
    for label, pairs, direction in (
        ("v41_vs_a0", v41_pairs,
         "damage_difference_A0_minus_A1 = A0 - V41 (positive: v4.1 memory reduces damage); "
         "steps_difference_A1_minus_A0 = V41 - A0"),
        (f"{fema_name}_vs_a0", fema_pairs,
         "damage_difference_A0_minus_A1 = A0 - FEMA (positive: the naive baseline reduces damage); "
         "steps_difference_A1_minus_A0 = FEMA - A0"),
    ):
        comp = summarise(pairs, mode, MINIMUM_EFFECT, SURVIVAL_MARGIN)
        gate = engagement_block(pairs)
        comp.update(gate)
        protection = comp["steps_difference_ci95"][0] >= -SURVIVAL_MARGIN
        if mode == "formal":
            assert comp["survival_protection_passed"] == protection, f"{label}: protection"
        comp["protection_passed"] = protection
        comp.update(final_state(comp["damage_difference_ci95"], comp["steps_difference_ci95"],
                                gate["engagement_passed"], mode))
        comp["direction"] = direction
        comparisons[label] = comp
    v41_by_key = {(pair["A0"]["training_world_seed"], pair["A0"]["seed"]): pair for pair in v41_pairs}
    fema_by_key = {(pair["A0"]["training_world_seed"], pair["A0"]["seed"]): pair for pair in fema_pairs}
    assert set(v41_by_key) == set(fema_by_key), "variant seed coverage differs (comparison 3)"
    keys = sorted(v41_by_key)
    damage_diffs = [
        fema_by_key[key]["A1"]["damage_events_per_hundred"] - v41_by_key[key]["A1"]["damage_events_per_hundred"]
        for key in keys
    ]
    steps_diffs = [
        v41_by_key[key]["A1"]["steps"] - fema_by_key[key]["A1"]["steps"]
        for key in keys
    ]
    damage_ci = paired_bootstrap_ci(damage_diffs)
    steps_ci = paired_bootstrap_ci(steps_diffs)
    gates_ok = comparisons["v41_vs_a0"]["engagement_passed"] and comparisons[f"{fema_name}_vs_a0"]["engagement_passed"]
    comparisons[f"v41_vs_{fema_name}"] = {
        "pairs": len(keys),
        "damage_difference": statistics.fmean(damage_diffs),
        "damage_difference_ci95": list(damage_ci),
        "damage_paired_sd": statistics.stdev(damage_diffs) if len(damage_diffs) > 1 else 0.0,
        "steps_difference": statistics.fmean(steps_diffs),
        "steps_difference_ci95": list(steps_ci),
        "protection_passed": steps_ci[0] >= -SURVIVAL_MARGIN,
        "engagement_passed": gates_ok,
        "direction": "damage_difference = FEMA - V41 (positive: v4.1 mechanism complexity adds benefit over the "
                     "naive baseline); steps_difference = V41 - FEMA",
        **final_state(damage_ci, steps_ci, gates_ok, mode),
    }
    return comparisons


def check_merged_protocol(protocol: dict, *, variant: str, mode: str, train0: int, target0: int,
                          shards: int, pairs_per_shard: int, where: str) -> None:
    train_end = train0 + shards * pairs_per_shard
    target_end = target0 + shards * pairs_per_shard
    assert protocol["mode"] == mode, f"{where}: mode"
    assert protocol["condition"] == CONDITION, f"{where}: condition"
    assert protocol["projector_version"] == PROJECTOR_VERSION, f"{where}: projector_version"
    assert protocol["horizon"] == 300, f"{where}: horizon"
    assert protocol["checkpoint_sha256"] == EXPECTED_CHECKPOINT, f"{where}: checkpoint_sha256"
    assert protocol["geometric_hazard_veto"] is False, f"{where}: geometric_hazard_veto"
    assert protocol["online_learning"] is False, f"{where}: online_learning"
    assert protocol["training_seed_range"] == [train0, train_end - 1], f"{where}: training_seed_range"
    assert protocol["target_seed_range"] == [target0, target_end - 1], f"{where}: target_seed_range"
    assert protocol["shards"] == shards and protocol["pairs_per_shard"] == pairs_per_shard, f"{where}: shard layout"
    assert protocol["pairs"] == shards * pairs_per_shard, f"{where}: pairs"
    assert protocol["preregistration"] == PREREGISTRATION, f"{where}: preregistration"
    if variant == "v41":
        assert protocol["variant"] == "v41", f"{where}: variant"
        assert protocol["ablated_component"] == "action_key", f"{where}: ablated_component"
        assert protocol["action_aware_stationary_key"] is False, f"{where}: action_aware_stationary_key"
        assert protocol["continuous_life_clock"] is True, f"{where}: continuous_life_clock"
        assert protocol["body_contact_distance_band"] is True, f"{where}: body_contact_distance_band"
        assert protocol["fema_baseline"] is False, f"{where}: fema_baseline"
    elif variant == "fema_akoff":
        assert protocol["variant"] == "fema_akoff", f"{where}: variant"
        assert protocol.get("ablated_component") is None, f"{where}: no ablated component"
        assert protocol["fema_baseline"] is True, f"{where}: fema_baseline"
        assert protocol["fema_k"] == FEMA_K, f"{where}: fema_k"
        assert protocol["fema_veto_rule"] == FEMA_VETO_RULE, f"{where}: fema_veto_rule"
        assert protocol["fema_ablate_action_key"] is True, f"{where}: fema_ablate_action_key"
        assert protocol["continuous_life_clock"] is True, f"{where}: continuous_life_clock"
        assert protocol["action_aware_stationary_key"] is False, f"{where}: action_aware_stationary_key"
        assert protocol["body_contact_distance_band"] is True, f"{where}: body_contact_distance_band"
        assert protocol["docs50"] == DOCS50, f"{where}: docs50"
        assert protocol["other_variant"]["variant"] == "v41", f"{where}: other_variant"
        assert protocol["other_variant"]["source"] == V41_MERGED_SOURCE, f"{where}: other_variant source"
    else:
        assert protocol["variant"] == "fema", f"{where}: variant"
        assert protocol.get("ablated_component") is None, f"{where}: no ablated component"
        assert protocol["fema_baseline"] is True, f"{where}: fema_baseline"
        assert protocol["fema_k"] == FEMA_K, f"{where}: fema_k"
        assert protocol["fema_veto_rule"] == FEMA_VETO_RULE, f"{where}: fema_veto_rule"
        assert protocol["continuous_life_clock"] is True, f"{where}: continuous_life_clock"
        assert protocol["action_aware_stationary_key"] is True, f"{where}: action_aware_stationary_key"
        assert protocol["body_contact_distance_band"] is True, f"{where}: body_contact_distance_band"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=VARIANTS, required=True)
    parser.add_argument("--shards", type=int, default=30)
    parser.add_argument("--pairs-per-shard", type=int, default=100)
    parser.add_argument("--train0", type=int, default=990000)
    parser.add_argument("--target0", type=int, default=995000)
    parser.add_argument("--source", default=None,
                        help="own-variant shard root (default: results/<VARIANT_SOURCE[variant]>)")
    parser.add_argument("--source-other", default=None,
                        help="other-variant shard root (default: results/<VARIANT_SOURCE[other]>)")
    parser.add_argument("--out", default=None,
                        help="output directory (default: results/<VARIANT_MERGED[variant]>)")
    parser.add_argument("--expect-mode", choices=("formal", "pilot"), default="formal",
                        help="'pilot' exists only for dev smoke of this merger; formal runs use the default")
    args = parser.parse_args()
    variant = args.variant
    other = "fema" if variant == "v41" else "v41"
    source = Path(args.source) if args.source else ROOT / "results" / VARIANT_SOURCE[variant]
    out = Path(args.out) if args.out else ROOT / "results" / VARIANT_MERGED[variant]

    own_payloads, own_hashes, own_pairs = load_shards(
        source, variant=variant, mode=args.expect_mode, shards=args.shards,
        pairs_per_shard=args.pairs_per_shard, train0=args.train0, target0=args.target0,
    )

    # Cross-variant protocol agreement (preregistration §2/§5): the fema
    # protocol fields both variants must share, read from both roots.
    shared_fields = (
        ("checkpoint_sha256", EXPECTED_CHECKPOINT),
        ("projector_version", PROJECTOR_VERSION),
        ("horizon", 300),
        ("online_learning", False),
    )
    for own_payload in own_payloads:
        for field, expected in shared_fields:
            assert own_payload["protocol"][field] == expected, f"own protocol {field}"

    v41_registered_comparisons = None
    other_merged_sha = None
    if variant == "fema_akoff":
        # docs/50 §A: the registered V41 arm is reused from its merged
        # artifact (never re-run for this comparison). Its protocol is checked
        # here, its pairs A0-cross-checked below, and its registered v41_vs_a0
        # comparison is re-derived from its own pairs further down.
        other_merged_path = Path(args.source_other) if args.source_other else ROOT / "results" / V41_MERGED_SOURCE
        other_raw = other_merged_path.read_bytes()
        other_merged = json.loads(other_raw)
        other_protocol = other_merged["protocol"]
        assert other_protocol["variant"] == "v41", "v41 merged protocol: variant"
        assert other_protocol["mode"] == "formal", "v41 merged protocol: mode"
        assert other_protocol["ablated_component"] == "action_key", "v41 merged protocol: ablated_component"
        assert other_protocol["action_aware_stationary_key"] is False, "v41 merged protocol: action key"
        assert other_protocol["fema_baseline"] is False, "v41 merged protocol: fema_baseline"
        for field, expected in shared_fields:
            assert other_protocol[field] == expected, f"v41 merged protocol {field}"
        train_end = args.train0 + args.shards * args.pairs_per_shard
        target_end = args.target0 + args.shards * args.pairs_per_shard
        assert other_protocol["training_seed_range"] == [args.train0, train_end - 1], "v41 merged protocol: training seeds"
        assert other_protocol["target_seed_range"] == [args.target0, target_end - 1], "v41 merged protocol: target seeds"
        assert other_protocol["pairs"] == args.shards * args.pairs_per_shard, "v41 merged protocol: pairs"
        other_pairs = other_merged["pairs"]
        assert sorted(pair["A0"]["training_world_seed"] for pair in other_pairs) == list(range(args.train0, train_end))
        assert sorted(pair["A0"]["seed"] for pair in other_pairs) == list(range(args.target0, target_end))
        assert len(other_pairs) == args.shards * args.pairs_per_shard
        for index, pair in enumerate(other_pairs):
            check_pair(pair, variant="v41", where=f"v41 merged pair {index}")
        other_hashes = {V41_MERGED_SOURCE: hashlib.sha256(other_raw).hexdigest()}
        other_merged_sha = other_hashes[V41_MERGED_SOURCE]
        v41_registered_comparisons = other_merged["registered_comparisons"]
    else:
        source_other = Path(args.source_other) if args.source_other else ROOT / "results" / VARIANT_SOURCE[other]
        other_payloads, other_hashes, other_pairs = load_shards(
            source_other, variant=other, mode=args.expect_mode, shards=args.shards,
            pairs_per_shard=args.pairs_per_shard, train0=args.train0, target0=args.target0,
        )
        for other_payload in other_payloads:
            for field, expected in shared_fields:
                assert other_payload["protocol"][field] == expected, f"other protocol {field}"

    cross_check_a0(own_pairs, other_pairs)
    v41_pairs, fema_pairs = (own_pairs, other_pairs) if variant == "v41" else (other_pairs, own_pairs)
    fema_name = "fema" if variant == "v41" else variant

    # ---- three registered comparisons (computed once, deterministic) ----
    comparisons = build_comparisons(v41_pairs, fema_pairs, args.expect_mode, fema_name=fema_name)

    # docs/50 §A recheck: the V41-vs-A0 comparison recomputed from the reused
    # merged pairs must equal the registered block in that artifact.
    if variant == "fema_akoff":
        assert comparisons["v41_vs_a0"] == v41_registered_comparisons["v41_vs_a0"], (
            "v41_vs_a0 recomputation differs from the registered v41 merged artifact"
        )

    # ---- primary verdict for this variant (registered v4 semantics) ----
    own_label = {"v41": "v41_vs_a0", "fema": "fema_vs_a0", "fema_akoff": "fema_akoff_vs_a0"}[variant]
    summary = {key: value for key, value in comparisons[own_label].items()
               if key not in ("direction", "machine_verdict", "three_state")}
    if args.expect_mode == "formal":
        summary["machine_verdict_before_engagement_gate"] = comparisons[own_label]["machine_verdict"]
        summary["verdict"] = (
            comparisons[own_label]["machine_verdict"] if summary["engagement_passed"] else "INDETERMINATE"
        )
        summary["three_state"] = THREE_STATE[summary["verdict"]]
    else:
        summary["three_state"] = comparisons[own_label]["three_state"]

    out.mkdir(parents=True, exist_ok=False)
    protocol = {
        "mode": args.expect_mode,
        "condition": CONDITION,
        "projector_version": PROJECTOR_VERSION,
        "variant": variant,
        "geometric_hazard_veto": False,
        "training_seed_range": [args.train0, args.train0 + args.shards * args.pairs_per_shard - 1],
        "target_seed_range": [args.target0, args.target0 + args.shards * args.pairs_per_shard - 1],
        "pairs": args.shards * args.pairs_per_shard,
        "shards": args.shards,
        "pairs_per_shard": args.pairs_per_shard,
        "horizon": 300,
        "checkpoint_sha256": EXPECTED_CHECKPOINT,
        "online_learning": False,
        "cross_variant_protocol_agreement": {
            "checkpoint_sha256": EXPECTED_CHECKPOINT,
            "projector_version": PROJECTOR_VERSION,
            "horizon": 300,
            "online_learning": False,
            "seed_coverage_identical": True,
            "A0_records_identical_across_variants": True,
        },
        "preregistration": PREREGISTRATION,
    }
    if variant == "v41":
        protocol.update({
            "ablated_component": "action_key",
            "continuous_life_clock": True,
            "action_aware_stationary_key": False,
            "body_contact_distance_band": True,
            "fema_baseline": False,
        })
    elif variant == "fema_akoff":
        protocol.update({
            "ablated_component": None,
            "continuous_life_clock": True,
            "action_aware_stationary_key": False,
            "body_contact_distance_band": True,
            "fema_baseline": True,
            "fema_k": FEMA_K,
            "fema_veto_rule": FEMA_VETO_RULE,
            "fema_ablate_action_key": True,
            "docs50": DOCS50,
            "other_variant": {
                "variant": "v41",
                "source": V41_MERGED_SOURCE,
                "sha256": other_merged_sha,
            },
        })
    else:
        protocol.update({
            "ablated_component": None,
            "continuous_life_clock": True,
            "action_aware_stationary_key": True,
            "body_contact_distance_band": True,
            "fema_baseline": True,
            "fema_k": FEMA_K,
            "fema_veto_rule": FEMA_VETO_RULE,
        })
    result = {
        "protocol": protocol,
        "summary": summary,
        "registered_comparisons": comparisons,
        "shard_summary_sha256": own_hashes,
        **(
            {"cross_variant_merged_summary_sha256": other_hashes}
            if variant == "fema_akoff"
            else {"cross_variant_shard_summary_sha256": other_hashes}
        ),
        "pairs": own_pairs,
    }
    raw = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    (out / "summary.json").write_bytes(raw)
    if variant == "fema_akoff":
        comparisons_payload = {
            "protocol": {
                "variant": variant,
                "mode": args.expect_mode,
                "condition": CONDITION,
                "preregistration": PREREGISTRATION,
                "docs50": DOCS50,
                "own_source": f"results/{VARIANT_SOURCE[variant]}",
                "own_shards": args.shards,
                "pairs_per_shard": args.pairs_per_shard,
                "other_source": f"results/{V41_MERGED_SOURCE}",
                "other_sha256": other_merged_sha,
                "merged_summary_sha256": hashlib.sha256(raw).hexdigest(),
            },
            "comparisons": comparisons,
        }
        comparisons_path = ROOT / "results" / COMPARISONS_OUT[variant]
        comparisons_path.write_text(
            json.dumps(comparisons_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"COMPARISONS_JSON={comparisons_path}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("COMPARISONS=" + json.dumps(comparisons, ensure_ascii=False))
    for label, comp in comparisons.items():
        print(f"THREE_STATE_{label}={comp['three_state']}")
        if "machine_verdict" in comp:
            print(f"MACHINE_VERDICT_{label}={comp['machine_verdict']}")
    print(f"MERGED_PAIRS={len(own_pairs)}")
    print(f"MERGED_SHARDS={len(own_payloads)}")
    print(f"MERGED_SUMMARY_SHA256={hashlib.sha256(raw).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
