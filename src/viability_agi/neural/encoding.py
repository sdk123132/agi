"""Observation encoding for the neural individual (docs/25 §1).

The tabular candidate read the world through hand-built state keys. The neural
individual reads it through a fixed-size vector: body state, the nearest
visible resources and hazards, and the step fraction. Nothing outside
``Observation`` is read — the encoding is part of the sensor boundary, and the
world model is trained to predict what this vector will become next.
"""

from __future__ import annotations

import math

from ..environment import Action, ActionType, Observation

RESOURCE_SLOTS = 8
HAZARD_SLOTS = 4

# One body block + resource blocks + hazard blocks + step fraction.
BODY_DIMS = 4
VEC_DIMS = BODY_DIMS + RESOURCE_SLOTS * 3 + HAZARD_SLOTS * 2 + 1
assert VEC_DIMS == 37

ACTION_DIMS = 6  # one-hot kind (4) + displacement (2); see action_vector

SENSOR_NORM = 4.0  # clean-world sensor radius; displacements are divided by this
MAX_ENERGY_NORM = 200.0
MAX_INTEGRITY_NORM = 100.0
WORLD_NORM = 50.0


def encode_observation(observation: Observation) -> list[float]:
    """A fixed-size sensor vector: nothing but what the body can sense."""
    values: list[float] = [
        observation.position[0] / WORLD_NORM,
        observation.position[1] / WORLD_NORM,
        observation.energy / MAX_ENERGY_NORM,
        observation.integrity / MAX_INTEGRITY_NORM,
    ]
    px, py = observation.position
    radius = SENSOR_NORM

    resources = sorted(
        observation.visible_resources,
        key=lambda e: (e.x - px) ** 2 + (e.y - py) ** 2,
    )[:RESOURCE_SLOTS]
    for entity in resources:
        values.extend((
            (entity.x - px) / radius,
            (entity.y - py) / radius,
            (entity.remaining_energy or 0.0) / MAX_ENERGY_NORM,
        ))
    values.extend([0.0] * (RESOURCE_SLOTS - len(resources)) * 3)

    hazards = sorted(
        observation.visible_hazards,
        key=lambda e: (e.x - px) ** 2 + (e.y - py) ** 2,
    )[:HAZARD_SLOTS]
    for entity in hazards:
        values.extend(((entity.x - px) / radius, (entity.y - py) / radius))
    values.extend([0.0] * (HAZARD_SLOTS - len(hazards)) * 2)

    values.append(float(observation.step % 300) / 300.0)
    return values


def action_vector(action: Action) -> list[float]:
    """One-hot kind + displacement, so the model sees what the body asked."""
    kind = [0.0, 0.0, 0.0, 0.0]
    kind[{ActionType.MOVE: 0, ActionType.FORAGE: 1, ActionType.REST: 2, ActionType.SENSE: 3}[action.kind]] = 1.0
    return kind + [action.dx / SENSOR_NORM, action.dy / SENSOR_NORM]


def action_set(max_move: float) -> tuple[Action, ...]:
    """Canonical action order (docs/25 §2.2). The tabular candidate shuffled
    its action slots per seed; the neural planner needs a fixed order so the
    model's action conditioning is stable across lives."""
    moves = tuple(
        Action.move(
            max_move * math.cos(2.0 * math.pi * index / 8),
            max_move * math.sin(2.0 * math.pi * index / 8),
        )
        for index in range(8)
    )
    return moves + (Action.forage(), Action.rest())
