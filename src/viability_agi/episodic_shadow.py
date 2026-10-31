"""Read-only observer that projects completed episode events into shadow memory."""

from __future__ import annotations

from typing import Callable

from .environment import Action, Observation
from .episodic_journal import EpisodicJournal
from .episodic_memory import EpisodicMemory
from .episodic_projector import PROJECTOR_VERSION, project_transition
from .episodic_types import BodyKey, Scope, SourceRef, config_to_dict
from .event_log import EventRecord


class EpisodicShadowObserver:
    def __init__(
        self,
        *,
        memory: EpisodicMemory,
        journal: EpisodicJournal,
        source_log_id: str,
        body_key_for: Callable[[object], BodyKey],
        scope: Scope = Scope.WORLD,
        transition_projector=project_transition,
        projector_version: str = PROJECTOR_VERSION,
    ):
        self.memory = memory
        self.scope = scope
        self.journal = journal
        self.source_log_id = source_log_id
        self.body_key_for = body_key_for
        self.transition_projector = transition_projector
        self.projector_version = projector_version
        self._started = False
        self._world_seed: int | None = None
        self._life_step = 0
        self._segment_index = -1

    def on_reset(
        self,
        *,
        controller: object,
        observation: Observation,
        world_seed: int,
        segment_index: int,
        step_in_life: int,
        source_record: EventRecord,
    ) -> None:
        self._segment_index += 1
        if not self._started:
            self.journal.append(
                "memory_started",
                self._life_step,
                {
                    "arm_id": self.memory.arm_id,
                    "life_id": self.memory.life_id,
                    "projector_version": self.projector_version,
                    "config": config_to_dict(self.memory.config),
                },
                self.memory.episodic_revision,
                self.memory.episodic_revision,
            )
            self._started = True
        self._world_seed = world_seed
        self.journal.append(
            "world_started",
            self._life_step,
            {
                "world_seed": world_seed,
                "segment_index": self._segment_index,
                "source_event_id": source_record.event_id,
                "source_record_hash": source_record.record_hash,
            },
            self.memory.episodic_revision,
            self.memory.episodic_revision,
        )

    def on_step(
        self,
        *,
        controller: object,
        previous: Observation,
        action: Action,
        current: Observation,
        info: dict[str, object],
        source_record: EventRecord,
        segment_index: int,
        step_in_life: int,
    ) -> None:
        if self._world_seed is None:
            raise RuntimeError("shadow step observed before a world reset")
        self._life_step += 1
        self.memory.resolver.accept(self.source_log_id, source_record)
        source = SourceRef(
            arm_id=self.memory.arm_id,
            life_id=self.memory.life_id,
            segment_index=self._segment_index,
            step=current.step,
            step_in_life=self._life_step,
            world_seed=self._world_seed,
            source_log_id=self.source_log_id,
            source_event_id=source_record.event_id,
            source_record_hash=source_record.record_hash,
        )
        atom = self.transition_projector(
            previous,
            action,
            current,
            info,
            source,
            self.scope,
            self.body_key_for(controller),
            self.memory.config,
        )
        if atom is None:
            return
        self.memory.ingest(atom, current_step_in_life=self._life_step)
        self.memory.recall(
            atom.key,
            world_seed=self._world_seed,
            scope=self.scope,
            current_step_in_life=self._life_step,
        )
