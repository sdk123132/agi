"""Project visible transitions into deterministic, coordinate-free atoms."""

from __future__ import annotations

import bisect
import math

from .environment import Action, ActionType, Observation, ObservedEntity
from .episodic_types import (
    BodyKey,
    EpisodicAtom,
    EpisodicConfig,
    EpisodeKey,
    LifecycleState,
    OutcomeType,
    RelationType,
    Scope,
    SourceRef,
    deterministic_atom_id,
)

PROJECTOR_VERSION = "episodic-projector-v3"


def _nearest(previous: Observation, entities: tuple[ObservedEntity, ...]) -> ObservedEntity | None:
    if not entities:
        return None
    px, py = previous.position
    return min(entities, key=lambda entity: (math.hypot(entity.x - px, entity.y - py), entity.entity_id))


def _distance_band_at(position: tuple[float, float], entity: ObservedEntity, config: EpisodicConfig) -> int:
    px, py = position
    distance = math.hypot(entity.x - px, entity.y - py)
    return max(0, bisect.bisect_right(config.distance_band_edges, distance) - 1)


def _distance_band(previous: Observation, entity: ObservedEntity, config: EpisodicConfig) -> int:
    return _distance_band_at(previous.position, entity, config)


def _sector_delta(previous: Observation, action: Action, entity: ObservedEntity) -> int:
    px, py = previous.position
    dx, dy = entity.x - px, entity.y - py
    if action.kind is ActionType.MOVE and math.hypot(action.dx, action.dy) > 0.0:
        entity_bearing = math.atan2(dy, dx)
        action_bearing = math.atan2(action.dy, action.dx)
        difference = (entity_bearing - action_bearing + math.pi) % (2.0 * math.pi) - math.pi
    else:
        difference = 0.0
    sector = int(math.floor((difference + math.pi / 8.0) / (math.pi / 4.0)))
    return ((sector + 4) % 8) - 4


def project_transition(
    previous: Observation,
    action: Action,
    current: Observation,
    info: dict[str, object],
    source: SourceRef,
    scope: Scope,
    body: BodyKey,
    config: EpisodicConfig,
) -> EpisodicAtom | None:
    relation: RelationType
    outcome: OutcomeType
    entity: ObservedEntity | None

    if previous.visible_hazards:
        relation = RelationType.DAMAGE
        outcome = OutcomeType.DAMAGED if current.integrity < previous.integrity else OutcomeType.NO_EFFECT
        entity = _nearest(previous, previous.visible_hazards)
    elif action.kind is ActionType.FORAGE:
        entity_id = info.get("consumed_resource_id")
        visible_ids = {entity.entity_id for entity in previous.visible_resources}
        if entity_id is not None and entity_id not in visible_ids:
            raise ValueError(f"consumed entity {entity_id!r} was not visible")
        entity = next((item for item in previous.visible_resources if item.entity_id == entity_id), None)
        if entity is None:
            entity = _nearest(previous, previous.visible_resources)
        if entity is None:
            return None
        relation = RelationType.FORAGE
        outcome = OutcomeType.ATE if entity_id is not None else OutcomeType.NO_EFFECT
    elif action.kind is ActionType.MOVE:
        entity = _nearest(previous, previous.visible_resources + previous.visible_hazards)
        if entity is None:
            return None
        relation = RelationType.MOVE
        moved = math.dist(previous.position, current.position) > 0.0
        outcome = OutcomeType.MOVED if moved else OutcomeType.BLOCKED
    else:
        return None

    distance_position = current.position if relation is RelationType.DAMAGE else previous.position
    key = EpisodeKey(
        relation=relation,
        distance_band=_distance_band_at(distance_position, entity, config),
        sector_delta=_sector_delta(previous, action, entity),
        body=body,
        outcome=outcome,
    )
    ttl = config.ttl_steps[relation]
    return EpisodicAtom(
        atom_id=deterministic_atom_id(source, key),
        source=source,
        scope=scope,
        key=key,
        valid_from=source.step_in_life,
        valid_to=None if ttl is None else source.step_in_life + ttl,
        memory_revision=0,
        projector_version=PROJECTOR_VERSION,
        lifecycle=LifecycleState.ACTIVE,
        base_importance=1.0,
    )
