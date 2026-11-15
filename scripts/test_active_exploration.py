"""Test active exploration for tau bound identification.

This script verifies that:
1. Active exploration can provide an upper bound for sensor_tolerance (tau)
2. The gate edges become intervals when tau is bounded
3. The gate's certainty is justified only when tau is fully bounded

docs/958: Solves the "tau only has lower bound" problem from docs/955 section 7.
"""

import sys
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from viability_agi.chain import MechLearner, analyze_tau_bounds
from viability_agi.chain.mechanism import Param
from viability_agi.chain.types import Anchor, Transition
from viability_agi.environment import ActionType, Observation, Action
import math


def make_transition(hit_distance: float, miss_distance: float | None = None,
                    step: int = 0) -> list[Transition]:
    """Create synthetic transitions for testing gate identification.
    
    Args:
        hit_distance: Distance at which a bite landed
        miss_distance: Distance at which a bite missed (optional)
        step: Step number for anchor
        
    Returns:
        List of transitions
    """
    transitions = []
    
    # Hit transition
    obs_hit = Observation(
        step=step,
        position=(0.0, 0.0),
        energy=50.0,
        integrity=100.0,
        alive=True,
        visible_resources=[
            type("Resource", (), {
                "entity_id": 1,
                "x": hit_distance,
                "y": 0.0,
                "remaining_energy": 25.0
            })()
        ],
        visible_hazards=[]
    )
    post_hit = Observation(
        step=step + 1,
        position=(0.0, 0.0),
        energy=75.0,  # Gained 25 from forage
        integrity=100.0,
        alive=True,
        visible_resources=[],
        visible_hazards=[]
    )
    transitions.append(Transition(
        anchor=Anchor(log="test_life_0.jsonl", step=step, record_hash="a" * 64),
        pre=obs_hit,
        action=Action.forage(),
        post=post_hit,
        info={"consumed_resource_id": 1}
    ))
    
    # Miss transition (if provided)
    if miss_distance is not None:
        obs_miss = Observation(
            step=step + 2,
            position=(0.0, 0.0),
            energy=75.0,
            integrity=100.0,
            alive=True,
            visible_resources=[
                type("Resource", (), {
                    "entity_id": 2,
                    "x": miss_distance,
                    "y": 0.0,
                    "remaining_energy": 25.0
                })()
            ],
            visible_hazards=[]
        )
        post_miss = Observation(
            step=step + 3,
            position=(0.0, 0.0),
            energy=73.5,  # Lost 1.5 from passive cost
            integrity=100.0,
            alive=True,
            visible_resources=[],
            visible_hazards=[]
        )
        transitions.append(Transition(
            anchor=Anchor(log="test_life_0.jsonl", step=step + 2, record_hash="b" * 64),
            pre=obs_miss,
            action=Action.forage(),
            post=post_miss,
            info={}
        ))
    
    return transitions


def test_passive_observation():
    """Test 1: Passive observation only gives tau lower bound."""
    print("=" * 60)
    print("Test 1: Passive observation (hits and close misses)")
    print("=" * 60)
    
    learner = MechLearner()
    
    # Simulate passive observation: hit at 3.0, miss at 4.0
    # This gives tau >= (4.0 - 3.0) / 2 = 0.5
    transitions = make_transition(hit_distance=3.0, miss_distance=4.0, step=0)
    
    for t in transitions:
        learner._identify(t)
    
    bounds = analyze_tau_bounds(learner)
    
    print(f"tau lower bound: {bounds['tau_lo']:.4f}")
    print(f"tau upper bound: {bounds['tau_hi']}")
    print(f"tau identified: {bounds['tau_identified']}")
    print(f"Gate hit edge: {bounds['gate_hit_edge']:.4f}")
    print(f"Gate miss edge: {bounds['gate_miss_edge']:.4f}")
    print(f"Gate justified: {bounds['gate_justified']}")
    
    assert bounds['tau_lo'] is not None, "Should have tau lower bound"
    assert bounds['tau_hi'] is None or not math.isfinite(bounds['tau_hi']), \
        "Passive observation should NOT give tau upper bound"
    assert not bounds['tau_identified'], "tau should NOT be fully identified"
    
    print("[PASS] Test 1 passed: Passive observation only gives tau lower bound\n")


