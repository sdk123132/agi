"""Minimal action-time use of coordinate-free episodic damage evidence."""

from __future__ import annotations

from dataclasses import dataclass, replace

from .environment import Action, Observation, ObservedEntity
from .episodic_memory import EpisodicMemory
from .episodic_projector import _distance_band_at, _nearest, _sector_delta
from .episodic_types import BodyKey, EpisodeKey, EpisodicConfig, OutcomeType, RelationType, Scope


def damage_query(
    previous: Observation,
    action: Action,
    hazard: ObservedEntity,
    body: BodyKey,
    config: EpisodicConfig,
) -> EpisodeKey:
    landing = (previous.position[0] + action.dx, previous.position[1] + action.dy)
    return EpisodeKey(
        relation=RelationType.DAMAGE,
        distance_band=_distance_band_at(landing, hazard, config),
        sector_delta=_sector_delta(previous, action, hazard),
        body=body,
        outcome=OutcomeType.DAMAGED,
    )


@dataclass(frozen=True)
class ActionDecision:
    query_key: EpisodeKey
    action_index: int
    memory_read_references: tuple[str, ...]
    vetoed: bool
    allowed_before: tuple[int, ...]
    safe_memory_read_references: tuple[str, ...]
    damage_support: int
    safe_support: int


class EpisodicActionMemory:
    """Veto a repeated relative-geometry action only when an alternative remains."""

    def __init__(
        self,
        memory: EpisodicMemory,
        *,
        world_seed: int,
        body_key: BodyKey,
        scope: Scope = Scope.WORLD,
        counterevidence: bool = False,
        min_damage_support: int = 1,
        life_step_offset: int = 0,
        query_factory=damage_query,
    ):
        if min_damage_support < 1:
            raise ValueError("min_damage_support must be positive")
        if life_step_offset < 0:
            raise ValueError("life_step_offset must be non-negative")
        self.memory = memory
        self.world_seed = world_seed
        self.body_key = body_key
        self.scope = scope
        self.counterevidence = counterevidence
        self.min_damage_support = min_damage_support
        self.life_step_offset = life_step_offset
        self.query_factory = query_factory
        self._decision_events: list[ActionDecision] = []

    @property
    def decision_events(self) -> tuple[ActionDecision, ...]:
        return tuple(self._decision_events)

    def filter_actions(
        self,
        observation: Observation,
        actions: tuple[Action, ...],
        allowed: list[int],
        current_step_in_life: int,
    ) -> list[int]:
        hazard = _nearest(observation, observation.visible_hazards)
        if hazard is None or not allowed:
            return list(allowed)
        filtered = []
        for index in allowed:
            query = self.query_factory(observation, actions[index], hazard, self.body_key, self.memory.config)
            recalled = self.memory.recall(
                query,
                world_seed=self.world_seed,
                scope=self.scope,
                current_step_in_life=self.life_step_offset + current_step_in_life,
                used_for_action=True,
            )
            safe_recalled = []
            if self.counterevidence:
                safe_recalled = self.memory.recall(
                    replace(query, outcome=OutcomeType.NO_EFFECT),
                    world_seed=self.world_seed,
                    scope=self.scope,
                    current_step_in_life=self.life_step_offset + current_step_in_life,
                    used_for_action=True,
                )
            damage_support = len(recalled)
            safe_support = len(safe_recalled)
            vetoed = bool(recalled)
            if self.counterevidence:
                vetoed = damage_support >= self.min_damage_support and damage_support > safe_support
            self._decision_events.append(ActionDecision(
                query_key=query,
                action_index=index,
                memory_read_references=tuple(atom.atom_id for atom in recalled),
                vetoed=vetoed,
                allowed_before=tuple(allowed),
                safe_memory_read_references=tuple(atom.atom_id for atom in safe_recalled),
                damage_support=damage_support,
                safe_support=safe_support,
            ))
            if not vetoed:
                filtered.append(index)
        return filtered or list(allowed)
