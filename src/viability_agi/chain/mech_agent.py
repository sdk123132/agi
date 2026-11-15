"""An agent whose decisions are mechanism derivations, and whose predictions are logged.

This is the v0.4 agent that uses MechLearner instead of ChainLearner. The key
difference: predictions come from mechanism equations (structural knowledge) rather
than interval claims (region-based lookup).

Two modes, both explicit:
    probe — deliberately take varied actions to test mechanisms (this is the do-operator
            doing work: intervening rather than observing)
    mechanism — derive consequences along mechanisms and refuse actions predicted to kill
"""

from __future__ import annotations

import math
import random
from typing import Any

from ..environment import Action, ActionType, Observation
from .mechlearn import MechLearner
from .mechanism import evaluate, holds

ACTION_ORDER = (ActionType.FORAGE, ActionType.MOVE, ActionType.REST, ActionType.SENSE)


class MechAgent:
    name = "mechanism"
    version = "0.4"

    def __init__(
        self,
        learner: MechLearner,
        mode: str = "probe",
        seed: int = 0,
        horizon: int = 3,
        max_move: float = 1.0,
    ) -> None:
        if mode not in ("probe", "mechanism"):
            raise ValueError("mode must be probe or mechanism")
        self.learner = learner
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

    # -- acting ----------------------------------------------------------
    def act(self, observation: Observation) -> Action:
        self._tick += 1
        if self.mode == "probe":
            kind = ACTION_ORDER[self._tick % len(ACTION_ORDER)]
            self._record_prediction(observation, kind)
            return self._realise(kind, observation)
        kind = self._choose_by_mechanism(observation)
        self._record_prediction(observation, kind)
        return self._realise(kind, observation)

    def _choose_by_mechanism(self, observation: Observation) -> ActionType:
        """Choose action by multi-step mechanism derivation.
        
        For each candidate action, simulate `horizon` steps forward using mechanism
        equations. Pick the action that leads to the highest final energy while
        keeping integrity above 0.
        """
        best_kind, best_energy = None, -math.inf
        unknown: list[ActionType] = []
        
        for kind in ACTION_ORDER:
            # Simulate horizon steps
            sim_energy = observation.energy
            sim_integrity = observation.integrity
            fully_known = True
            survives = True
            
            for step in range(self.horizon):
                # Create a dummy action for this step
                if kind is ActionType.MOVE:
                    dx, dy = self._direction(observation)
                    action = Action.move(dx, dy)
                elif kind is ActionType.FORAGE:
                    action = Action.forage()
                elif kind is ActionType.REST:
                    action = Action.rest()
                else:  # SENSE
                    action = Action.sense()
                
                # Predict next state using mechanism
                pred = self.learner.predict(
                    Observation(
                        position=observation.position,
                        energy=sim_energy,
                        integrity=sim_integrity,
                        step=observation.step + step,
                        alive=True,
                        visible_resources=observation.visible_resources,
                        visible_hazards=observation.visible_hazards,
                    ),
                    action,
                )
                
                if pred is None:
                    fully_known = False
                    break
                
                # Extract predicted bounds
                energy_bound = pred.get("energy")
                integrity_bound = pred.get("integrity")
                
                if energy_bound is None or integrity_bound is None:
                    fully_known = False
                    break
                
                # Use midpoint for simulation (conservative estimate)
                sim_energy = (energy_bound[0] + energy_bound[1]) / 2
                sim_integrity = (integrity_bound[0] + integrity_bound[1]) / 2
                
                # Check survival
                if sim_integrity <= 0 or sim_energy <= 0:
                    survives = False
                    break
            
            if not fully_known:
                unknown.append(kind)
                continue
            
            if not survives:
                continue
            
            if sim_energy > best_energy:
                best_kind, best_energy = kind, sim_energy
                self.last_derivation = f"mechanism derivation for {kind.value}: E={sim_energy:.1f}, I={sim_integrity:.1f}"
        
        if best_kind is not None:
            return best_kind
        if unknown:
            return unknown[self._tick % len(unknown)]
        return ActionType.FORAGE

    def _record_prediction(self, observation: Observation, kind: ActionType) -> None:
        """Record mechanism prediction for logging."""
        if kind is ActionType.MOVE:
            dx, dy = self._direction(observation)
            action = Action.move(dx, dy)
        elif kind is ActionType.FORAGE:
            action = Action.forage()
        elif kind is ActionType.REST:
            action = Action.rest()
        else:
            action = Action.sense()
        
        pred = self.learner.predict(observation, action)
        if pred is None:
            self.last_prediction = {"mechanism_id": None, "known": False}
            return
        
        energy_bound = pred.get("energy", (0.0, 0.0))
        integrity_bound = pred.get("integrity", (0.0, 0.0))
        
        self.last_prediction = {
            "mechanism_id": f"M-{kind.value}",
            "known": True,
            "energy_lo": energy_bound[0],
            "energy_hi": energy_bound[1],
            "integrity_lo": integrity_bound[0],
            "integrity_hi": integrity_bound[1],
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
