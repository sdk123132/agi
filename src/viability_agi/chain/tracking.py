"""
True position tracking for chain v0.5 (docs/991).

Tracks resource hidden true positions using tau-free constraints:
- Visibility flips (R-free half-planes)
- Trial bites (r lower bounds)
- Trial misses (r upper bounds)

Grid-based feasible set representation (h=0.25, box=24.0).
Attribution guard: only unconsumed resources get invisibility constraints.

Two-arm design:
- P (passive): only accumulates constraints from normal behavior
- A (active): deliberately moves to create visibility flips (NBV)

Default OFF (hard rule 1). Enable via ChainAgent(mode="tracking").
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Set
import numpy as np


@dataclass
class GridConfig:
    """Grid configuration for feasible set representation."""
    h: float = 0.25  # grid resolution
    box: float = 24.0  # world bounds (declared prior, not from world)
    
    @property
    def n_cells_per_dim(self) -> int:
        return int(self.box / self.h)
    
    @property
    def n_cells_total(self) -> int:
        return self.n_cells_per_dim ** 2
    
    @property
    def cell_radius(self) -> float:
        """Radius of grid cell (for distance relaxation)."""
        return self.h * np.sqrt(2) / 2


@dataclass
class ResourceTracker:
    """Tracks a single resource's feasible position set."""
    resource_id: int
    grid_config: GridConfig
    
    # Feasible set: boolean mask over grid
    feasible_mask: np.ndarray = field(default_factory=lambda: None)
    
    # Constraint counts
    n_visibility_flips: int = 0
    n_bite_constraints: int = 0
    n_miss_constraints: int = 0
    
    # Attribution guard: has this resource ever been consumed?
    ever_consumed: bool = False
    
    # r bounds (from bite/miss constraints)
    r_lo: float = 0.0
    r_hi: float = 1e6  # large initial upper bound
    
    def __post_init__(self):
        if self.feasible_mask is None:
            # Initialize: entire box is feasible (zero prior)
            n = self.grid_config.n_cells_per_dim
            self.feasible_mask = np.ones((n, n), dtype=bool)
    
    @property
    def n_feasible_cells(self) -> int:
        return int(self.feasible_mask.sum())
    
    def apply_visibility_flip(
        self,
        p_visible: Tuple[float, float],
        p_invisible: Tuple[float, float],
        relax: bool = True
    ):
        """
        Apply visibility flip constraint: resource visible at p1, invisible at p2.
        
        This gives: |p1 - q| < |p2 - q| (half-plane constraint, R-free).
        
        Args:
            p_visible: agent position when resource was visible
            p_invisible: agent position when resource was invisible
            relax: if True, apply grid relaxation (docs/993 §3)
        """
        if self.ever_consumed:
            return  # attribution guard
        
        # Half-plane: (p2 - p1) · q < (|p2|^2 - |p1|^2) / 2
        dx = p_invisible[0] - p_visible[0]
        dy = p_invisible[1] - p_visible[1]
        rhs = (p_invisible[0]**2 + p_invisible[1]**2 - p_visible[0]**2 - p_visible[1]**2) / 2
        
        # Grid cell centers
        n = self.grid_config.n_cells_per_dim
        h = self.grid_config.h
        
        # Vectorized: check which cells satisfy the constraint
        i_idx, j_idx = np.meshgrid(np.arange(n), np.arange(n), indexing='ij')
        q_x = (i_idx + 0.5) * h
        q_y = (j_idx + 0.5) * h
        
        constraint_value = dx * q_x + dy * q_y
        
        if relax:
            # Relax by |a|_1 * h/2 (docs/993 §3)
            relaxation = (abs(dx) + abs(dy)) * h / 2
            keep = constraint_value < rhs + relaxation
        else:
            keep = constraint_value < rhs
        
        self.feasible_mask &= keep
        self.n_visibility_flips += 1
    
    def apply_bite_constraint(
        self,
        agent_pos: Tuple[float, float],
        bite_hit: bool,
        relax: bool = True
    ):
        """
        Apply bite constraint.
        
        If hit: r >= min_{q in Q} |p - q| (raises r_lo)
        If miss: r < max_{q in Q} |p - q| (lowers r_hi)
        
        Also narrows feasible set Q.
        
        Args:
            agent_pos: agent position when bite occurred
            bite_hit: True if bite succeeded, False if missed
            relax: if True, apply grid relaxation
        """
        n = self.grid_config.n_cells_per_dim
        h = self.grid_config.h
        cr = self.grid_config.cell_radius
        
        # Grid cell centers
        i_idx, j_idx = np.meshgrid(np.arange(n), np.arange(n), indexing='ij')
        q_x = (i_idx + 0.5) * h
        q_y = (j_idx + 0.5) * h
        
        # Distance from agent to each cell center
        dist = np.sqrt((q_x - agent_pos[0])**2 + (q_y - agent_pos[1])**2)
        
        if bite_hit:
            # r >= min distance to feasible cells
            # With relaxation: resource could be up to cr closer than cell center
            if relax:
                dist_for_r_lo = dist - cr
            else:
                dist_for_r_lo = dist
            
            feasible_dists = dist_for_r_lo[self.feasible_mask]
            if len(feasible_dists) > 0:
                new_r_lo = feasible_dists.min()
                self.r_lo = max(self.r_lo, new_r_lo)
            
            # Narrow feasible set: q must satisfy |p - q| <= r_hi
            if relax:
                keep = dist <= self.r_hi + cr
            else:
                keep = dist <= self.r_hi
            self.feasible_mask &= keep
            
            self.n_bite_constraints += 1
            self.mark_consumed()  # Hit means resource was consumed
        else:
            # r < max distance to feasible cells
            # With relaxation: resource could be up to cr farther than cell center
            if relax:
                dist_for_r_hi = dist + cr
            else:
                dist_for_r_hi = dist
            
            feasible_dists = dist_for_r_hi[self.feasible_mask]
            if len(feasible_dists) > 0:
                new_r_hi = feasible_dists.max()
                self.r_hi = min(self.r_hi, new_r_hi)
            
            # Narrow feasible set: q must satisfy |p - q| > r_lo
            if relax:
                keep = dist > self.r_lo - cr
            else:
                keep = dist > self.r_lo
            self.feasible_mask &= keep
            
            self.n_miss_constraints += 1
    
    def mark_consumed(self):
        """Mark resource as consumed (disables invisibility constraints)."""
        self.ever_consumed = True
    
    def classify(
        self,
        agent_pos: Tuple[float, float],
        relax: bool = True
    ) -> str:
        """
        Classify whether a bite at agent_pos would succeed.
        
        Returns:
            "hit" if all feasible (q, r) satisfy |p - q| <= r
            "miss" if all feasible (q, r) satisfy |p - q| > r
            "ambiguous" otherwise
        """
        if self.n_feasible_cells == 0:
            return "ambiguous"  # empty feasible set
        
        n = self.grid_config.n_cells_per_dim
        h = self.grid_config.h
        cr = self.grid_config.cell_radius
        
        # Grid cell centers
        i_idx, j_idx = np.meshgrid(np.arange(n), np.arange(n), indexing='ij')
        q_x = (i_idx + 0.5) * h
        q_y = (j_idx + 0.5) * h
        
        # Distance from agent to each feasible cell
        dist = np.sqrt((q_x - agent_pos[0])**2 + (q_y - agent_pos[1])**2)
        feasible_dist = dist[self.feasible_mask]
        
        if relax:
            # Conservative: cell might be cr closer/farther
            min_dist = feasible_dist.min() - cr
            max_dist = feasible_dist.max() + cr
        else:
            min_dist = feasible_dist.min()
            max_dist = feasible_dist.max()
        
        # Check if all feasible points are within r_lo (must hit)
        if max_dist <= self.r_lo:
            return "hit"
        
        # Check if all feasible points are outside r_hi (must miss)
        if min_dist > self.r_hi:
            return "miss"
        
        return "ambiguous"
    
    def to_dict(self) -> dict:
        """Serialize tracker state."""
        return {
            "resource_id": self.resource_id,
            "n_feasible_cells": self.n_feasible_cells,
            "n_cells_total": self.grid_config.n_cells_total,
            "n_visibility_flips": self.n_visibility_flips,
            "n_bite_constraints": self.n_bite_constraints,
            "n_miss_constraints": self.n_miss_constraints,
            "ever_consumed": self.ever_consumed,
            "r_lo": self.r_lo,
            "r_hi": self.r_hi,
            "feasible_fraction": self.n_feasible_cells / self.grid_config.n_cells_total,
        }


