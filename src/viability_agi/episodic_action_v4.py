"""Experimental v4: continuous-body contact geometry and action-aware damage keys.

The registered v3 projector remains untouched. V4 changes only DAMAGE atoms:
stationary actions have no movement sector, and the first distance band is the
body's own inclusive contact region rather than the coarse 0--2 geometry bin.
"""

from __future__ import annotations

import bisect
from dataclasses import replace
import math

from .environment import Action, ActionType, Observation, ObservedEntity
from .episodic_projector import _nearest, _sector_delta, project_transition
from .episodic_types import (
    BodyKey,
    EpisodeKey,
    EpisodicConfig,
    OutcomeType,
    RelationType,
    deterministic_atom_id,
)

PROJECTOR_VERSION_V4 = "episodic-projector-v4"


def distance_band_at_v4(
    position: tuple[float, float],
    entity: ObservedEntity,
    body: BodyKey,
    config: EpisodicConfig,
) -> int:
    """Band 0 is inclusive body contact; later bands retain the v3 outer bins."""
    distance = math.hypot(entity.x - position[0], entity.y - position[1])
    contact_radius = body.interaction_radius_band / 100.0
    if distance <= contact_radius:
        return 0
    return 1 + max(0, bisect.bisect_right(config.distance_band_edges, distance) - 1)


def damage_query_v4(
    previous: Observation,
    action: Action,
    hazard: ObservedEntity,
    body: BodyKey,
    config: EpisodicConfig,
) -> EpisodeKey:
    landing = previous.position
    sector = None
    if action.kind is ActionType.MOVE:
        landing = (previous.position[0] + action.dx, previous.position[1] + action.dy)
        sector = _sector_delta(previous, action, hazard)
    return EpisodeKey(
        relation=RelationType.DAMAGE,
        distance_band=distance_band_at_v4(landing, hazard, body, config),
        sector_delta=sector,
        body=body,
        outcome=OutcomeType.DAMAGED,
    )


def project_transition_v4(previous, action, current, info, source, scope, body, config):
    """Project through v3, then replace only the DAMAGE key with v4 semantics."""
    atom = project_transition(previous, action, current, info, source, scope, body, config)
    if atom is None:
        return None
    key = atom.key
    if key.relation is RelationType.DAMAGE:
        hazard = _nearest(previous, previous.visible_hazards)
        assert hazard is not None
        key = replace(
            key,
            distance_band=distance_band_at_v4(current.position, hazard, body, config),
            sector_delta=_sector_delta(previous, action, hazard) if action.kind is ActionType.MOVE else None,
        )
    return replace(
        atom,
        atom_id=deterministic_atom_id(source, key),
        key=key,
        projector_version=PROJECTOR_VERSION_V4,
    )

