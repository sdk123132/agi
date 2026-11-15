"""Active exploration agent for parameter bound identification.

docs/955 §7 identified the core problem: sensor_tolerance (τ) only has a lower bound,
causing the gate to make deterministic predictions it cannot justify. This agent
implements the solution from option B: active exploration to give τ an upper bound.

Strategy (inspired by MCBO, ABCI, CORE from GitHub survey):
1. Identify resources at various distances
2. Move to specific distances and forage
3. Use MISSES at known distances to establish τ ≤ d - r (upper bound)
4. Use HITS at known distances to establish τ ≥ d - r (lower bound)
5. When both bounds exist, the gate's certainty is justified

The key insight: passive observation only gives lower bounds on τ (a hit at d forces
τ ≥ d - r). Active intervention (moving to d and deliberately foraging) can give
upper bounds when the forage MISSES (proving τ < d - r would be infeasible).
"""

from __future__ import annotations

import math
import random
from typing import Any

from ..environment import Action, ActionType, Observation
from .mechanism import _distance, nearest_resource
from .mechlearn import MechLearner


class ActiveExploreAgent:
    """Agent that actively explores to bound uncertain parameters.
    
    Phases:
    1. LEARN: Passive observation to get initial parameter estimates (τ.lo)
    2. EXPLORE: Active intervention to bound τ from above
    3. VALIDATE: Use bounded parameters for decision-making
    """
    
    name = "active_explore"
    version = "0.1"
    
    def __init__(
        self,
        learner: MechLearner,
        mode: str = "explore",
        seed: int = 0,
        explore_budget: int = 50,
    ) -> None:
        if mode not in ("learn", "explore", "validate"):
            raise ValueError("mode must be learn, explore, or validate")
        self.learner = learner
        self.mode = mode
        self.seed = seed
        self.explore_budget = explore_budget
        self._rng = random.Random(seed)
        self._tick = 0
        self._explore_count = 0
        self.last_prediction: dict[str, Any] | None = None
        
        # Spiral search state (docs/960: fix early death by systematic search)
        self._spiral_angle = 0.0
        self._spiral_radius = 0.0
        self._spiral_step = 0
        
    def reset(self) -> None:
        self._rng = random.Random(self.seed)
        self._tick = 0
        self._explore_count = 0
        self.last_prediction = None
        # Reset spiral state
        self._spiral_angle = 0.0
        self._spiral_radius = 0.0
        self._spiral_step = 0
    
    def _spiral_search_step(self) -> tuple[float, float]:
        """Generate next move direction for spiral search pattern.
        
        docs/960: When no resources are visible, use systematic spiral search
        instead of random movement. This ensures coverage and finds resources faster.
        
        Returns: (dx, dy) unit vector for next move
        """
        # Archimedean spiral: r = a + b*theta
        # We increase radius every 8 steps to expand the spiral
        self._spiral_step += 1
        if self._spiral_step % 8 == 0:
            self._spiral_radius += 0.5
        
        # Increase angle
        self._spiral_angle += 0.4  # ~23 degrees per step
        
        # Convert to Cartesian
        dx = math.cos(self._spiral_angle)
        dy = math.sin(self._spiral_angle)
        
        return dx, dy
    
    def _get_unidentified_params(self) -> list[str]:
        """Return list of parameters that need identification (hi bound is None or inf).
        
        docs/963: Active exploration focuses on FORAGE to identify τ, but neglects
        other parameters (rest_gain, move_cost, etc.), causing wide intervals.
        This method identifies which parameters still need bounds.
        """
        unidentified = []
        # Check key parameters that affect interval width
        for name in ["rest_gain", "move_cost", "passive", "forage_cap", "max_integrity"]:
            p = self.learner.params.get(name)
            if p is None:
                continue
            # If hi is None or inf, the parameter is not fully identified
            if p.hi is None or not math.isfinite(p.hi):
                unidentified.append(name)
        return unidentified
    
    def _action_for_param(self, param_name: str) -> ActionType:
        """Return the action type that helps identify the given parameter.
        
        Mapping based on how MechLearner._identify() extracts parameter bounds:
        - rest_gain: identified from REST actions (unclamped energy gain)
        - move_cost: identified from MOVE actions (unclamped energy loss)
        - passive: identified from SENSE actions (fixed energy cost per step)
        - forage_cap: identified from FORAGE actions (bite size < headroom)
        - max_integrity: identified from any action that doesn't damage integrity
        """
        mapping = {
            "rest_gain": ActionType.REST,
            "move_cost": ActionType.MOVE,
            "passive": ActionType.SENSE,
            "forage_cap": ActionType.FORAGE,
            "max_integrity": ActionType.REST,  # REST is safest for integrity
        }
        return mapping.get(param_name, ActionType.REST)
        
    def act(self, observation: Observation) -> Action:
        self._tick += 1
        
        if self.mode == "learn":
            return self._learn_phase(observation)
        elif self.mode == "explore":
            return self._explore_phase(observation)
        else:  # validate
            return self._validate_phase(observation)
            
    def _learn_phase(self, observation: Observation) -> Action:
        """Phase 1: Passive learning through varied actions.
        
        Cycle through action types to gather diverse observations.
        This establishes initial parameter bounds including τ.lo.
        """
        kind = ActionType(self._tick % 4)
        return self._realise(kind, observation)
        
    def _explore_phase(self, observation: Observation) -> Action:
        """Phase 2: Active exploration to bound tau from above.
        
        docs/959 fix: Systematically test DIFFERENT distances to avoid inverted bounds.
        - Phase 1 (0-19): Very close (d=0.5-1.5) to get hits and identify r from below
        - Phase 2 (20-39): Medium (d=2.0-3.5) to get mix of hits/misses
        - Phase 3 (40-59): Far (d=4.0-6.0) to get misses and bound tau from above
        - Phase 4 (60+): Validation mode, use learned parameters
        
        docs/963 fix: Balance exploration to identify ALL parameters, not just τ.
        Every 5 steps, check if critical parameters (rest_gain, move_cost, etc.) are
        unidentified. If so, execute the corresponding action type 20% of the time.
        This prevents the action bias that caused mean_width = 49.88 in v0.5 certification.
        
        Survival override: if energy < 40, always forage at close range regardless of phase.
        """
        # docs/963: Every 3 steps (33%), check if we need to identify other parameters
        # Increased from 20% to 33% to ensure rest_gain is identified
        # This prevents action bias (too much FORAGE, not enough REST/MOVE/SENSE)
        if self._explore_count % 3 == 0 and self._explore_count > 0:
            unidentified = self._get_unidentified_params()
            if unidentified:
                # Pick a random unidentified parameter and execute the corresponding action
                param = self._rng.choice(unidentified)
                action_type = self._action_for_param(param)
                
                # docs/964: Special handling for REST to avoid clamping
                # REST at high energy (>=70) gets clamped to max_energy, doesn't identify rest_gain
                # Only execute REST when energy < 70 to ensure post.energy < max_energy
                if action_type == ActionType.REST:
                    if observation.energy >= 70.0:
                        # Skip this REST action, try again next time
                        # Don't increment _explore_count, so we'll try again in 3 steps
                        pass
                    else:
                        # Energy is low enough, execute REST
                        self._explore_count += 1
                        return self._realise(action_type, observation)
                else:
                    # For FORAGE, mark as active exploration if we're near a resource
                    if action_type == ActionType.FORAGE:
                        target = nearest_resource(observation)
                        if target is not None:
                            d = _distance(observation.position, (target.x, target.y))
                            if d <= 3.0:  # Close enough to forage
                                self.learner.mark_next_forage_as_active()
                                self._explore_count += 1
                                return Action.forage()
                    # For other actions (MOVE, SENSE), just execute them
                    self._explore_count += 1
                    return self._realise(action_type, observation)
        
        target = nearest_resource(observation)
        
        # No visible resources: use spiral search to find them systematically
        # docs/960: Spiral search covers area more efficiently than random movement
        if target is None:
            dx, dy = self._spiral_search_step()
            self._explore_count += 1
            return Action.move(dx, dy)
        
        d = _distance(observation.position, (target.x, target.y))
        
        # Survival override: if energy is CRITICALLY low, forage at close range
        # But only if energy < 40 (not 60), so we can still do exploration at higher energy
        if observation.energy < 40.0 and d < 3.0:
            if d > 1.5:
                # Move closer
                dx, dy = target.x - observation.position[0], target.y - observation.position[1]
                norm = math.hypot(dx, dy)
                if norm > 1e-9:
                    self._explore_count += 1
                    return Action.move(dx / norm, dy / norm)
            else:
                # Close enough, forage
                self.learner.mark_next_forage_as_active()
                self._explore_count += 1
                return Action.forage()
        
        # Determine target distance based on exploration phase
        phase = self._explore_count // 20
        if phase == 0:
            # Phase 1: very close (0.5-1.5), should get hits
            target_d = 0.5 + (self._explore_count % 10) * 0.1
        elif phase == 1:
            # Phase 2: medium (2.0-3.5), mix of hits/misses
            target_d = 2.0 + (self._explore_count % 10) * 0.15
        elif phase == 2:
            # Phase 3: far (4.0-6.0), should get misses
            target_d = 4.0 + (self._explore_count % 10) * 0.2
        else:
            # Phase 4+: validation mode, forage at comfortable distance
            target_d = 2.5
        
        # Move toward target distance
        if abs(d - target_d) > 0.3:
            dx, dy = target.x - observation.position[0], target.y - observation.position[1]
            norm = math.hypot(dx, dy)
            if norm < 1e-9:
                self._explore_count += 1
                return Action.rest()
            
            if d < target_d:
                # Need to move away (back up from resource)
                dx, dy = -dx / norm, -dy / norm
            else:
                # Need to move closer
                dx, dy = dx / norm, dy / norm
            
            self._explore_count += 1
            return Action.move(dx, dy)
        
        # At target distance: forage and mark as active exploration
        self.learner.mark_next_forage_as_active()
        self._explore_count += 1
        return Action.forage()
            
    def _validate_phase(self, observation: Observation) -> Action:
        """Phase 3: Use learned parameters for decision-making.
        
        tau should now have both bounds, so the gate can make justified predictions.
        Survival-oriented: forage when hungry, move toward resources.
        """
        # Low energy: rest
        if observation.energy < 40.0:
            return Action.rest()
        
        target = nearest_resource(observation)
        if target is not None:
            d = _distance(observation.position, (target.x, target.y))
            r_param = self.learner.params.get("interaction_radius")
            r_val = r_param.value() if r_param.identified else 5.0
            
            # Close enough: forage
            if d <= r_val + 0.5:
                return Action.forage()
            
            # Move toward resource
            dx, dy = target.x - observation.position[0], target.y - observation.position[1]
            norm = math.hypot(dx, dy)
            if norm > 1e-9:
                return Action.move(dx / norm, dy / norm)
        
        # No visible resources: move randomly or rest
        if observation.energy < 60.0:
            return Action.rest()
        return self._realise(ActionType.MOVE, observation)
        
    def _realise(self, kind: ActionType, observation: Observation) -> Action:
        """Convert action type to concrete action."""
        if kind is ActionType.MOVE:
            angle = self._rng.uniform(0.0, 2.0 * math.pi)
            return Action.move(math.cos(angle), math.sin(angle))
        elif kind is ActionType.FORAGE:
            return Action.forage()
        elif kind is ActionType.REST:
            return Action.rest()
        else:  # SENSE
            return Action.sense()


