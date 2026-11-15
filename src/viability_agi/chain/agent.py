"""An agent whose decisions are chain derivations, and whose predictions are logged.

``last_prediction`` is picked up by ``episode.run_episode`` and written into the step
event, so the hash chain records what the agent *thought* would happen next to what
*did* happen. That is the whole point: the process is readable after the fact, step by
step, without trusting the agent's own summary.

Two modes, both explicit:
    probe — deliberately take varied actions to test claims (this is the do-operator
            doing work: intervening rather than observing)
    chain — derive consequences along the chain and refuse actions predicted to kill
"""

from __future__ import annotations

import math
import random
from typing import Any

from ..environment import Action, ActionType, Observation
from .chain import CausalChain
from .learn import ChainLearner

ACTION_ORDER = (ActionType.FORAGE, ActionType.MOVE, ActionType.REST, ActionType.SENSE)


class ChainAgent:
    name = "chain"
    version = "0.3"

    def __init__(
        self,
        learner: ChainLearner,
        mode: str = "probe",
        seed: int = 0,
        horizon: int = 3,
        max_move: float = 1.0,
    ) -> None:
        if mode not in ("probe", "chain"):
            raise ValueError("mode must be probe or chain")
        self.learner = learner
        self.chain: CausalChain = learner.chain
        self.mode = mode
        self.horizon = horizon
        self.max_move = max_move
        self._seed = seed
        self._rng = random.Random(seed)
        self._tick = 0
        self.last_prediction: dict[str, Any] | None = None
        self.last_derivation: str | None = None

    def reset(self) -> None:
        self._rng = random.Random(self._seed)
        self._tick = 0
        self.last_prediction = None
        self.last_derivation = None
        self.chain = self.learner.chain

    # -- acting ----------------------------------------------------------
    def act(self, observation: Observation) -> Action:
        self.chain = self.learner.chain
        self._tick += 1
        if self.mode == "probe":
            kind = ACTION_ORDER[self._tick % len(ACTION_ORDER)]
            self._record_prediction(observation, kind)
            return self._realise(kind, observation)
        kind = self._choose_by_derivation(observation)
        self._record_prediction(observation, kind)
        return self._realise(kind, observation)

    def _choose_by_derivation(self, observation: Observation) -> ActionType:
        best_kind, best_energy = None, -math.inf
        unknown: list[ActionType] = []
        for kind in ACTION_ORDER:
            derivation = self.chain.do(observation, [kind] * self.horizon)
            if not derivation.fully_known:
                unknown.append(kind)
                continue
            if not derivation.survives:
                continue
            if derivation.final_energy > best_energy:
                best_kind, best_energy = kind, derivation.final_energy
                self.last_derivation = derivation.show()
        if best_kind is not None:
            return best_kind
        if unknown:
            return unknown[self._tick % len(unknown)]
        return ActionType.FORAGE

    def _record_prediction(self, observation: Observation, kind: ActionType) -> None:
        prediction = self.chain.predict(observation, kind)
        if prediction is None:
            self.last_prediction = {"claim_id": None, "known": False}
            return
        self.last_prediction = {
            "claim_id": prediction.claim_id,
            "known": True,
            "specificity": prediction.specificity,
            **prediction.effect.to_dict(),
        }

    def _realise(self, kind: ActionType, observation: Observation) -> Action:
        if kind is ActionType.MOVE:
            return Action.move(*self._direction(observation))
        if kind is ActionType.FORAGE:
            return Action.forage()
        if kind is ActionType.REST:
            return Action.rest()
        return Action.sense()

    def _direction(self, observation: Observation) -> tuple[float, float]:
        if observation.visible_resources:
            target = min(
                observation.visible_resources,
                key=lambda r: math.hypot(r.x - observation.position[0], r.y - observation.position[1]),
            )
            dx, dy = target.x - observation.position[0], target.y - observation.position[1]
        else:
            angle = self._rng.uniform(0.0, 2.0 * math.pi)
            dx, dy = math.cos(angle), math.sin(angle)
        norm = math.hypot(dx, dy)
        if norm <= 1e-9:
            return (self.max_move, 0.0)
        return (dx / norm * self.max_move, dy / norm * self.max_move)