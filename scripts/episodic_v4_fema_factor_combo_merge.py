"""Validate and merge the docs/54 factor-combination interaction pilot.

Mirror of ``scripts/episodic_v4_fema_factor_merge.py`` (registered CI/verdict
machinery: same ``summarise``, same ``paired_bootstrap_ci``, same engagement
gate, same thresholds, same comparison functions -- imported, not
reimplemented), parameterized for the four registered combination arms of the
docs/54 preregistration §1: ``ce_mds`` (K_CE_MDS), ``clock_recall``
(K_CLOCK_RECALL), ``ce_recall`` (K_CE_RECALL), ``four`` (K_FOUR).
F_DECISION is excluded (docs/54 §1: provably equivalent to MDS at k=3).

BASE is not rerun: the merge reuses the registered five-factor decomposition's
BASE arm (``results/factor_decomp/base_shards``, the same seed block
998000-998999 / 999000-999999 -- docs/54 §2, zero new seed consumption) and
cross-checks every run's own A0 records bit-for-bit against it (femacomp
precedent). One invocation per arm via ``--arm <name>`` validates that arm's
shard root (``results/factor_combo_<arm>_shards``: protocol factor fields
exactly the registered arm state) plus the reused BASE root, and writes a
merged artifact ``results/factor_combo_merged/<arm>/summary.json`` holding the
arm's comparisons and both arms' pairs. ``--arm all`` does this for every
combination in one deterministic block and additionally writes the deliverable
``results/factor_combo_comparisons.json`` with every registered comparison
computed once:

- ``<arm>_vs_base`` (docs/54 §3.1): paired damage-rate difference
  ``benefit_difference = A1_base - A1_arm`` per 100 steps, 95% CI via the
  imported ``paired_bootstrap_ci``; attribution ``harmful`` / ``beneficial`` /
  ``indeterminate`` exactly as the registered factor-merge rule; the paired
  survival difference (arm minus base) is reported alongside with its CI and
  the registered -5 protection line.
- ``<arm>_vs_a0`` / ``base_vs_a0`` (docs/54 §3.2): the registered three-state
  comparison of each memory arm against its own A0.

The deliverable additionally carries the mechanical interaction scan of
docs/54 §3.3 (which combinations beat BASE with the CI excluding 0, whether
additivity holds, which combinations fail their own vs-A0 benefit). Pilot
numbers do not enter conclusions: registration requires independent
replication (docs/54 §3.4 multiplicity disclosure).

The merged artifacts assert ``all_episode_chains_verified`` /
``all_memory_chains_verified`` / ``all_replayed`` per shard (§5 of the
factor-decomposition preregistration, carried over) before any comparison is
computed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.episodic_v4_fema_factor_merge import (  # noqa: E402
    CONDITION,
    EXPECTED_CHECKPOINT,
    FACTOR_FIELDS,
    FEMA_K,
    MINIMUM_EFFECT,
    PROJECTOR_VERSION,
    SURVIVAL_MARGIN,
    cross_check_a0,
    engagement_block,
    vs_a0_comparison,
    vs_base_comparison,
)

PREREGISTRATION = "docs/54_因素组合交互pilot预注册.md"
COMBO_ARMS = ("ce_mds", "clock_recall", "ce_recall", "four")

# docs/54 §1/§2: the exact factor state of every arm. All arms (including the
# reused BASE) share fema_baseline=True, fema_k=3, fema_ablate_action_key=True.
# K_CE_MDS: joint filter -- a veto needs damage votes >= 2 AND strictly greater
# than safe votes. K_CLOCK_RECALL: lifecycle-aware v4.1 relative-geometry
# recall. K_CE_RECALL: strict-greater voting with exact-key recall. K_FOUR:
# all four composable factors.
COMBO_ARM_FACTOR_STATE = {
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
    "ce_mds": {
        "fema_veto_rule": "damage_gt_safe",
        "fema_counterevidence": True,
        "fema_min_damage_support": 2,
        "fema_life_clock": False,
        "fema_recall_mode": "fema_knn",
        "fema_decision_mode": "fema_vote",
        "counterevidence": True,
        "min_damage_support": 2,
    },
    "clock_recall": {
        "fema_veto_rule": "damage_ge_safe",
        "fema_counterevidence": False,
        "fema_min_damage_support": 0,
        "fema_life_clock": True,
        "fema_recall_mode": "v41_key",
        "fema_decision_mode": "fema_vote",
        "counterevidence": False,
        "min_damage_support": 0,
    },
    "ce_recall": {
        "fema_veto_rule": "damage_gt_safe",
        "fema_counterevidence": True,
        "fema_min_damage_support": 0,
        "fema_life_clock": False,
        "fema_recall_mode": "v41_key",
        "fema_decision_mode": "fema_vote",
        "counterevidence": True,
        "min_damage_support": 0,
    },
    "four": {
        "fema_veto_rule": "damage_gt_safe",
        "fema_counterevidence": True,
        "fema_min_damage_support": 2,
        "fema_life_clock": True,
        "fema_recall_mode": "v41_key",
        "fema_decision_mode": "fema_vote",
        "counterevidence": True,
        "min_damage_support": 2,
    },
}

BASE_SOURCE_DEFAULT = "results/factor_decomp/base_shards"


def check_shard_protocol(protocol: dict, *, arm: str, mode: str, pairs_per_shard: int, where: str) -> None:
    """Arm identity + registered configuration, applied to every shard root."""
    state = COMBO_ARM_FACTOR_STATE[arm]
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
    state = COMBO_ARM_FACTOR_STATE[arm]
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
    if state["fema_life_clock"]:
        assert a1["life_step_offset"] == a1["training_steps"], (
            f"{where}: {arm} must run the continuous clock (life_step_offset == training_steps)"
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


def merged_protocol(arm: str, mode: str, train0: int, target0: int, shards: int, pairs_per_shard: int,
                    shard_hashes: dict[str, dict[str, str]], base_source: Path) -> dict:
    train_end = train0 + shards * pairs_per_shard
    target_end = target0 + shards * pairs_per_shard
    return {
        "mode": mode,
        "condition": CONDITION,
        "projector_version": PROJECTOR_VERSION,
        "preregistration": PREREGISTRATION,
        "arm": arm,
        **({} if arm == "all" else {"arm_factor_state": dict(COMBO_ARM_FACTOR_STATE[arm])}),
        "all_arms_factor_state": {name: dict(state) for name, state in COMBO_ARM_FACTOR_STATE.items()},
        "fema_baseline": True,
        "fema_k": FEMA_K,
        "fema_ablate_action_key": True,
        "geometric_hazard_veto": False,
        "base_source": str(base_source),
        "base_provenance": (
            "reused BASE arm of the registered five-factor decomposition (docs/53), same seed block; "
            "A0 records cross-checked bit-for-bit (femacomp precedent, docs/54 §2)"
        ),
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


def interaction_scan(comparisons: dict) -> dict:
    """Mechanical mirror of the docs/54 §3.3 interaction determination."""
    per = {}
    confirmed = []
    failures = []
    for arm in COMBO_ARMS:
        vs_base = comparisons[f"{arm}_vs_base"]
        vs_a0 = comparisons[f"{arm}_vs_a0"]
        per[arm] = {
            "vs_base_factor_attribution": vs_base["factor_attribution"],
            "vs_base_benefit_difference": vs_base["benefit_difference_base_minus_arm"],
            "vs_base_benefit_difference_ci95": vs_base["benefit_difference_ci95"],
            "vs_base_steps_difference_arm_minus_base": vs_base["steps_difference_arm_minus_base"],
            "vs_base_steps_difference_ci95": vs_base["steps_difference_ci95"],
            "vs_a0_three_state": vs_a0["three_state"],
        }
        if vs_base["factor_attribution"] == "beneficial":
            confirmed.append(arm)
        if vs_a0["three_state"] == "confirmed_failure":
            failures.append(arm)
    return {
        "rule": (
            "docs/54 §3.3: a combination with benefit_difference > 0 and CI95 lower > 0 vs BASE confirms "
            "the interaction for that combination; additivity (no positive edge) when no combination "
            "reaches 'beneficial'; a combination whose own vs-A0 benefit is BELOW_REGISTERED_BENEFIT is "
            "a confirmed failure. Pilot: registration requires independent replication in the H1c "
            "preregistration (docs/54 §3.4 multiplicity disclosure)."
        ),
        "per_combination": per,
        "interaction_confirmed_combinations": confirmed,
        "additivity_no_positive_edge": not confirmed,
        "confirmed_failure_combinations": failures,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", choices=COMBO_ARMS + ("all",), required=True)
    parser.add_argument("--shards", type=int, default=10)
    parser.add_argument("--pairs-per-shard", type=int, default=100)
    parser.add_argument("--train0", type=int, default=998000)
    parser.add_argument("--target0", type=int, default=999000)
    parser.add_argument("--base-source", default=None,
                        help=f"reused BASE shard root (default: {BASE_SOURCE_DEFAULT})")
    parser.add_argument("--source-parent", default=None,
                        help="parent of the combination shard roots "
                             "(default: results; roots are <parent>/factor_combo_<arm>_shards)")
    parser.add_argument("--merged-root", default=None,
                        help="per-arm merged artifact root (default: results/factor_combo_merged)")
    parser.add_argument("--out", default=None,
                        help="deliverable path for --arm all (default: results/factor_combo_comparisons.json)")
    parser.add_argument("--expect-mode", choices=("formal", "pilot"), default="formal",
                        help="'pilot' exists only for dev smoke of this merger; formal runs use the default")
    args = parser.parse_args()
    mode = args.expect_mode
    base_source = Path(args.base_source) if args.base_source else ROOT / BASE_SOURCE_DEFAULT
    source_parent = Path(args.source_parent) if args.source_parent else ROOT / "results"
    merged_root = Path(args.merged_root) if args.merged_root else ROOT / "results" / "factor_combo_merged"
    arms = list(COMBO_ARMS) if args.arm == "all" else [args.arm]

    loaded = {}
    payloads, hashes, pairs = load_shards(
        base_source, arm="base", mode=mode, shards=args.shards,
        pairs_per_shard=args.pairs_per_shard, train0=args.train0, target0=args.target0,
    )
    loaded["base"] = {"payloads": payloads, "hashes": hashes, "pairs": pairs}
    for arm in arms:
        payloads, hashes, pairs = load_shards(
            source_parent / f"factor_combo_{arm}_shards", arm=arm, mode=mode, shards=args.shards,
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

    shard_hashes = {arm: loaded[arm]["hashes"] for arm in loaded}

    def write_arm_artifact(arm: str) -> Path:
        """Per-arm merged artifact: the arm's comparisons plus both arms' pairs."""
        arm_comparisons = {
            "base_vs_a0": comparisons["base_vs_a0"],
            f"{arm}_vs_base": comparisons[f"{arm}_vs_base"],
            f"{arm}_vs_a0": comparisons[f"{arm}_vs_a0"],
        }
        out_dir = merged_root / arm
        out_dir.mkdir(parents=True, exist_ok=True)
        result = {
            "protocol": merged_protocol(arm, mode, args.train0, args.target0, args.shards,
                                        args.pairs_per_shard,
                                        {"base": shard_hashes["base"], arm: shard_hashes[arm]},
                                        base_source),
            "comparisons": arm_comparisons,
            "pairs": {"base": loaded["base"]["pairs"], arm: loaded[arm]["pairs"]},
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
    for arm in COMBO_ARMS:
        write_arm_artifact(arm)
    out = Path(args.out) if args.out else ROOT / "results" / "factor_combo_comparisons.json"
    protocol = merged_protocol("all", mode, args.train0, args.target0, args.shards,
                               args.pairs_per_shard, shard_hashes, base_source)
    protocol["arms"] = list(COMBO_ARMS)
    protocol["engagement_passed_by_arm"] = {
        arm: engagement_block(loaded[arm]["pairs"])["engagement_passed"] for arm in loaded
    }
    result = {
        "protocol": protocol,
        "comparisons": comparisons,
        "interaction_scan": interaction_scan(comparisons),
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
