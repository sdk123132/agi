"""The innate taxis reflex, shared by collection and evaluation.

A stateless homeostatic behavior: move toward the nearest visible resource,
forage when on one, rest while replete, wander otherwise. It is the neural
individual's *instinct* — the zero-learning behavior that bootstraps its
experience (collection) and the floor its learned planner must beat
(evaluation). Encoded purely from the sensor vector; nothing outside
``Observation`` is read.
"""

from __future__ import annotations

import math

import numpy as np

FORAGE_INDEX = 8
REST_INDEX = 9


def sector_for(dx: float, dy: float) -> int:
    """The 8-sector move direction closest to a (dx, dy) displacement."""
    best, best_dot = 0, -2.0
    for sector in range(8):
        angle = 2.0 * math.pi * sector / 8.0
        dot = dx * math.cos(angle) + dy * math.sin(angle)
        if dot > best_dot:
            best, best_dot = sector, dot
    return best


def reflex_action(vec: np.ndarray) -> int:
    energy = vec[2]
    for slot in range(8):
        base = 4 + slot * 3
        dx, dy, remaining = vec[base], vec[base + 1], vec[base + 2]
        if remaining <= 0.0:
            break  # slots are distance-sorted; an empty slot ends the run
        if abs(dx) < 0.12 and abs(dy) < 0.12:
            return FORAGE_INDEX
        return sector_for(dx, dy)
    if energy > 0.75:
        return REST_INDEX
    return int(vec[36] * 300) % 8  # wander deterministically by step parity
