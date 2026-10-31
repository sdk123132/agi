"""Minimal deterministic, partially observable viability environment."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
import random
from typing import Any


@dataclass(frozen=True)
class Resource:
    entity_id: str
    x: float
    y: float
    energy: float


@dataclass(frozen=True)
class Hazard:
    entity_id: str
    x: float
    y: float


class ActionType(Enum):
    MOVE = "move"
    FORAGE = "forage"
    REST = "rest"
    SENSE = "sense"


@dataclass(frozen=True)
class Action:
    kind: ActionType
    dx: float = 0.0
    dy: float = 0.0

    def __post_init__(self) -> None:
        if not math.isfinite(self.dx) or not math.isfinite(self.dy):
            raise ValueError("action displacement must be finite")

    @staticmethod
    def move(dx: float, dy: float) -> "Action":
        return Action(ActionType.MOVE, dx, dy)

    @staticmethod
    def forage() -> "Action":
        return Action(ActionType.FORAGE)

    @staticmethod
    def rest() -> "Action":
        return Action(ActionType.REST)

    @staticmethod
    def sense() -> "Action":
        return Action(ActionType.SENSE)

    def to_dict(self) -> dict[str, float | str]:
        return {"kind": self.kind.value, "dx": self.dx, "dy": self.dy}


@dataclass(frozen=True)
class EnvironmentConfig:
    width: float
    height: float
    initial_position: tuple[float, float]
    initial_energy: float
    max_energy: float
    initial_integrity: float
    max_integrity: float
    passive_energy_cost: float
    move_energy_cost: float
    rest_energy_gain: float
    forage_energy_gain: float
    hazard_damage: float
    interaction_radius: float
    sensor_radius: float
    sensor_noise_std: float
    max_move_distance: float
    resources: tuple[Resource, ...]
    hazards: tuple[Hazard, ...]
    seed: int

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError("environment dimensions must be positive")
        if not 0 <= self.initial_energy <= self.max_energy:
            raise ValueError("initial energy must be within survival bounds")
        if not 0 <= self.initial_integrity <= self.max_integrity:
            raise ValueError("initial integrity must be within survival bounds")
        if self.max_energy <= 0 or self.max_integrity <= 0:
            raise ValueError("maximum internal states must be positive")
        if self.sensor_radius < 0 or self.interaction_radius < 0:
            raise ValueError("sensing and interaction radii must be non-negative")
        if self.sensor_noise_std < 0 or self.max_move_distance < 0:
            raise ValueError("noise and movement limits must be non-negative")
        for value in (
            self.passive_energy_cost,
            self.move_energy_cost,
            self.rest_energy_gain,
            self.forage_energy_gain,
            self.hazard_damage,
        ):
            if value < 0:
                raise ValueError("energy and damage rates must be non-negative")


@dataclass(frozen=True)
class ObservedEntity:
    entity_id: str
    kind: str
    x: float
    y: float
    remaining_energy: float | None = None


@dataclass(frozen=True)
class Observation:
    position: tuple[float, float]
    energy: float
    integrity: float
    step: int
    alive: bool
    visible_resources: tuple[ObservedEntity, ...]
    visible_hazards: tuple[ObservedEntity, ...]


@dataclass(frozen=True)
class AgentState:
    x: float
    y: float
    energy: float
    integrity: float
    step: int
    alive: bool


@dataclass(frozen=True)
class StepResult:
    observation: Observation
    done: bool
    info: dict[str, Any]


class ViabilityEnv:
    def __init__(self, config: EnvironmentConfig):
        self.config = config
        self._state: AgentState | None = None
        self._remaining: dict[str, float] = {}

    def reset(self) -> Observation:
        self._remaining = {
            resource.entity_id: resource.energy for resource in self.config.resources
        }
        self._state = AgentState(
            x=self.config.initial_position[0],
            y=self.config.initial_position[1],
            energy=self.config.initial_energy,
            integrity=self.config.initial_integrity,
            step=0,
            alive=self.config.initial_energy > 0 and self.config.initial_integrity > 0,
        )
        return self._observe()

    def step(self, action: Action) -> StepResult:
        state = self._require_live_state()
        energy = max(0.0, state.energy - self.config.passive_energy_cost)
        x, y, integrity = state.x, state.y, state.integrity
        info: dict[str, Any] = {
            "action": action.kind.value,
            "consumed_resource_id": None,
            "energy_gained": 0.0,
        }

        if action.kind is ActionType.MOVE:
            x, y = self._move(x, y, action.dx, action.dy)
            energy -= self.config.move_energy_cost
        elif action.kind is ActionType.REST:
            energy = min(self.config.max_energy, energy + self.config.rest_energy_gain)
        elif action.kind is ActionType.FORAGE:
            energy, info = self._forage(x, y, energy, info)
        elif action.kind is ActionType.SENSE:
            pass
        else:
            raise ValueError(f"unsupported action: {action.kind}")

        for hazard in self.config.hazards:
            if self._distance(x, y, hazard.x, hazard.y) <= self.config.interaction_radius:
                integrity -= self.config.hazard_damage

        energy = min(self.config.max_energy, max(0.0, energy))
        integrity = min(self.config.max_integrity, max(0.0, integrity))
        alive = energy > 0 and integrity > 0
        self._state = AgentState(x, y, energy, integrity, state.step + 1, alive)
        observation = self._observe()
        return StepResult(observation, not alive, info)

    def resource_remaining(self, entity_id: str) -> float:
        return self._remaining[entity_id]

    def _require_live_state(self) -> AgentState:
        if self._state is None:
            raise RuntimeError("environment must be reset before stepping")
        if not self._state.alive:
            raise RuntimeError("cannot step a dead agent")
        return self._state

    def _move(self, x: float, y: float, dx: float, dy: float) -> tuple[float, float]:
        distance = math.hypot(dx, dy)
        if distance > self.config.max_move_distance and distance > 0:
            scale = self.config.max_move_distance / distance
            dx, dy = dx * scale, dy * scale
        return (
            min(self.config.width, max(0.0, x + dx)),
            min(self.config.height, max(0.0, y + dy)),
        )

    def _forage(
        self, x: float, y: float, energy: float, info: dict[str, Any]
    ) -> tuple[float, dict[str, Any]]:
        candidates = [
            resource
            for resource in self.config.resources
            if self._remaining[resource.entity_id] > 0
            and self._distance(x, y, resource.x, resource.y)
            <= self.config.interaction_radius
        ]
        if not candidates:
            return energy, info
        resource = min(
            candidates,
            key=lambda item: self._distance(x, y, item.x, item.y),
        )
        gained = min(
            self.config.forage_energy_gain,
            self._remaining[resource.entity_id],
            self.config.max_energy - energy,
        )
        gained = max(0.0, gained)
        if gained > 0.0:
            # Only a forage that actually moved energy counts as a consumed
            # resource. Reporting an id for a zero-gain attempt made the metric
            # count "I stood at full energy and pressed forage" as resource use.
            self._remaining[resource.entity_id] -= gained
            info["consumed_resource_id"] = resource.entity_id
            info["energy_gained"] = gained
        return energy + gained, info

    def _observe(self) -> Observation:
        if self._state is None:
            raise RuntimeError("environment must be reset before observation")
        state = self._state
        resources = tuple(
            self._observed_entity(
                resource.entity_id,
                "resource",
                resource.x,
                resource.y,
                self._remaining[resource.entity_id],
            )
            for resource in self.config.resources
            if self._remaining[resource.entity_id] > 0
            and self._distance(state.x, state.y, resource.x, resource.y)
            <= self.config.sensor_radius
        )
        hazards = tuple(
            self._observed_entity(hazard.entity_id, "hazard", hazard.x, hazard.y)
            for hazard in self.config.hazards
            if self._distance(state.x, state.y, hazard.x, hazard.y)
            <= self.config.sensor_radius
        )
        return Observation(
            position=(state.x, state.y),
            energy=state.energy,
            integrity=state.integrity,
            step=state.step,
            alive=state.alive,
            visible_resources=resources,
            visible_hazards=hazards,
        )

    def _observed_entity(
        self,
        entity_id: str,
        kind: str,
        x: float,
        y: float,
        remaining_energy: float | None = None,
    ) -> ObservedEntity:
        if self.config.sensor_noise_std:
            # Noise is derived from (seed, entity, step) instead of drawn from one
            # shared stream. A shared stream advances once per visible entity, so
            # two controllers that see different numbers of entities get different
            # noise for the same physical situation, which breaks the "same
            # observation for the same state" fairness requirement.
            rng = random.Random(f"{self.config.seed}:{entity_id}:{self._state.step}")
            x += rng.gauss(0.0, self.config.sensor_noise_std)
            y += rng.gauss(0.0, self.config.sensor_noise_std)
        return ObservedEntity(entity_id, kind, x, y, remaining_energy)

    @staticmethod
    def _distance(x1: float, y1: float, x2: float, y2: float) -> float:
        return math.hypot(x2 - x1, y2 - y1)