@dataclass
class TrackingSystem:
    """
    Multi-resource tracking system (docs/991).
    
    Maintains a ResourceTracker for each observed resource.
    Supports both passive (P) and active (A) modes.
    """
    grid_config: GridConfig = field(default_factory=GridConfig)
    trackers: Dict[int, ResourceTracker] = field(default_factory=dict)
    mode: str = "passive"  # "passive" or "active"
    
    # Statistics
    n_steps: int = 0
    n_forage_events: int = 0
    n_decidable: int = 0
    n_ambiguous: int = 0
    
    def get_or_create_tracker(self, resource_id: int) -> ResourceTracker:
        """Get existing tracker or create new one."""
        if resource_id not in self.trackers:
            self.trackers[resource_id] = ResourceTracker(
                resource_id=resource_id,
                grid_config=self.grid_config
            )
        return self.trackers[resource_id]
    
    def observe_visibility(
        self,
        agent_pos: Tuple[float, float],
        visible_ids: List[int],
        all_known_ids: List[int],
        prev_visible_ids: Optional[Set[int]] = None
    ):
        """
        Observe which resources are visible at current position.
        
        Applies visibility flip constraints for resources that were
        visible before but not now (or vice versa).
        
        Args:
            agent_pos: current agent position
            visible_ids: resources currently visible
            all_known_ids: all resources ever observed
            prev_visible_ids: resources visible at previous step (for flip detection)
        """
        curr_visible = set(visible_ids)
        
        if prev_visible_ids is not None:
            # Detect flips
            became_visible = curr_visible - prev_visible_ids
            became_invisible = prev_visible_ids - curr_visible_ids
            
            # For resources that became invisible (and never consumed),
            # we need a previous position to form the constraint.
            # This is handled by the caller storing positions.
        
        # Update trackers for visible resources
        for rid in visible_ids:
            tracker = self.get_or_create_tracker(rid)
            # Visibility itself doesn't directly constrain position
            # (we need flips for that), but we note the resource exists.
    
    def apply_visibility_flip_constraint(
        self,
        resource_id: int,
        p_visible: Tuple[float, float],
        p_invisible: Tuple[float, float]
    ):
        """Apply a visibility flip constraint to a specific resource."""
        tracker = self.get_or_create_tracker(resource_id)
        tracker.apply_visibility_flip(p_visible, p_invisible)
    
    def observe_bite(
        self,
        resource_id: int,
        agent_pos: Tuple[float, float],
        bite_hit: bool
    ):
        """
        Observe a bite attempt on a resource.
        
        Args:
            resource_id: target resource
            agent_pos: agent position when bite occurred
            bite_hit: True if bite succeeded
        """
        tracker = self.get_or_create_tracker(resource_id)
        tracker.apply_bite_constraint(agent_pos, bite_hit)
        
        if bite_hit:
            tracker.mark_consumed()
        
        self.n_forage_events += 1
    
    def classify_bite(
        self,
        resource_id: int,
        agent_pos: Tuple[float, float]
    ) -> str:
        """
        Classify whether a bite at agent_pos would succeed.
        
        Returns: "hit", "miss", or "ambiguous"
        """
        if resource_id not in self.trackers:
            return "ambiguous"
        
        tracker = self.trackers[resource_id]
        result = tracker.classify(agent_pos)
        
        if result in ("hit", "miss"):
            self.n_decidable += 1
        else:
            self.n_ambiguous += 1
        
        return result
    
    def compute_active_action(
        self,
        resource_id: int,
        agent_pos: Tuple[float, float],
        candidate_positions: List[Tuple[float, float]]
    ) -> Optional[Tuple[float, float]]:
        """
        Compute best next position for active exploration (A arm).
        
        Greedy rule (docs/991 §4): select candidate that eliminates
        the most grid cells from feasible set.
        
        Args:
            resource_id: target resource
            agent_pos: current agent position
            candidate_positions: list of candidate next positions
        
        Returns:
            Best candidate position, or None if no improvement possible
        """
        if self.mode != "active":
            return None
        
        if resource_id not in self.trackers:
            return None
        
        tracker = self.trackers[resource_id]
        current_feasible = tracker.n_feasible_cells
        
        if current_feasible == 0:
            return None
        
        best_pos = None
        best_eliminated = 0
        
        for cand_pos in candidate_positions:
            # Simulate: if we move to cand_pos and observe, how many cells eliminated?
            # This is a heuristic: we estimate based on distance change
            # (actual implementation would require simulating the constraint)
            
            # Simple heuristic: maximize distance change from current feasible centroid
            feasible_cells = np.argwhere(tracker.feasible_mask)
            if len(feasible_cells) == 0:
                continue
            
            centroid = feasible_cells.mean(axis=0) * tracker.grid_config.h
            dist_change = abs(
                np.sqrt((cand_pos[0] - centroid[0])**2 + (cand_pos[1] - centroid[1])**2) -
                np.sqrt((agent_pos[0] - centroid[0])**2 + (agent_pos[1] - centroid[1])**2)
            )
            
            if dist_change > best_eliminated:
                best_eliminated = dist_change
                best_pos = cand_pos
        
        return best_pos
    
    def step(self):
        """Increment step counter."""
        self.n_steps += 1
    
    def summary(self) -> dict:
        """Return tracking summary statistics."""
        if not self.trackers:
            return {
                "n_trackers": 0,
                "n_steps": self.n_steps,
                "n_forage_events": self.n_forage_events,
                "decidable_fraction": 0.0,
            }
        
        total_decisions = self.n_decidable + self.n_ambiguous
        decidable_frac = self.n_decidable / total_decisions if total_decisions > 0 else 0.0
        
        return {
            "n_trackers": len(self.trackers),
            "n_steps": self.n_steps,
            "n_forage_events": self.n_forage_events,
            "n_decidable": self.n_decidable,
            "n_ambiguous": self.n_ambiguous,
            "decidable_fraction": decidable_frac,
            "avg_feasible_cells": np.mean([t.n_feasible_cells for t in self.trackers.values()]),
            "avg_flips": np.mean([t.n_visibility_flips for t in self.trackers.values()]),
            "avg_bites": np.mean([t.n_bite_constraints for t in self.trackers.values()]),
        }
    
    def to_dict(self) -> dict:
        """Serialize full tracking state."""
        return {
            "mode": self.mode,
            "grid_config": {
                "h": self.grid_config.h,
                "box": self.grid_config.box,
                "n_cells_per_dim": self.grid_config.n_cells_per_dim,
            },
            "summary": self.summary(),
            "trackers": {
                rid: t.to_dict() for rid, t in self.trackers.items()
            },
        }
