"""
Unit tests for true position tracking system (docs/991).

Tests the three constraint types:
1. Visibility flips (R-free half-planes)
2. Bite constraints (r bounds + feasible set narrowing)
3. Attribution guard (consumed resources don't get invisibility constraints)
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import numpy as np
from src.viability_agi.chain.tracking import (
    GridConfig, ResourceTracker, TrackingSystem
)


def test_grid_config():
    """Test grid configuration."""
    config = GridConfig(h=0.25, box=24.0)
    assert config.n_cells_per_dim == 96  # 24.0 / 0.25
    assert config.n_cells_total == 96 * 96  # 9216
    assert abs(config.cell_radius - 0.25 * np.sqrt(2) / 2) < 1e-9
    print("[OK] test_grid_config")


def test_tracker_initialization():
    """Test tracker starts with full feasible set."""
    config = GridConfig(h=0.25, box=24.0)
    tracker = ResourceTracker(resource_id=0, grid_config=config)
    
    assert tracker.n_feasible_cells == config.n_cells_total
    assert tracker.r_lo == 0.0
    assert tracker.r_hi == 1e6
    assert not tracker.ever_consumed
    print("[OK] test_tracker_initialization")


def test_visibility_flip_constraint():
    """Test visibility flip creates half-plane constraint."""
    config = GridConfig(h=0.25, box=24.0)
    tracker = ResourceTracker(resource_id=0, grid_config=config)
    
    # Resource visible at (0, 0), invisible at (2, 0)
    # Constraint: q_x < 1 (perpendicular bisector)
    tracker.apply_visibility_flip(
        p_visible=(0.0, 0.0),
        p_invisible=(2.0, 0.0),
        relax=True
    )
    
    # Should eliminate roughly half the grid
    initial_cells = config.n_cells_total
    remaining = tracker.n_feasible_cells
    
    print(f"  Initial cells: {initial_cells}, After flip: {remaining}")
    assert remaining < initial_cells, "Constraint should reduce feasible set"
    assert remaining > 0, "Should not eliminate all cells"
    
    # Check that cells with q_x >= 1 are mostly eliminated
    # (with relaxation, some boundary cells remain)
    n = config.n_cells_per_dim
    h = config.h
    i_idx, j_idx = np.meshgrid(np.arange(n), np.arange(n), indexing='ij')
    q_x = (i_idx + 0.5) * h
    
    # Count feasible cells in left half (q_x < 1) vs right half (q_x >= 1)
    left_feasible = tracker.feasible_mask[q_x < 1.0].sum()
    right_feasible = tracker.feasible_mask[q_x >= 1.0].sum()
    
    print(f"  Left half feasible: {left_feasible}, Right half feasible: {right_feasible}")
    assert left_feasible > right_feasible, "Left half should have more feasible cells"
    
    assert tracker.n_visibility_flips == 1
    print("[OK] test_visibility_flip_constraint")


def test_bite_constraint_hit():
    """Test bite hit raises r_lo."""
    config = GridConfig(h=0.25, box=24.0)
    tracker = ResourceTracker(resource_id=0, grid_config=config)
    
    # First narrow the feasible set to a region away from (5, 5)
    n = config.n_cells_per_dim
    h = config.h
    i_idx, j_idx = np.meshgrid(np.arange(n), np.arange(n), indexing='ij')
    q_x = (i_idx + 0.5) * h
    q_y = (j_idx + 0.5) * h
    
    # Keep only cells near (10, 10)
    mask = (np.abs(q_x - 10.0) < 1.0) & (np.abs(q_y - 10.0) < 1.0)
    tracker.feasible_mask = mask
    
    # Bite at (5, 5), hit - distance to nearest feasible cell is about 7.07
    tracker.apply_bite_constraint(
        agent_pos=(5.0, 5.0),
        bite_hit=True,
        relax=True
    )
    
    # r_lo should be raised (distance to nearest feasible cell minus cr)
    assert tracker.r_lo > 0, "Hit should raise r_lo"
    print(f"  r_lo after hit: {tracker.r_lo:.4f}")
    
    assert tracker.n_bite_constraints == 1
    assert tracker.ever_consumed, "Hit should mark as consumed"
    print("[OK] test_bite_constraint_hit")


def test_bite_constraint_miss():
    """Test bite miss lowers r_hi."""
    config = GridConfig(h=0.25, box=24.0)
    tracker = ResourceTracker(resource_id=0, grid_config=config)
    
    # First narrow the feasible set to a small region
    n = config.n_cells_per_dim
    h = config.h
    i_idx, j_idx = np.meshgrid(np.arange(n), np.arange(n), indexing='ij')
    q_x = (i_idx + 0.5) * h
    q_y = (j_idx + 0.5) * h
    
    # Keep only cells near (5, 5)
    mask = (np.abs(q_x - 5.0) < 1.0) & (np.abs(q_y - 5.0) < 1.0)
    tracker.feasible_mask = mask
    
    # Set a large initial r_hi
    tracker.r_hi = 20.0
    
    # Bite at (10, 10), miss - distance to farthest feasible cell is about 7.07
    tracker.apply_bite_constraint(
        agent_pos=(10.0, 10.0),
        bite_hit=False,
        relax=True
    )
    
    # r_hi should be lowered (distance to farthest feasible cell plus cr)
    assert tracker.r_hi < 20.0, "Miss should lower r_hi"
    print(f"  r_hi after miss: {tracker.r_hi:.4f}")
    
    assert tracker.n_miss_constraints == 1
    print("[OK] test_bite_constraint_miss")


def test_attribution_guard():
    """Test consumed resources don't get invisibility constraints."""
    config = GridConfig(h=0.25, box=24.0)
    tracker = ResourceTracker(resource_id=0, grid_config=config)
    
    # Mark as consumed
    tracker.mark_consumed()
    assert tracker.ever_consumed
    
    # Try to apply visibility flip
    initial_cells = tracker.n_feasible_cells
    tracker.apply_visibility_flip(
        p_visible=(0.0, 0.0),
        p_invisible=(2.0, 0.0),
        relax=True
    )
    
    # Should not change feasible set
    assert tracker.n_feasible_cells == initial_cells, \
        "Consumed resource should not get invisibility constraint"
    assert tracker.n_visibility_flips == 0, "Flip count should not increment"
    print("[OK] test_attribution_guard")


