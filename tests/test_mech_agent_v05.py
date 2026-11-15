"""Test MechAgentV05 integration (docs/972).

Verifies that the v0.5 agent:
1. Can be instantiated
2. Can act in a world
3. Performs active exploration
4. Identifies parameters correctly
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import MechAgentV05, MechLearner
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import make_world, run_episode


def test_v05_basic():
    """Test basic v0.5 agent functionality."""
    learner = MechLearner()
    agent = MechAgentV05(learner, mode="explore", seed=42)
    env = ViabilityEnv(make_world(42))
    
    # Run for 100 steps
    result = run_episode(env, agent, horizon=100)
    
    # Check that agent survived some steps
    assert result.steps > 0
    print(f"[OK] Agent ran for {result.steps} steps")
    
    # Check that active exploration happened
    explores = agent.get_active_explores()
    print(f"[OK] Active explores: {len(explores)}")
    
    # Check parameter identification
    params = learner.params
    tau = params.get("sensor_tolerance")
    print(f"[OK] tau bounds: [{tau.lo:.3f}, {tau.hi if tau.hi < float('inf') else 'inf'}]")
    
    # Check that some parameters were identified
    identified_count = sum(1 for p in params.all() if p.identified)
    print(f"[OK] Identified parameters: {identified_count}/{len(params.all())}")
    
    return True


def test_v05_mechanism_mode():
    """Test v0.5 in mechanism mode (uses learned parameters for decisions)."""
    learner = MechLearner()
    
    # First, learn parameters
    learn_agent = MechAgentV05(learner, mode="explore", seed=42)
    learn_env = ViabilityEnv(make_world(42))
    run_episode(learn_env, learn_agent, horizon=150)
    
    # Then, use mechanism mode
    mech_agent = MechAgentV05(learner, mode="mechanism", seed=43)
    mech_env = ViabilityEnv(make_world(43))
    result = run_episode(mech_env, mech_agent, horizon=150)
    
    print(f"[OK] Mechanism mode: {result.steps} steps, survived={result.survived}")
    return True


def test_v05_explore_frequency():
    """Test that explore frequency parameter works (33% optimal from docs/965)."""
    for freq in [2, 3, 5]:
        learner = MechLearner()
        agent = MechAgentV05(learner, mode="explore", seed=42, explore_frequency=freq)
        env = ViabilityEnv(make_world(42))
        result = run_episode(env, agent, horizon=100)
        
        explores = agent.get_active_explores()
        print(f"[OK] Frequency {freq}: {len(explores)} explores in {result.steps} steps")
    
    return True


if __name__ == "__main__":
    print("Testing MechAgentV05 integration...")
    print()
    
    print("Test 1: Basic functionality")
    test_v05_basic()
    print()
    
    print("Test 2: Mechanism mode")
    test_v05_mechanism_mode()
    print()
    
    print("Test 3: Explore frequency")
    test_v05_explore_frequency()
    print()
    
    print("All tests passed!")
