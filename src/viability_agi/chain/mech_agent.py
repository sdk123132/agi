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
        advance_sim: bool = False,
        novelty_prior: str = "off",
        sensor_radius: float = 4.0,
        survival_explore: bool = False,
        explore_early: bool = False,
        explore_e_lo: float = 30.0,
        coverage_explore: bool = False,
        interaction_radius: float = 1.0,
    ) -> None:
        if mode not in ("probe", "mechanism"):
            raise ValueError("mode must be probe or mechanism")
        if novelty_prior not in ("off", "P0", "P1", "P2"):
            raise ValueError("novelty_prior must be off/P0/P1/P2")
        self.learner = learner
        self.mode = mode
        self.horizon = horizon
        self.max_move = max_move
        # docs/1615 (DEFAULT OFF): advance the simulated position during lookahead.
        # docs/1614 measured the defect: the lookahead rebuilt every simulated
        # observation at the ORIGINAL position, so a MOVE never changed where the
        # agent would be and the multi-step value of moving was structurally
        # invisible. With an empty view the gated FORAGE form predicts 49.0 while
        # MOVE predicts 47.5, so FORAGE won every step: all 12 baseline lives
        # starved in place after exactly 50 steps, zero moves, zero meals.
        # With the flag off the original path runs verbatim.
        self.advance_sim = bool(advance_sim)
        # docs/1617 (DEFAULT "off"): information-gain term. Only agent-available
        # inputs are used (own sightings, own visited positions, arena constants).
        # P2 knows the world resource count and is a CONTROL ONLY, never an
        # adoption candidate (docs/1617 s3).
        self.novelty_prior = novelty_prior
        # docs/1628 (DEFAULT OFF): survival-probability argument. When the view
        # holds no usable resource and the energy budget cannot outlast the
        # lookahead, staying put has survival probability 0 (resources are static
        # and not underfoot), so any walk that keeps us alive weakly dominates.
        # Uses ONLY proprioception + the visible list; no density estimate, no
        # world truth (contract lock K2).
        self.survival_explore = bool(survival_explore)
        # docs/1634 (DEFAULT OFF): early-window exploration. "Still have budget
        # and nothing edible in view => explore NOW", instead of 1631's
        # near-death trigger. E_lo=30 is a pre-declared design constant (60% of
        # the 50 initial energy, leaving ~20 points ≈ 8 moves of explore budget).
        self.explore_early = bool(explore_early)
        self.explore_e_lo = float(explore_e_lo)
        # docs/1636 (DEFAULT OFF): coverage-frontier exploration. Replaces the
        # random walk with "walk toward the nearest cell I have NOT sensed yet".
        # Coverage ledger = union of sensing discs at my OWN visited positions
        # over a 1.0 grid of the arena. No world truth (contract lock K2).
        self.coverage_explore = bool(coverage_explore)
        self._cov_uncovered = {(i * 0.5, j * 0.5) for i in range(41)
                               for j in range(41)}
        self._cov_visited = set()
        # bite radius: proprioceptive constant (same convention as V18's self.r)
        self._bite_r = float(interaction_radius)
        self._sensor_radius_cfg = float(sensor_radius)
        self._visited: list[tuple[float, float]] = []
        # Conversion from "expected newly visible resources" to simulated energy.
        # PRE-DECLARED (docs/1617): this is a DESIGN CONSTANT, not a fitted value.
        # It is the energy one resource carries (RESOURCE_ENERGY=25) times the
        # probability-weighted lower bound already applied inside novelty_bounds.
        # It is NOT tuned per arm; all tiers share it.
        self._novelty_energy_value = 25.0
        # P2 only: the world resource count. None for off/P0/P1 so those tiers
        # CANNOT read it even accidentally (docs/1617 lock K3).
        self._resource_count_hint = None
        self._seed = seed
        self._rng = random.Random(seed)
        # A SEPARATE stream for simulation-only direction draws (docs/1615 K4).
        # Advancing the sim calls _direction more often; sharing self._rng would
        # shift the realised-action random stream and change behaviour even in
        # ways unrelated to the fix. Simulation draws must not touch _rng.
        self._sim_rng = random.Random(seed ^ 0x5EED)
        self._tick = 0
        self.last_prediction: dict[str, Any] | None = None
        self.last_derivation: str | None = None

    def reset(self) -> None:
        self._rng = random.Random(self._seed)
        self._sim_rng = random.Random(self._seed ^ 0x5EED)
        self._tick = 0
        self._visited = []
        if self.coverage_explore:
            self._cov_uncovered = {(i * 0.5, j * 0.5)
                                   for i in range(41) for j in range(41)}
            self._cov_visited = set()
        self.last_prediction = None
        self.last_derivation = None

    # -- docs/1636 coverage ledger (own history only) ----------------------
    def _cov_mark(self, pos) -> None:
        key = (round(pos[0], 3), round(pos[1], 3))
        if key in self._cov_visited:
            return
        self._cov_visited.add(key)
        r = self._sensor_radius_cfg
        self._cov_uncovered = {
            (i, j) for (i, j) in self._cov_uncovered
            if math.hypot(i - pos[0], j - pos[1]) > r
        }

    def _cov_frontier(self, pos):
        if not self._cov_uncovered:
            return None
        return min(self._cov_uncovered,
                   key=lambda c: (math.hypot(c[0] - pos[0], c[1] - pos[1]),
                                  c[0], c[1]))

    # -- acting ----------------------------------------------------------
    def act(self, observation: Observation) -> Action:
        self._tick += 1
        # docs/1617: the agent's OWN position history is the only spatial input
        # the novelty term may use. Recorded here, from what it actually observes.
        if self.novelty_prior != "off":
            pos = tuple(observation.position)
            if not self._visited or self._visited[-1] != pos:
                self._visited.append(pos)
        if self.coverage_explore:
            self._cov_mark(tuple(observation.position))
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
        move_sim_energy = None
        
        for kind in ACTION_ORDER:
            # Simulate horizon steps
            sim_energy = observation.energy
            sim_integrity = observation.integrity
            sim_pos = observation.position
            fully_known = True
            survives = True
            
            for step in range(self.horizon):
                # docs/1615: with advance_sim on, the simulated view is recomputed
                # at the simulated position, so a MOVE actually changes what the
                # later steps can see (and hence whether the resource gate opens).
                if self.advance_sim:
                    sim_view = self._sim_view(observation, sim_pos)
                    sim_obs_for_dir = Observation(
                        position=sim_pos,
                        energy=sim_energy,
                        integrity=sim_integrity,
                        step=observation.step + step,
                        alive=True,
                        visible_resources=sim_view,
                        visible_hazards=observation.visible_hazards,
                    )
                else:
                    sim_obs_for_dir = observation

                # Create a dummy action for this step
                if kind is ActionType.MOVE:
                    dx, dy = (self._sim_direction(sim_obs_for_dir)
                              if self.advance_sim
                              else self._direction(observation))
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
                        position=sim_pos if self.advance_sim else observation.position,
                        energy=sim_energy,
                        integrity=sim_integrity,
                        step=observation.step + step,
                        alive=True,
                        visible_resources=(sim_view if self.advance_sim
                                           else observation.visible_resources),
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
                # docs/1628: capture MOVE's FIRST-step energy. The survival
                # argument is about taking the first step (staying put is
                # certain death); the horizon simulation may starve later, but
                # that must not veto the dominance argument.
                if kind is ActionType.MOVE and step == 0:
                    move_sim_energy = sim_energy

                # docs/1615: advance the simulated position AFTER predicting this
                # step, so the next step's view reflects having moved.
                if self.advance_sim and kind is ActionType.MOVE:
                    sim_pos = (sim_pos[0] + dx, sim_pos[1] + dy)
                    # docs/1617: credit the INFORMATION the move would buy, using
                    # only the agent's own sightings and visited history. The
                    # LOWER bound is used (conservative); under P0 with no prior
                    # sighting this is exactly 0, the honest cold-start limit.
                    if self.novelty_prior != "off":
                        from .mechanism import novelty_bounds
                        n_lo, _n_hi = novelty_bounds(
                            observation, sim_pos, self._visited,
                            self._sensor_radius_cfg, self.novelty_prior,
                            resource_count_hint=self._resource_count_hint,
                        )
                        sim_energy += n_lo * self._novelty_energy_value
                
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

        # docs/1628 survival-probability override (DEFAULT OFF).
        if move_sim_energy is not None and move_sim_energy > 0.0:
            usable = [r for r in observation.visible_resources
                      if (getattr(r, "remaining_energy", 0.0) or 0.0) > 0.0]
            if not usable:
                passive = self._passive_cost()
                late = self.survival_explore and \
                    observation.energy <= passive * (self.horizon + 1)
                early = self.explore_early and \
                    observation.energy >= self.explore_e_lo
                cov = self.coverage_explore
                if late or early or cov:
                    return ActionType.MOVE
            elif self.coverage_explore:
                # docs/1636 fix: a visible resource OUT of bite range must be
                # approached, not foraged in place (the learned gated form makes
                # empty forage look cheaper than moving). Only when out of range.
                near = min(usable, key=lambda r: math.hypot(
                    r.x - observation.position[0], r.y - observation.position[1]))
                # NOTE: bite radius is a proprioceptive constant (V18 convention),
                # default 1.0 = arena interaction_radius. Approach until within it,
                # then normal bite logic takes over. Pre-declared, not tuned.
                if math.hypot(near.x - observation.position[0],
                              near.y - observation.position[1]) > self._bite_r:
                    return ActionType.MOVE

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

    def _passive_cost(self) -> float:
        """Per-step burn, from the learner's OWN pinned parameter (proprioception).

        docs/1628: the survival argument may only use agent-available quantities.
        The learner pins `passive` from SENSE transitions (no gain => dE is the
        burn). If never pinned, fall back to 1.0, the arena's known constant.
        """
        try:
            v = float(self.learner.params.get("passive").value())
        except Exception:
            return 1.0
        return v if v > 0.0 else 1.0

    def _sim_view(self, observation: Observation, sim_pos: tuple[float, float]) -> list[Any]:
        """Resources visible from a SIMULATED position (docs/1615).

        Uses the same resource objects the agent already perceives, re-filtered by
        distance from sim_pos. NOTE (pre-declared limit, docs/1615 s2): the filter
        uses TRUE distances while real perception is noisy (sensor_noise_std=0.2),
        so the simulation is OPTIMISTIC relative to reality. It is not an oracle
        about hidden resources -- only the already-visible list is re-filtered --
        but it is not a faithful noise model either.

        docs/1663 FIX: the radius now reads `self._sensor_radius_cfg` (the
        agent's own constructor constant).  The previous line read
        `getattr(self, "_sensor_radius", None)`, an attribute MechAgent never
        sets (it sets `_sensor_radius_cfg`), so `radius` was always None and
        the sim view was NEVER distance-filtered -- silently optimistic.
        Default branch unaffected: `_sim_view` is only called on the
        advance_sim=True path.
        """
        radius = float(self._sensor_radius_cfg)
        out = []
        for r in observation.visible_resources:
            d = math.hypot(r.x - sim_pos[0], r.y - sim_pos[1])
            if d <= radius:
                out.append(r)
        return out

    def _sim_direction(self, sim_obs: Observation) -> tuple[float, float]:
        """Direction for a simulated step, drawing from the SIM-ONLY stream.

        Keeps self._rng untouched so the realised-action stream cannot drift
        (docs/1615 contract lock K4).
        """
        if sim_obs.visible_resources:
            target = min(
                sim_obs.visible_resources,
                key=lambda r: math.hypot(r.x - sim_obs.position[0],
                                         r.y - sim_obs.position[1]),
            )
            dx, dy = target.x - sim_obs.position[0], target.y - sim_obs.position[1]
        elif self.coverage_explore and self._cov_frontier(sim_obs.position) is not None:
            f = self._cov_frontier(sim_obs.position)
            dx, dy = f[0] - sim_obs.position[0], f[1] - sim_obs.position[1]
        else:
            angle = self._sim_rng.uniform(0.0, 2.0 * math.pi)
            dx, dy = math.cos(angle), math.sin(angle)
        norm = math.hypot(dx, dy)
        if norm <= 1e-9:
            return (self.max_move, 0.0)
        return (dx / norm * self.max_move, dy / norm * self.max_move)

    def _direction(self, observation: Observation) -> tuple[float, float]:
        if observation.visible_resources:
            target = min(
                observation.visible_resources,
                key=lambda r: math.hypot(r.x - observation.position[0], r.y - observation.position[1]),
            )
            dx, dy = target.x - observation.position[0], target.y - observation.position[1]
        elif self.coverage_explore and self._cov_frontier(observation.position) is not None:
            f = self._cov_frontier(observation.position)
            dx, dy = f[0] - observation.position[0], f[1] - observation.position[1]
        else:
            angle = self._rng.uniform(0.0, 2.0 * math.pi)
            dx, dy = math.cos(angle), math.sin(angle)
        norm = math.hypot(dx, dy)
        if norm <= 1e-9:
            return (self.max_move, 0.0)
        return (dx / norm * self.max_move, dy / norm * self.max_move)