def test_classify_hit():
    """Test classification when all feasible points are within r."""
    config = GridConfig(h=0.25, box=24.0)
    tracker = ResourceTracker(resource_id=0, grid_config=config)
    
    # Narrow feasible set to a small region near (5, 5)
    n = config.n_cells_per_dim
    h = config.h
    i_idx, j_idx = np.meshgrid(np.arange(n), np.arange(n), indexing='ij')
    q_x = (i_idx + 0.5) * h
    q_y = (j_idx + 0.5) * h
    
    # Keep only cells near (5, 5)
    mask = (np.abs(q_x - 5.0) < 0.5) & (np.abs(q_y - 5.0) < 0.5)
    tracker.feasible_mask = mask
    
    # Set r bounds: r_lo must be >= max distance from (5,5) to feasible cells
    # Max distance is about 0.5 + cr (corner of region + relaxation)
    cr = config.cell_radius
    tracker.r_lo = 1.0  # generous lower bound
    tracker.r_hi = 10.0  # generous upper bound
    
    # Classify bite at (5, 5) - should be "hit" (all feasible within r_lo)
    result = tracker.classify(agent_pos=(5.0, 5.0), relax=True)
    print(f"  Classification at (5,5): {result}")
    assert result == "hit", "Should classify as hit"
    print("[OK] test_classify_hit")


