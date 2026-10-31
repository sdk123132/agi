"""Offline error attribution for the frozen cross-world episodic-formal logs.

This is a read-only diagnostic, not a behavior experiment. Environment truth is
used only to label the immediate damage outcome of already logged candidate
actions; it is never supplied to a policy.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.episodic_action_engagement_probe import load_probe_agent  # noqa: E402
from scripts.episodic_action_probe import MEMORY_CONFIG, body_key_for  # noqa: E402
from viability_agi.environment import ActionType  # noqa: E402
from viability_agi.episodic_action import damage_query  # noqa: E402
from viability_agi.episodic_projector import _nearest, project_transition  # noqa: E402
from viability_agi.episodic_rebuild import _action, _observation, rebuild_from_events  # noqa: E402
from viability_agi.episodic_types import EpisodeKey, OutcomeType, Scope, SourceRef  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402


def base_key(key: EpisodeKey) -> tuple:
    return (key.relation.value, key.distance_band, key.sector_delta, key.body)


def key_text(key: tuple) -> str:
    relation, distance, sector, body = key
    return json.dumps({
        "relation": relation,
        "distance_band": distance,
        "sector_delta": sector,
        "body": body.to_dict(),
    }, ensure_ascii=False, sort_keys=True)


def ratio(numerator: int | float, denominator: int | float) -> float | None:
    return None if denominator == 0 else numerator / denominator


def landing(position: tuple[float, float], action, config) -> tuple[float, float]:
    x, y = position
    dx, dy = action.dx, action.dy
    if action.kind is ActionType.MOVE:
        distance = math.hypot(dx, dy)
        if distance > config.max_move_distance and distance > 0:
            scale = config.max_move_distance / distance
            dx, dy = dx * scale, dy * scale
        x, y = x + dx, y + dy
    return (
        min(config.width, max(0.0, x)),
        min(config.height, max(0.0, y)),
    )


def outcome_counts(atoms) -> Counter:
    return Counter(atom.key.outcome.value for atom in atoms)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shards", default=str(PROJECT_ROOT / "results" / "episodic_landing_geometry_formal_shards"))
    parser.add_argument("--formal-summary", default=str(PROJECT_ROOT / "results" / "episodic_landing_geometry_formal_complete" / "summary.json"))
    parser.add_argument("--checkpoint", default=str(PROJECT_ROOT / "results" / "phase2_checkpoint_v1" / "phase2_start.json"))
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    shards = Path(args.shards)
    checkpoint = Path(args.checkpoint)
    out = Path(args.out)
    if out.exists():
        raise SystemExit("refusing to overwrite an existing diagnostic output")
    memory_paths = sorted(shards.glob("shard_*/A1/life-*.memory.jsonl"))
    if len(memory_paths) != 240:
        raise SystemExit(f"expected 240 formal lives, found {len(memory_paths)}")

    pooled_by_world: dict[tuple, dict[int, Counter]] = defaultdict(lambda: defaultdict(Counter))
    lives = []
    total_clock = Counter()
    total_veto = Counter()
    total_a0 = Counter()
    per_life = []

    for memory_path in memory_paths:
        a1_dir = memory_path.parent
        life_id = memory_path.name.removesuffix(".memory.jsonl")
        _, training_seed_text, target_seed_text = life_id.split("-")
        training_seed, target_seed = int(training_seed_text), int(target_seed_text)
        training_path = a1_dir / f"training-{training_seed}.jsonl"
        target_path = a1_dir / f"target-{target_seed}.jsonl"
        a0_target_path = a1_dir.parent / "A0" / f"target-{target_seed}.jsonl"
        # The formal package already passed full chain verification and replay.
        # Reproject the training atoms directly here; repeating full chain
        # verification for every life would dominate the diagnostic runtime.
        memory_records = JsonlEventLog(memory_path).read()
        training_atoms = tuple(
            record for record in memory_records
            if record["event_type"] == "transition_observed"
            and record["payload"]["source"]["segment_index"] == 0
        )
        atom_segments = {
            record["payload"]["atom_id"]: record["payload"]["source"]["segment_index"]
            for record in memory_records if record["event_type"] == "transition_observed"
        }
        source_to_key = {}
        agent = load_probe_agent(checkpoint)
        body = body_key_for(agent)
        training_records = JsonlEventLog(training_path).read()
        raw_training = {record["event_id"]: record for record in training_records}
        for record in memory_records:
            if record["event_type"] != "transition_observed":
                continue
            payload = record["payload"]
            source = SourceRef(**payload["source"])
            if source.segment_index != 0:
                continue
            source_record = raw_training[source.source_event_id]
            previous_record = raw_training[source.source_event_id - 1]
            atom = project_transition(
                _observation(previous_record["payload"]["observation"]),
                _action(source_record["payload"]["action"]),
                _observation(source_record["payload"]["observation"]),
                source_record["payload"]["info"],
                source,
                Scope.LIFE,
                body,
                MEMORY_CONFIG,
            )
            assert atom is not None and atom.atom_id == payload["atom_id"]
            source_to_key[atom.atom_id] = atom
        atoms = tuple(source_to_key.values())
        assert len(atoms) == len(training_atoms)
        for atom in atoms:
            if atom.key.relation.value == "damage":
                pooled_by_world[base_key(atom.key)][training_seed][atom.key.outcome.value] += 1

        action_recalls = [record for record in memory_records if record["event_type"] == "action_recalled"]
        recalls_by_step = defaultdict(list)
        for record in action_recalls:
            recalls_by_step[record["step"]].append(record)
        target_records = JsonlEventLog(target_path).read()
        previous = _observation(target_records[0]["payload"]["observation"])
        config = perturbed_world("p_hazard", target_seed)
        veto_rows = []
        query_rows = []
        life_clock = Counter()
        life_veto = Counter()
        for record in target_records[1:]:
            assert record["event_type"] == "step"
            current = _observation(record["payload"]["observation"])
            events = recalls_by_step[previous.step]
            assert len(events) % 2 == 0
            candidate_actions = []
            for cursor in range(0, len(events), 2):
                expected = EpisodeKey.from_dict(events[cursor]["payload"]["query_key"])
                options = [
                    (index, action) for index, action in enumerate(agent._actions)
                    if damage_query(previous, action, _nearest(previous, previous.visible_hazards), body, MEMORY_CONFIG) == expected
                ]
                assert options, f"no action matches logged query {life_id} step={previous.step}"
                candidate_actions.append(options)
            # filter_actions receives increasing action indices. Forward/backward
            # dynamic programming recovers possible indices without enumerating
            # an exponential number of complete assignments.
            forward = []
            backward = []
            if candidate_actions:
                forward.append({index for index, _action in candidate_actions[0]})
                for options in candidate_actions[1:]:
                    reachable = {
                        index for index, _action in options
                        if any(previous_index < index for previous_index in forward[-1])
                    }
                    assert reachable
                    forward.append(reachable)
                backward = [set() for _options in candidate_actions]
                backward[-1] = {index for index, _action in candidate_actions[-1]}
                for event_index in range(len(candidate_actions) - 2, -1, -1):
                    backward[event_index] = {
                        index for index, _action in candidate_actions[event_index]
                        if any(index < next_index for next_index in backward[event_index + 1])
                    }
            for cursor in range(0, len(events), 2):
                event_index = cursor // 2
                damage_event = events[cursor]
                safe_event = events[cursor + 1]
                expected = EpisodeKey.from_dict(damage_event["payload"]["query_key"])
                assert EpisodeKey.from_dict(safe_event["payload"]["query_key"]) == replace(expected, outcome=OutcomeType.NO_EFFECT)
                possible_indices = sorted(forward[event_index] & backward[event_index])
                assert possible_indices
                matching_actions = [(index, agent._actions[index]) for index in possible_indices]
                paired_counts = outcome_counts(atom for atom in atoms if base_key(atom.key) == base_key(expected))
                step = previous.step
                eligible_damage = [
                    atom for atom in atoms
                    if atom.key == expected
                    and atom.valid_from <= step
                    and (atom.valid_to is None or step <= atom.valid_to)
                ]
                full_damage = [atom for atom in atoms if atom.key == expected]
                damage_refs = damage_event["payload"]["memory_read_references"]
                safe_refs = safe_event["payload"]["memory_read_references"]
                training_damage_refs = sum(atom_segments[ref] == 0 for ref in damage_refs)
                target_damage_refs = sum(atom_segments[ref] == 1 for ref in damage_refs)
                assert training_damage_refs + target_damage_refs == len(damage_refs)
                vetoed = len(damage_refs) >= 2 and len(damage_refs) > len(safe_refs)
                life_clock["queries"] += 1
                life_clock["queries_with_training_damage_refs"] += training_damage_refs > 0
                life_clock["actual_training_damage_references"] += training_damage_refs
                life_clock["actual_target_damage_references"] += target_damage_refs
                life_clock["full_damage_covered"] += bool(full_damage)
                life_clock["eligible_damage_covered"] += bool(eligible_damage)
                life_clock["empty_actual_but_full_damage"] += bool(full_damage) and not damage_refs
                life_clock["full_at_least_2_but_eligible_below_2"] += len(full_damage) >= 2 and len(eligible_damage) < 2
                life_clock["damage_atoms_eligible"] += len(eligible_damage)
                life_clock["damage_atoms_full"] += len(full_damage)
                life_clock["multi_action_key_queries"] += len(candidate_actions[event_index]) > 1
                life_clock["order_disambiguated_queries"] += len(candidate_actions[event_index]) > 1 and len(possible_indices) == 1
                labels = set()
                contacts = set()
                for _index, action in matching_actions:
                    true_landing = landing(previous.position, action, config)
                    action_contacts = tuple(
                        hazard.entity_id for hazard in config.hazards
                        if math.hypot(true_landing[0] - hazard.x, true_landing[1] - hazard.y) <= config.interaction_radius
                    )
                    labels.add(bool(action_contacts))
                    contacts.update(action_contacts)
                true_damage = labels.pop() if len(labels) == 1 else None
                life_clock["oracle_ambiguous_queries"] += true_damage is None
                query_rows.append({
                    "key": base_key(expected),
                    "step": step,
                    "vetoed": vetoed,
                    "true_damage": true_damage,
                    "full_damage_support": len(full_damage),
                    "eligible_damage_support": len(eligible_damage),
                })
                if vetoed:
                    row = {
                        "training_seed": training_seed,
                        "target_seed": target_seed,
                        "step": step,
                        "candidate_action_indices": possible_indices,
                        "key": base_key(expected),
                        "true_damage": true_damage,
                        "actual_damage_support": len(damage_refs),
                        "actual_training_damage_support": training_damage_refs,
                        "actual_target_damage_support": target_damage_refs,
                        "actual_safe_support": len(safe_refs),
                        "full_damage_support": len(full_damage),
                        "eligible_damage_support": len(eligible_damage),
                        "paired_outcomes": dict(paired_counts),
                        "contacts": sorted(contacts),
                    }
                    veto_rows.append(row)
                    life_veto["vetoes"] += 1
                    life_veto["vetoes_without_training_damage_refs"] += training_damage_refs == 0
                    life_veto["unsafe_vetoes"] += true_damage is True
                    life_veto["safe_vetoes"] += true_damage is False
                    life_veto["ambiguous_vetoes"] += true_damage is None
            previous = current

        # A0 supplies target-world outcomes unaffected by episodic action feedback.
        a0_records = JsonlEventLog(a0_target_path).read()
        a0_previous = _observation(a0_records[0]["payload"]["observation"])
        a0_rows = []
        for record in a0_records[1:]:
            payload = record["payload"]
            current = _observation(payload["observation"])
            action = _action(payload["action"])
            hazard = _nearest(a0_previous, a0_previous.visible_hazards)
            if hazard is not None:
                query = damage_query(a0_previous, action, hazard, body, MEMORY_CONFIG)
                damaged = current.integrity < a0_previous.integrity
                actual_key = replace(query, outcome=OutcomeType.DAMAGED if damaged else OutcomeType.NO_EFFECT)
                matching = [atom for atom in atoms if base_key(atom.key) == base_key(actual_key)]
                counts = outcome_counts(matching)
                true_landing = landing(a0_previous.position, action, config)
                contacts = tuple(
                    hazard.entity_id for hazard in config.hazards
                    if math.hypot(true_landing[0] - hazard.x, true_landing[1] - hazard.y) <= config.interaction_radius
                )
                nearest = _nearest(a0_previous, a0_previous.visible_hazards)
                total_a0["transitions"] += 1
                total_a0["damaged"] += damaged
                total_a0["paired_key_covered"] += bool(matching)
                total_a0["paired_same_outcome_covered"] += counts[actual_key.outcome.value] > 0
                total_a0["nearest_hazard_not_in_contacts"] += damaged and nearest.entity_id not in contacts
                total_a0["band_0"] += query.distance_band == 0
                total_a0["band_0_damaged"] += damaged and query.distance_band == 0
                total_a0["band_0_safe"] += (not damaged) and query.distance_band == 0
                a0_rows.append({"key": base_key(query), "damaged": damaged, "paired": counts})
            a0_previous = current
        total_clock.update(life_clock)
        total_veto.update(life_veto)
        lives.append({"training_seed": training_seed, "target_seed": target_seed, "atoms": atoms, "queries": query_rows, "vetoes": veto_rows, "a0": a0_rows})
        per_life.append({
            "training_seed": training_seed,
            "target_seed": target_seed,
            "training_damage_atoms": sum(atom.key.outcome is OutcomeType.DAMAGED for atom in atoms),
            **dict(life_clock),
            **dict(life_veto),
        })

    formal = json.loads(Path(args.formal_summary).read_text(encoding="utf-8"))
    assert total_veto["vetoes"] == formal["summary"]["A1_total_vetoes"]

    pooled = {}
    for key, worlds in pooled_by_world.items():
        total = sum(worlds.values(), Counter())
        rates = []
        majorities = set()
        for counts in worlds.values():
            damage, safe = counts["damaged"], counts["no_effect"]
            if damage + safe:
                rates.append(damage / (damage + safe))
                if damage > safe:
                    majorities.add("damage")
                elif safe > damage:
                    majorities.add("safe")
        pooled[key] = {
            "damaged": total["damaged"],
            "no_effect": total["no_effect"],
            "worlds": len(worlds),
            "world_rate_min": min(rates),
            "world_rate_max": max(rates),
            "world_majorities": sorted(majorities),
        }

    all_vetoes = [row for life in lives for row in life["vetoes"]]
    veto_keys = {row["key"] for row in all_vetoes}
    conflicting_vetoes = [row for row in all_vetoes if len(pooled[row["key"]]["world_majorities"]) > 1]
    per_key = {}
    for key in veto_keys:
        rows = [row for row in all_vetoes if row["key"] == key]
        per_key[key_text(key)] = {
            "vetoes": len(rows),
            "safe_vetoes": sum(row["true_damage"] is False for row in rows),
            "unsafe_vetoes": sum(row["true_damage"] is True for row in rows),
            "ambiguous_vetoes": sum(row["true_damage"] is None for row in rows),
            "pooled_training": pooled[key],
        }

    paired_train_damage = 0
    paired_train_total = 0
    pooled_train_damage = 0
    pooled_train_total = 0
    matched_a0 = 0
    for life in lives:
        for row in life["a0"]:
            counts = row["paired"]
            total = sum(counts.values())
            if total:
                matched_a0 += 1
                paired_train_damage += counts["damaged"]
                paired_train_total += total
                pooled_counts = pooled[row["key"]]
                pooled_train_damage += pooled_counts["damaged"]
                pooled_train_total += pooled_counts["damaged"] + pooled_counts["no_effect"]

    summary = {
        "lives": len(lives),
        "clock_and_coverage": {
            **dict(total_clock),
            "full_damage_coverage_rate": ratio(total_clock["full_damage_covered"], total_clock["queries"]),
            "eligible_damage_coverage_rate": ratio(total_clock["eligible_damage_covered"], total_clock["queries"]),
            "coverage_loss_from_clock_percentage_points": 100.0 * (
                ratio(total_clock["full_damage_covered"], total_clock["queries"])
                - ratio(total_clock["eligible_damage_covered"], total_clock["queries"])
            ),
            "empty_actual_but_full_damage_rate_among_full_covered": ratio(
                total_clock["empty_actual_but_full_damage"], total_clock["full_damage_covered"]
            ),
        },
        "immediate_oracle_veto_attribution": {
            **dict(total_veto),
            "safe_veto_fraction_of_all": ratio(total_veto["safe_vetoes"], total_veto["vetoes"]),
            "safe_veto_fraction_of_oracle_attributed": ratio(
                total_veto["safe_vetoes"], total_veto["safe_vetoes"] + total_veto["unsafe_vetoes"]
            ),
            "conflicting_world_majority_vetoes": len(conflicting_vetoes),
            "conflicting_world_majority_safe_vetoes": sum(row["true_damage"] is False for row in conflicting_vetoes),
            "conflicting_world_majority_unsafe_vetoes": sum(row["true_damage"] is True for row in conflicting_vetoes),
            "conflicting_world_majority_ambiguous_vetoes": sum(row["true_damage"] is None for row in conflicting_vetoes),
            "distinct_veto_keys": len(veto_keys),
            "distinct_veto_keys_with_world_conflict": len({row["key"] for row in conflicting_vetoes}),
        },
        "a0_target_actual_transitions": {
            **dict(total_a0),
            "paired_key_coverage_rate": ratio(total_a0["paired_key_covered"], total_a0["transitions"]),
            "paired_same_outcome_coverage_rate": ratio(total_a0["paired_same_outcome_covered"], total_a0["transitions"]),
            "target_damage_rate": ratio(total_a0["damaged"], total_a0["transitions"]),
            "paired_training_damage_rate_weighted_by_a0_keys": ratio(paired_train_damage, paired_train_total),
            "pooled_training_damage_rate_weighted_by_a0_keys": ratio(pooled_train_damage, pooled_train_total),
            "matched_a0_transitions": matched_a0,
            "band_0_safe_fraction": ratio(total_a0["band_0_safe"], total_a0["band_0"]),
        },
        "interpretation_limits": [
            "The clock-corrected coverage is an offline reconstruction, not a new behavior result.",
            "Immediate oracle labels use static environment truth only after the fact; they do not measure counterfactual lifetime return.",
            "Multi-world conflict is exploratory and does not validate an invariance gate or a behavior benefit.",
        ],
    }
    payload = {
        "protocol": {
            "kind": "offline_read_only_error_attribution",
            "formal_summary_sha256": hashlib.sha256(Path(args.formal_summary).read_bytes()).hexdigest(),
            "checkpoint_sha256": hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
            "memory_lives": len(memory_paths),
        },
        "summary": summary,
        "per_veto_key": dict(sorted(per_key.items(), key=lambda item: -item[1]["vetoes"])),
        "per_life": per_life,
        "veto_events": [{**row, "key": key_text(row["key"])} for row in all_vetoes],
    }
    out.mkdir(parents=True)
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "diagnosis.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("\nTOP VETO KEYS")
    for key, row in list(sorted(per_key.items(), key=lambda item: -item[1]["vetoes"]))[:10]:
        print(key, json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
