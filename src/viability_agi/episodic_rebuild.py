"""Rebuild every derived episodic artifact from authoritative event logs only."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path

from .environment import Action, ActionType, Observation, ObservedEntity
from .episodic_journal import EpisodicJournal, SourceResolver
from .episodic_memory import EpisodicMemory
from .episodic_projector import PROJECTOR_VERSION, project_transition
from .episodic_types import (
    BodyKey,
    EpisodeKey,
    LifecycleState,
    Scope,
    SourceRef,
    config_from_dict,
)
from .event_log import JsonlEventLog


@dataclass(frozen=True)
class RebuildResult:
    canonical_state: dict[str, object]
    canonical_index: dict[str, object]
    source_coverage: float
    journal_heads: dict[str, str]
    projector_version: str


def _entity(payload: dict[str, object]) -> ObservedEntity:
    return ObservedEntity(**payload)


def _observation(payload: dict[str, object]) -> Observation:
    return Observation(
        position=tuple(payload["position"]),
        energy=payload["energy"],
        integrity=payload["integrity"],
        step=payload["step"],
        alive=payload["alive"],
        visible_resources=tuple(_entity(item) for item in payload["visible_resources"]),
        visible_hazards=tuple(_entity(item) for item in payload["visible_hazards"]),
    )


def _action(payload: dict[str, object]) -> Action:
    return Action(ActionType(payload["kind"]), payload.get("dx", 0.0), payload.get("dy", 0.0))


def rebuild_from_events(log_paths: dict[str, Path]) -> RebuildResult:
    if "memory" not in log_paths:
        raise ValueError("memory operation journal is required")
    memory_path = log_paths["memory"]
    episode_paths = {key: path for key, path in log_paths.items() if key != "memory"}

    journal_log = JsonlEventLog(memory_path)
    journal_records = journal_log.read()
    if not journal_records:
        raise ValueError("memory journal is empty")
    if not journal_log.verify():
        raise ValueError("memory journal hash chain is invalid")
    started = journal_records[0]
    if started["event_type"] != "memory_started":
        raise ValueError("memory journal must begin with memory_started")
    start_payload = started["payload"]
    projector_version = start_payload["projector_version"]
    if projector_version != PROJECTOR_VERSION:
        raise ValueError("projector version mismatch")
    arm_id = start_payload["arm_id"]
    life_id = start_payload["life_id"]
    config = config_from_dict(start_payload["config"])

    resolver = SourceResolver(episode_paths)
    journal = EpisodicJournal(
        memory_path,
        arm_id=arm_id,
        life_id=life_id,
        projector_version=projector_version,
    )
    memory = EpisodicMemory(
        arm_id=arm_id,
        life_id=life_id,
        config=config,
        resolver=resolver,
        journal=journal,
        record_operations=False,
    )

    raw_by_log = {
        source_log_id: {record["event_id"]: record for record in JsonlEventLog(path).read()}
        for source_log_id, path in episode_paths.items()
    }

    for record in journal_records[1:]:
        event_type = record["event_type"]
        payload = record["payload"]
        revision_before = memory.episodic_revision
        if payload["revision_before"] != revision_before:
            raise ValueError("memory revision_before mismatch")

        if event_type == "transition_observed":
            source = SourceRef(**payload["source"])
            source_record = resolver.resolve(source)
            previous_record = raw_by_log[source.source_log_id].get(source.source_event_id - 1)
            if previous_record is None:
                raise ValueError("previous observation source is missing")
            atom = project_transition(
                _observation(previous_record["payload"]["observation"]),
                _action(source_record["payload"]["action"]),
                _observation(source_record["payload"]["observation"]),
                source_record["payload"]["info"],
                source,
                Scope(payload["scope"]),
                BodyKey(**payload["body"]),
                config,
            )
            if atom is None or atom.atom_id != payload["atom_id"]:
                raise ValueError("reprojected atom does not match the journal")
            memory.ingest(atom, current_step_in_life=record["step"])
        elif event_type in {"shadow_recalled", "action_recalled"}:
            action_input = event_type == "action_recalled"
            if payload["used_for_action"] is not action_input:
                raise ValueError("recall event type and action-input marker disagree")
            recalled = memory.recall(
                EpisodeKey.from_dict(payload["query_key"]),
                world_seed=payload["world_seed"],
                scope=Scope(payload["scope"]),
                current_step_in_life=record["step"],
                used_for_action=action_input,
            )
            if [atom.atom_id for atom in recalled] != payload["memory_read_references"]:
                raise ValueError("recomputed recall references do not match the journal")
        elif event_type == "lifecycle_transition":
            memory.transition(
                payload["atom_id"],
                LifecycleState(payload["state"]),
                current_step_in_life=record["step"],
            )
        elif event_type == "world_started":
            pass
        else:
            raise ValueError(f"unsupported memory operation: {event_type}")

        if payload["revision_after"] != memory.episodic_revision:
            raise ValueError("memory revision_after mismatch")

    heads = {
        key: hashlib.sha256(path.read_bytes()).hexdigest()
        for key, path in log_paths.items()
    }
    return RebuildResult(
        canonical_state=memory.canonical_state(),
        canonical_index=memory.canonical_index(),
        source_coverage=1.0,
        journal_heads=heads,
        projector_version=projector_version,
    )