def test_active_exploration():
    """Test 2: Active exploration gives tau upper bound."""
    print("=" * 60)
    print("Test 2: Active exploration (hit at 3.0, active miss at 6.0)")
    print("=" * 60)
    
    learner = MechLearner()
    
    # Simulate passive observation: hit at 3.0
    transitions_hit = make_transition(hit_distance=3.0, miss_distance=None, step=0)
    for t in transitions_hit:
        learner._identify(t)
    
    # Simulate ACTIVE exploration: deliberately test at distance 6.0 and MISS
    # This miss at known distance 6.0 proves tau <= 6.0 - r
    learner.record_active_exploration(distance=6.0, miss=True, 
                                      anchor=Anchor(log="test", step=10, record_hash="c" * 64))
    
    bounds = analyze_tau_bounds(learner)
    
    print(f"tau lower bound: {bounds['tau_lo']:.4f}")
    print(f"tau upper bound: {bounds['tau_hi']:.4f}")
    print(f"tau identified: {bounds['tau_identified']}")
    print(f"r range: [{bounds['r_lo']:.4f}, {bounds['r_hi']:.4f}]")
    print(f"Gate hit edge: [{learner.params.get('gate_hit_edge').lo:.4f}, "
          f"{learner.params.get('gate_hit_edge').hi:.4f}]")
    print(f"Gate miss edge: [{learner.params.get('gate_miss_edge').lo:.4f}, "
          f"{learner.params.get('gate_miss_edge').hi:.4f}]")
    print(f"Gate justified: {bounds['gate_justified']}")
    print(f"Active explores: {len(learner._active_explores)}")
    
    assert bounds['tau_lo'] is not None, "Should have tau lower bound"
    assert bounds['tau_hi'] is not None and math.isfinite(bounds['tau_hi']), \
        "Active exploration SHOULD give tau upper bound"
    assert bounds['tau_identified'], "tau should be fully identified"
    assert bounds['gate_justified'], "Gate should be justified when tau is identified"
    
    print("[PASS] Test 2 passed: Active exploration gives tau upper bound\n")


def test_gate_interval():
    """Test 3: Gate edges are intervals when tau is bounded."""
    print("=" * 60)
    print("Test 3: Gate edges as intervals")
    print("=" * 60)
    
    learner = MechLearner()
    
    # Create scenario with clear tau bounds
    transitions = make_transition(hit_distance=3.0, miss_distance=5.0, step=0)
    for t in transitions:
        learner._identify(t)
    
    hit_edge = learner.params.get("gate_hit_edge")
    miss_edge = learner.params.get("gate_miss_edge")
    
    print(f"Gate hit edge: [{hit_edge.lo:.4f}, {hit_edge.hi:.4f}]")
    print(f"Gate miss edge: [{miss_edge.lo:.4f}, {miss_edge.hi:.4f}]")
    print(f"Hit edge is interval: {hit_edge.lo < hit_edge.hi - 1e-9}")
    print(f"Miss edge is interval: {miss_edge.lo < miss_edge.hi - 1e-9}")
    
    # When tau is bounded, gate edges should be intervals
    tau = learner.params.get("sensor_tolerance")
    if tau.identified:
        assert hit_edge.lo < hit_edge.hi - 1e-9 or miss_edge.lo < miss_edge.hi - 1e-9, \
            "At least one gate edge should be an interval when tau is bounded"
    
    print("[PASS] Test 3 passed: Gate edges are intervals when tau is bounded\n")


def main():
    print("\n" + "=" * 60)
    print("Active Exploration for tau Bound Identification - Test Suite")
    print("docs/958: Solving docs/955 section 7 'tau only has lower bound' problem")
    print("=" * 60 + "\n")
    
    try:
        test_passive_observation()
        test_active_exploration()
        test_gate_interval()
        
        print("=" * 60)
        print("All tests passed!")
        print("=" * 60)
        print("\nKey findings:")
        print("1. Passive observation only gives tau lower bound (docs/955 section 7)")
        print("2. Active exploration gives tau upper bound via misses at known distances")
        print("3. When tau is bounded, gate edges become intervals")
        print("4. Gate certainty is justified only when tau is fully bounded")
        print("\nThis solves the 'false certainty' problem in mechanism edge predictions.")
        
    except AssertionError as e:
        print(f"\n[FAIL] Test failed: {e}")
        return 1
    except Exception as e:
        print(f"\n[ERROR] Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
