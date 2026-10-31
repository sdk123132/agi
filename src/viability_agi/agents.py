"""Phase-0 hand-coded controllers: no learning, only observation-driven reactions."""

from __future__ import annotations

import math
import random
from typing import Protocol

from .environment import Action, EnvironmentConfig, Observation, ObservedEntity

_EPS = 1e-9


class Controller(Protocol):
    """Anything that can choose an action from the agent's own observation."""

    name: str

    def act(self, observation: Observation) -> Action: ...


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


class RandomController:
    """Uninformed floor baseline: uniform over the four action kinds.

    It fixes the "is any of this better than chance" floor. It does not use the
    observation at all, which is exactly its role.
    """

    name = "random"
    version = "0.1"

    def __init__(self, seed: int = 0, max_move: float = 1.0):
        self._seed = seed
        self._max_move = max_move
        self._rng = random.Random(seed)

    def reset(self) -> None:
        self._rng = random.Random(self._seed)

    def act(self, observation: Observation) -> Action:
        roll = self._rng.randrange(4)
        if roll == 0:
            return Action.sense()
        if roll == 1:
            return Action.forage()
        if roll == 2:
            return Action.rest()
        angle = self._rng.uniform(0.0, 2.0 * math.pi)
        radius = self._rng.uniform(0.5, 1.0) * self._max_move
        return Action.move(radius * math.cos(angle), radius * math.sin(angle))


class ReflexController:
    """No-learning homeostasis reflex controller (baseline A).

    Reactions, in priority order:

    1. a visible hazard close enough to damage the body on the next step is
       fled from (integrity never regenerates, so it outranks food);
    2. a visible resource is pursued and foraged on contact;
    3. otherwise scan the world with the current search heading.

    There is no "rest to wait" rule. Resting pays the passive cost and recovers
    nothing in this world, so a memoryless controller has nothing to wait for:
    resting converts a possible death into a certain one while collecting a
    survival step each turn.

    Seeking food whenever it is visible is not planning: moving toward food
    costs exactly what wandering costs, so ignoring visible food would only
    waste energy. The only internal state is the search heading plus the
    previous intended step, used to notice that a wall blocked the last move.
    Nothing is learned or updated from outcomes: this is the "is a simple
    self-maintenance mechanism enough" control.
    """

    name = "reflex"
    version = "0.2"

    def __init__(self, max_move: float, interaction_radius: float):
        self._max_move = max_move
        self._forage_radius = interaction_radius
        self._flee_radius = interaction_radius + max_move
        self.reset()

    def reset(self) -> None:
        self._heading = (1.0, 0.0)
        self._previous_position: tuple[float, float] | None = None
        self._intended_step = 0.0
        self._blocked = False

    def act(self, observation: Observation) -> Action:
        self._update_blocked(observation)
        hazard = _nearest(observation.visible_hazards, observation.position)
        if hazard is not None and hazard[1] <= self._flee_radius:
            return self._move_away(observation.position, (hazard[0].x, hazard[0].y))
        resource = _nearest(observation.visible_resources, observation.position)
        if resource is not None:
            if resource[1] <= self._forage_radius:
                return self._non_moving(Action.forage())
            return self._move_towards(
                observation.position, (resource[0].x, resource[0].y)
            )
        return self._wander()

    def _non_moving(self, action: Action) -> Action:
        """Actions that do not move must not look like a blocked move.

        ``_intended_step`` is read next turn to decide whether a wall blocked
        us; leaving a stale value there made every forage look like a collision
        and rotated the search heading 90 degrees for no reason.
        """
        self._intended_step = 0.0
        return action

    def _update_blocked(self, observation: Observation) -> None:
        if self._previous_position is not None and self._intended_step > 0:
            moved = math.hypot(
                observation.position[0] - self._previous_position[0],
                observation.position[1] - self._previous_position[1],
            )
            self._blocked = moved < 0.5 * self._intended_step
        else:
            self._blocked = False
        self._previous_position = observation.position

    def _move_towards(
        self, origin: tuple[float, float], target: tuple[float, float]
    ) -> Action:
        dx, dy = target[0] - origin[0], target[1] - origin[1]
        distance = math.hypot(dx, dy)
        if distance < _EPS:
            return self._wander()
        ux, uy = dx / distance, dy / distance
        step = min(self._max_move, distance)
        self._heading = (ux, uy)
        self._intended_step = step
        return Action.move(ux * step, uy * step)

    def _move_away(
        self, origin: tuple[float, float], threat: tuple[float, float]
    ) -> Action:
        dx, dy = origin[0] - threat[0], origin[1] - threat[1]
        distance = math.hypot(dx, dy)
        ux, uy = (self._heading if distance < _EPS else (dx / distance, dy / distance))
        if self._blocked:
            ux, uy = -uy, ux
        self._heading = (ux, uy)
        self._intended_step = self._max_move
        return Action.move(ux * self._max_move, uy * self._max_move)

    def _wander(self) -> Action:
        if self._blocked:
            self._heading = (-self._heading[1], self._heading[0])
        self._intended_step = self._max_move
        return Action.move(self._heading[0] * self._max_move, self._heading[1] * self._max_move)


class RestController:
    """Do-nothing floor: never move, never forage, never sense.

    Its purpose is to be the honest lower bound of "survival without effort".
    In the frozen energy economy resting costs the passive rate only, so it
    survives 50 steps for free. Any learning baseline that scores below this
    is worse than doing nothing.
    """

    name = "rest"
    version = "0.1"

    def reset(self) -> None:
        return None

    def act(self, observation: Observation) -> Action:
        return Action.rest()


def build_controller(name: str, config: EnvironmentConfig, seed: int = 0) -> Controller:
    if name == "random":
        return RandomController(seed=seed, max_move=config.max_move_distance)
    if name == "rest":
        return RestController()
    if name == "reflex":
        return ReflexController(
            max_move=config.max_move_distance,
            interaction_radius=config.interaction_radius,
        )
    raise ValueError(f"unknown controller: {name}")