def analyze_tau_bounds(learner: MechLearner) -> dict[str, Any]:
    """Analyze the current state of τ bounds.
    
    Returns:
        Dictionary with:
        - tau_lo: lower bound on sensor_tolerance
        - tau_hi: upper bound on sensor_tolerance (None if unbounded)
        - tau_identified: whether τ is fully bounded
        - gate_hit_edge: current hit edge value
        - gate_miss_edge: current miss edge value
        - gate_justified: whether the gate edges are justified by bounded τ
    """
    tau = learner.params.get("sensor_tolerance")
    r = learner.params.get("interaction_radius")
    hit_edge = learner.params.get("gate_hit_edge")
    miss_edge = learner.params.get("gate_miss_edge")
    
    tau_identified = tau.identified  # both lo and hi are finite
    
    return {
        "tau_lo": tau.lo if math.isfinite(tau.lo) else None,
        "tau_hi": tau.hi if math.isfinite(tau.hi) else None,
        "tau_identified": tau_identified,
        "r_lo": r.lo if math.isfinite(r.lo) else None,
        "r_hi": r.hi if math.isfinite(r.hi) else None,
        "r_identified": r.identified,
        "gate_hit_edge": hit_edge.value(),
        "gate_miss_edge": miss_edge.value(),
        "gate_justified": tau_identified and r.identified,
        "hits_count": len(learner._hits),
        "misses_count": len(learner._misses),
        "active_explores_count": len(getattr(learner, '_active_explores', [])),
    }
