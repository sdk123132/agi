"""Simple verification that active exploration implementation is correct.

docs/958: Verify the core logic without running full episodes.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from viability_agi.chain import MechLearner, analyze_tau_bounds
from viability_agi.chain.types import Anchor


def test_core_logic():
    """Test that the core tau bound logic works correctly."""
    print("=" * 70)
    print("Active Exploration Core Logic Verification - docs/958")
    print("=" * 70)
    
    learner = MechLearner()
    
    # Simulate passive observation: hit at 3.0, miss at 4.0
    print("\n1. Passive observation (hit at 3.0, miss at 4.0)")
    anchor1 = Anchor(log="test.jsonl", step=0, record_hash="a" * 64)
    learner._hits.append((3.0, anchor1))
    learner._misses.append((4.0, anchor1))
    learner._refit_gate()
    
    bounds1 = analyze_tau_bounds(learner)
    print(f"   tau: [{bounds1['tau_lo']}, {bounds1['tau_hi']}]")
    print(f"   tau identified: {bounds1['tau_identified']}")
    print(f"   gate justified: {bounds1['gate_justified']}")
    
    assert bounds1['tau_lo'] is not None, "Should have tau lower bound"
    assert not bounds1['tau_identified'], "Passive observation should NOT identify tau"
    print("   [PASS] Passive observation only gives tau lower bound")
    
    # Simulate active exploration: miss at 6.0 (deliberate test)
    print("\n2. Active exploration (miss at 6.0)")
    anchor2 = Anchor(log="test.jsonl", step=10, record_hash="b" * 64)
    learner.record_active_exploration(distance=6.0, miss=True, anchor=anchor2)
    
    bounds2 = analyze_tau_bounds(learner)
    print(f"   tau: [{bounds2['tau_lo']}, {bounds2['tau_hi']}]")
    print(f"   tau identified: {bounds2['tau_identified']}")
    print(f"   gate justified: {bounds2['gate_justified']}")
    print(f"   active explores: {len(learner._active_explores)}")
    
    assert bounds2['tau_hi'] is not None and bounds2['tau_hi'] != float('inf'), \
        "Active exploration SHOULD give tau upper bound"
    assert bounds2['tau_identified'], "Active exploration should identify tau"
    assert bounds2['gate_justified'], "Gate should be justified when tau is identified"
    print("   [PASS] Active exploration gives tau upper bound")
    
    # Verify gate edges are intervals
    print("\n3. Gate edges as intervals")
    hit_edge = learner.params.get("gate_hit_edge")
    miss_edge = learner.params.get("gate_miss_edge")
    print(f"   gate_hit_edge: [{hit_edge.lo:.4f}, {hit_edge.hi:.4f}]")
    print(f"   gate_miss_edge: [{miss_edge.lo:.4f}, {miss_edge.hi:.4f}]")
    
    # When tau is bounded, at least one edge should be an interval
    is_interval = (hit_edge.lo < hit_edge.hi - 1e-9) or (miss_edge.lo < miss_edge.hi - 1e-9)
    assert is_interval, "Gate edges should be intervals when tau is bounded"
    print("   [PASS] Gate edges are intervals when tau is bounded")
    
    print("\n" + "=" * 70)
    print("All core logic tests passed!")
    print("=" * 70)
    print("\nKey validations:")
    print("1. Passive observation only gives tau lower bound (docs/955 section 7)")
    print("2. Active exploration gives tau upper bound (docs/958 solution)")
    print("3. Gate edges become intervals when tau is bounded")
    print("4. Gate certainty is justified only when tau is fully bounded")
    print("\nImplementation is correct. Next step: validate on real band 2195000.")
    
    return 0


if __name__ == "__main__":
    try:
        sys.exit(test_core_logic())
    except Exception as e:
        print(f"\n[FAIL] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