def test_classify_miss():
    """Test classification when all feasible points are outside r."""
    config = GridConfig(h=0.25, box=24.0)
    tracker = ResourceTracker(resource_id=0, grid_config=config)
    
    # Narrow feasible set to a small region near (10, 10)
    n = config.n_cells_per_dim
    h = config.h
    i_idx, j_idx = np.meshgrid(np.arange(n), np.arange(n), indexing='ij')
    q_x = (i_idx + 0.5) * h
    q_y = (j_idx + 0.5) * h
    
    mask = (np.abs(q_x - 10.0) < 0.5) & (np.abs(q_y - 10.0) < 0.5)
    tracker.feasible_mask = mask
    
    # Set r bounds (very small)
    tracker.r_lo = 0.0
    tracker.r_hi = 0.1
    
    # Classify bite at (5, 5) - should be "miss" (all feasible outside r_hi)
    result = tracker.classify(agent_pos=(5.0, 5.0), relax=True)
    print(f"  Classification at (5,5): {result}")
    assert result == "miss", "Should classify as miss"
    print("[OK] test_classify_miss")


def test_tracking_system_basic():
    """Test basic tracking system functionality."""
    system = TrackingSystem(mode="passive")
    
    # Observe a bite
    system.observe_bite(
        resource_id=0,
        agent_pos=(5.0, 5.0),
        bite_hit=True
    )
    
    assert 0 in system.trackers
    assert system.n_forage_events == 1
    assert system.trackers[0].ever_consumed
    
    # Classify another bite
    result = system.classify_bite(
        resource_id=0,
        agent_pos=(6.0, 6.0)
    )
    assert result in ("hit", "miss", "ambiguous")
    
    summary = system.summary()
    assert summary["n_trackers"] == 1
    assert summary["n_forage_events"] == 1
    print("[OK] test_tracking_system_basic")


def test_soundness_no_true_value_excluded():
    """
    Test soundness: if we know the true position, it should never be excluded.
    
    This is the E1 criterion from docs/991 §6.
    """
    config = GridConfig(h=0.25, box=24.0)
    tracker = ResourceTracker(resource_id=0, grid_config=config)
    
    # True position
    true_q = (5.0, 5.0)
    
    # Apply constraints that are COMPATIBLE with true_q
    # Visibility flip: visible at (4, 4), invisible at (10, 10)
    # Constraint: closer to (4,4) than to (10,10)
    # true_q=(5,5) is equidistant, so let's use (3, 3) and (10, 10)
    # true_q is closer to (3,3): dist=2.83 vs 7.07, so it satisfies the constraint
    tracker.apply_visibility_flip((3.0, 3.0), (10.0, 10.0), relax=True)
    
    # Bite at (5, 5), hit - true_q is at (5,5), distance=0, so r >= 0 (always true)
    tracker.apply_bite_constraint((5.0, 5.0), bite_hit=True, relax=True)
    
    # Check that true position is still in feasible set
    n = config.n_cells_per_dim
    h = config.h
    i_idx, j_idx = np.meshgrid(np.arange(n), np.arange(n), indexing='ij')
    q_x = (i_idx + 0.5) * h
    q_y = (j_idx + 0.5) * h
    
    # Find cell containing true position
    i_true = int(true_q[0] / h)
    j_true = int(true_q[1] / h)
    
    if 0 <= i_true < n and 0 <= j_true < n:
        assert tracker.feasible_mask[i_true, j_true], \
            "True position should not be excluded (soundness violation)"
    
    print(f"  True position {true_q} retained in feasible set")
    print(f"  Feasible cells: {tracker.n_feasible_cells} / {config.n_cells_total}")
    print("[OK] test_soundness_no_true_value_excluded")


def main():
    """Run all tests."""
    print("=" * 60)
    print("True Position Tracking Unit Tests (docs/991)")
    print("=" * 60)
    print()
    
    tests = [
        test_grid_config,
        test_tracker_initialization,
        test_visibility_flip_constraint,
        test_bite_constraint_hit,
        test_bite_constraint_miss,
        test_attribution_guard,
        test_classify_hit,
        test_classify_miss,
        test_tracking_system_basic,
        test_soundness_no_true_value_excluded,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"[FAIL] {test.__name__}: {e}")
            import traceback
            traceback.print_exc()
            failed += 1
    
    print()
    print("=" * 60)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 60)
    
    return failed == 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
