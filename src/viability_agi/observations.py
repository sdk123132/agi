"""Alternative observation encoders, evaluated against the aliasing diagnosis.

``docs/14`` §9 shows the current abstraction degrades under ``p_vision``: state
count halves, the mean alias factor rises from 5.13 to 8.80, and the "direction
to the nearest resource" flips on 47.9% of stationary steps because sensor noise
lands directly in a 45-degree bucket boundary.

These encoders are candidates for the fix. They are pure functions of an
observation, so they can be measured without training anything:

* ``baseline``  — the registered encoder (8 sectors, 3 distance bands, 5 energy
  buckets, 3 integrity buckets, hazard sector and threat flag);
* ``coarse``    — fewer, wider categories: 4 sectors, 2 distance bands, visible
  resource count. Coarseness buys invariance at the cost of resolution;
* ``early``     — the baseline's categories but with distance bands pushed away
  from the interaction radius, so noise near a decision boundary cannot move a
  resource across the bucket that decides "can I eat this";
* ``deadzone``  — baseline plus a "nothing is close" collapse: anything farther
  than the sensor midpoint is one category regardless of sector, because a
  direction that cannot be acted on this step is not worth keying.

The point is not to pick the encoder with the prettiest number: a state space
that is too coarse makes every strategy look identical. The comparison therefore
reports both the alias factor (stability) and the number of distinct states
(resolution), per condition.
"""

from __future__ import annotations

import math

from .environment import EnvironmentConfig, Observation, ObservedEntity

BASELINE_SECTORS = 8
ENERGY_BUCKETS = 5
INTEGRITY_BUCKETS = 3


def _nearest(
    entities: tuple[ObservedEntity, ...], origin: tuple[float, float]
) -> tuple[ObservedEntity, float] | None:
    if not entities:
        return None
    return min(
        (
            (entity, math.hypot(entity.x - origin[0], entity.y - origin[1]))
            for entity in entities
        ),
        key=lambda item: item[1],
    )


def _sector(origin: tuple[float, float], point: tuple[float, float], count: int) -> int:
    angle = math.atan2(point[1] - origin[1], point[0] - origin[0])
    return int(round(angle / (2.0 * math.pi / count))) % count


def encode_baseline(observation: Observation, config: EnvironmentConfig) -> tuple:
    from .rl_agent import encode_state

    return encode_state(
        observation,
        config.max_energy,
        config.interaction_radius,
        config.sensor_radius,
        config.interaction_radius + config.max_move_distance,
        max_integrity=config.max_integrity,
    )


def encode_coarse(observation: Observation, config: EnvironmentConfig) -> tuple:
    energy = min(
        ENERGY_BUCKETS - 1,
        int(observation.energy / (config.max_energy / ENERGY_BUCKETS)),
    )
    integrity = min(
        INTEGRITY_BUCKETS - 1,
        int(observation.integrity / (config.max_integrity / INTEGRITY_BUCKETS)),
    )
    resource = _nearest(observation.visible_resources, observation.position)
    if resource is None:
        food = 0
    else:
        entity, distance = resource
        near = int(distance <= config.interaction_radius + config.max_move_distance)
        food = 1 + _sector(observation.position, (entity.x, entity.y), 4) * 2 + near
    hazard = _nearest(observation.visible_hazards, observation.position)
    threatens = 0 if hazard is None else int(
        hazard[1] <= config.interaction_radius + config.max_move_distance
    )
    visible = min(3, len(observation.visible_resources))
    return (energy, integrity, food, threatens, visible)


def encode_early(observation: Observation, config: EnvironmentConfig) -> tuple:
    """Baseline, but the band boundaries are moved off the action-relevant radii.

    A resource is only actionable inside ``interaction_radius``, and one step
    moves ``max_move_distance``. Putting a bucket boundary exactly at
    ``interaction_radius`` means sensor noise decides whether the agent thinks
    it can eat; pushing the boundary half a step out makes that decision stable.
    """
    energy = min(
        ENERGY_BUCKETS - 1,
        int(observation.energy / (config.max_energy / ENERGY_BUCKETS)),
    )
    integrity = min(
        INTEGRITY_BUCKETS - 1,
        int(observation.integrity / (config.max_integrity / INTEGRITY_BUCKETS)),
    )
    reach = config.interaction_radius
    near_edge = reach + 0.5 * config.max_move_distance
    far_edge = 0.5 * config.sensor_radius + 0.5 * config.max_move_distance

    resource = _nearest(observation.visible_resources, observation.position)
    if resource is None:
        food = None
    else:
        entity, distance = resource
        band = 0 if distance <= near_edge else (1 if distance <= far_edge else 2)
        food = (1 + _sector(observation.position, (entity.x, entity.y), BASELINE_SECTORS) * 3 + band)

    hazard = _nearest(observation.visible_hazards, observation.position)
    if hazard is None:
        hazard_code, threatens = None, 0
    else:
        entity, distance = hazard
        hazard_code = 1 + _sector(observation.position, (entity.x, entity.y), BASELINE_SECTORS)
        threatens = int(distance <= near_edge)

    return (
        energy,
        integrity,
        -1 if food is None else food,
        -1 if hazard_code is None else hazard_code,
        threatens,
    )


def encode_deadzone(observation: Observation, config: EnvironmentConfig) -> tuple:
    """Baseline, but a resource too far to matter in one step loses its sector."""
    energy = min(
        ENERGY_BUCKETS - 1,
        int(observation.energy / (config.max_energy / ENERGY_BUCKETS)),
    )
    integrity = min(
        INTEGRITY_BUCKETS - 1,
        int(observation.integrity / (config.max_integrity / INTEGRITY_BUCKETS)),
    )
    actionable = config.interaction_radius + config.max_move_distance
    far_edge = 0.5 * config.sensor_radius

    resource = _nearest(observation.visible_resources, observation.position)
    if resource is None:
        food = 0
    else:
        entity, distance = resource
        if distance > far_edge:
            food = 1  # visible, direction not worth keying
        else:
            band = 0 if distance <= actionable else 1
            food = 2 + _sector(
                observation.position, (entity.x, entity.y), BASELINE_SECTORS
            ) * 2 + band

    hazard = _nearest(observation.visible_hazards, observation.position)
    threatens = 0 if hazard is None else int(hazard[1] <= actionable)
    count = min(3, len(observation.visible_resources))
    return (energy, integrity, food, threatens, count)


ENCODERS = {
    "baseline": encode_baseline,
    "coarse": encode_coarse,
    "early": encode_early,
    "deadzone": encode_deadzone,
}


def get_encoder(name: str):
    if name not in ENCODERS:
        raise ValueError(f"unknown encoder: {name} (have {sorted(ENCODERS)})")
    return ENCODERS[name]
