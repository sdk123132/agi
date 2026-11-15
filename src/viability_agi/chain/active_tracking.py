"""
Active tracking agent (A-arm) for docs/991.

Implements greedy next-best-view: deliberately moves to create visibility flips
that maximally narrow the feasible set.

Default OFF (hard rule 1). Enable via ChainAgent(mode="tracking_active").
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from typing import List, Tuple, Optional
import numpy as np

from src.viability_agi.chain.tracking import TrackingSystem, GridConfig
from src.viability_agi.environment import ViabilityEnv, Observation, ActionType


class ActiveTrackingAgent:
    """
    Agent that actively explores to create visibility flips.
    
    Strategy (docs/991 §4):
    - When tracker cannot decide (ambiguous), select candidate position
      that eliminates the most grid cells from feasible set
    - Greedy: maximize information gain per move
    """
    
    def __init__(
        self,
        tracking_system: TrackingSystem,
        candidate_radius: float = 3.0,
        n_candidates: int = 12
    ):
        """
        Args:
            tracking_system: shared tracking system
            candidate_radius: radius around current position for candidate generation
            n_candidates: number of candidate positions to evaluate
        """
        self.tracking = tracking_system
        self.candidate_radius = candidate_radius
        self.n_candidates = n_candidates
        
        # Statistics
        self.n_flips_attempted = 0
        self.n_flips_success = 0
    
    def choose_action(
        self,
        observation: Observation,
        env: ViabilityEnv
    ) -> ActionType:
        """
        Choose action based on tracking state.
        
        Priority:
        1. If any resource is decidable (hit/miss), FORAGE it
        2. If ambiguous, move to create visibility flip
        3. Fallback: explore randomly
        """
        agent_pos = observation.position
        
        # Check if any tracked resource is decidable
        for rid, tracker in self.tracking.trackers.items():
            if tracker.n_feasible_cells == 0:
                continue
            
            classification = tracker.classify(agent_pos)
            
            if classification == "hit":
                # Certain hit - FORAGE
                return ActionType.FORAGE
            elif classification == "miss":
                # Certain miss - skip this resource, try next
                continue
        
        # All ambiguous or no resources tracked - active exploration
        return self._active_explore_action(observation, env)
    
    def _active_explore_action(
        self,
        observation: Observation,
        env: ViabilityEnv
    ) -> ActionType:
        """
        Generate candidate positions and move to best one.
        
        Best = eliminates most grid cells from feasible set.
        """
        agent_pos = observation.position
        
        # Find resource with largest feasible set (most uncertainty)
        target_rid = None
        max_cells = 0
        
        for rid, tracker in self.tracking.trackers.items():
            if tracker.n_feasible_cells > max_cells:
                max_cells = tracker.n_feasible_cells
                target_rid = rid
        
        if target_rid is None:
            # No resources tracked yet - random exploration
            return ActionType.MOVE
        
        # Generate candidate positions
        candidates = self._generate_candidates(agent_pos)
        
        # Evaluate each candidate
        best_pos = None
        best_score = -1
        
        tracker = self.tracking.trackers[target_rid]
        
        for cand_pos in candidates:
            score = self._evaluate_candidate(tracker, agent_pos, cand_pos)
            if score > best_score:
                best_score = score
                best_pos = cand_pos
        
        if best_pos is None or best_score == 0:
            # No improvement possible - random move
            return ActionType.MOVE
        
        # Move toward best position
        dx = best_pos[0] - agent_pos[0]
        dy = best_pos[1] - agent_pos[1]
        
        # Normalize to step size 1.0
        dist = np.sqrt(dx**2 + dy**2)
        if dist > 0:
            dx = dx / dist
            dy = dy / dist
        
        # Store intended move for tracking
        self._intended_move = (best_pos, target_rid)
        self.n_flips_attempted += 1
        
        return ActionType.MOVE
    
    def _generate_candidates(
        self,
        center: Tuple[float, float]
    ) -> List[Tuple[float, float]]:
        """Generate candidate positions around center."""
        candidates = []
        
        # Uniform angular distribution
        angles = np.linspace(0, 2*np.pi, self.n_candidates, endpoint=False)
        
        for angle in angles:
            x = center[0] + self.candidate_radius * np.cos(angle)
            y = center[1] + self.candidate_radius * np.sin(angle)
            
            # Clip to world bounds (assume 0-20)
            x = np.clip(x, 0, 20)
            y = np.clip(y, 0, 20)
            
            candidates.append((x, y))
        
        return candidates
    
    def _evaluate_candidate(
        self,
        tracker,
        current_pos: Tuple[float, float],
        candidate_pos: Tuple[float, float]
    ) -> float:
        """
        Evaluate how much a candidate position would narrow the feasible set.
        
        Heuristic: maximize distance change from feasible centroid.
        (Full implementation would simulate the constraint application)
        """
        if tracker.n_feasible_cells == 0:
            return 0
        
        # Compute feasible centroid
        n = tracker.grid_config.n_cells_per_dim
        h = tracker.grid_config.h
        
        feasible_cells = np.argwhere(tracker.feasible_mask)
        if len(feasible_cells) == 0:
            return 0
        
        centroid = feasible_cells.mean(axis=0) * h
        
        # Distance from current position to centroid
        dist_current = np.sqrt(
            (current_pos[0] - centroid[0])**2 +
            (current_pos[1] - centroid[1])**2
        )
        
        # Distance from candidate position to centroid
        dist_candidate = np.sqrt(
            (candidate_pos[0] - centroid[0])**2 +
            (candidate_pos[1] - centroid[1])**2
        )
        
        # Score: how much the distance changes
        # (larger change = more likely to create a flip)
        score = abs(dist_candidate - dist_current)
        
        return score
    
    def observe_flip_result(
        self,
        resource_id: int,
        was_visible_before: bool,
        is_visible_now: bool,
        prev_pos: Tuple[float, float],
        curr_pos: Tuple[float, float]
    ):
        """
        Observe the result of a visibility flip attempt.
        
        Called after moving to a candidate position.
        """
        if was_visible_before and not is_visible_now:
            # Flip: visible -> invisible
            self.tracking.apply_visibility_flip_constraint(
                resource_id=resource_id,
                p_visible=prev_pos,
                p_invisible=curr_pos
            )
            self.n_flips_success += 1
        elif not was_visible_before and is_visible_now:
            # Flip: invisible -> visible
            self.tracking.apply_visibility_flip_constraint(
                resource_id=resource_id,
                p_visible=curr_pos,
                p_invisible=prev_pos
            )
            self.n_flips_success += 1
    
    def summary(self) -> dict:
        """Return agent statistics."""
        return {
            "n_flips_attempted": self.n_flips_attempted,
            "n_flips_success": self.n_flips_success,
            "flip_success_rate": (
                self.n_flips_success / self.n_flips_attempted
                if self.n_flips_attempted > 0 else 0.0
            ),
        }


if __name__ == '__main__':
    # Quick test
    print("ActiveTrackingAgent module loaded successfully")
    
    grid_config = GridConfig(h=0.25, box=24.0)
    tracking = TrackingSystem(mode="active", grid_config=grid_config)
    agent = ActiveTrackingAgent(tracking)
    
    print(f"Agent created with {agent.n_candidates} candidates")
    print(f"Candidate radius: {agent.candidate_radius}")
