"""Validate active exploration on a small test band.

docs/958: Run ActiveExploreAgent on 5 worlds to verify tau gets upper bounds.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import ActiveExploreAgent, ChainObserver, MechLearner, analyze_tau_bounds
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import make_world, run_episode
from viability_agi.event_log import JsonlEventLog


def run_one_world(seed: int, explore_budget: int = 50) -> dict:
    """Run one world with ActiveExploreAgent and return tau bound statistics."""
    learner = MechLearner()
    agent = ActiveExploreAgent(learner, mode="explore", seed=seed, 
                                explore_budget=explore_budget)
    
    # Create log and observer to record transitions
    log_dir = ROOT / "logs" / "active_explore_test"
    log_dir.mkdir(exist_ok=True)
    log_path = log_dir / f"life_{seed}.jsonl"
    log = JsonlEventLog(log_path)
    observer = ChainObserver(learner, log_path, role="fit")
    
    # Run episode with observer
    env = ViabilityEnv(make_world(seed))
    result = run_episode(env, agent, horizon=300, log=log, transition_observer=observer)
    
    # Analyze tau bounds
    bounds = analyze_tau_bounds(learner)
    
    return {
        "seed": seed,
        "steps": result.steps,
        "survived": result.survived,
        "tau_lo": bounds['tau_lo'],
        "tau_hi": bounds['tau_hi'] if bounds['tau_hi'] != float('inf') else None,
        "tau_identified": bounds['tau_identified'],
        "gate_justified": bounds['gate_justified'],
        "hits": bounds['hits_count'],
        "misses": bounds['misses_count'],
        "active_explores": bounds['active_explores_count'],
    }


def main():
    print("=" * 70)
    print("Active Exploration Validation - docs/958")
    print("Running 5 worlds to verify tau bound identification")
    print("=" * 70)
    
    band_start = 2195000
    n_worlds = 5
    
    results = []
    for i in range(n_worlds):
        seed = band_start + i
        print(f"\nRunning world {seed}...")
        result = run_one_world(seed)
        results.append(result)
        
        print(f"  Steps: {result['steps']}, Survived: {result['survived']}")
        print(f"  tau: [{result['tau_lo']}, {result['tau_hi']}]")
        print(f"  tau identified: {result['tau_identified']}")
        print(f"  gate justified: {result['gate_justified']}")
        print(f"  hits: {result['hits']}, misses: {result['misses']}, "
              f"active: {result['active_explores']}")
    
    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    
    tau_identified_count = sum(1 for r in results if r['tau_identified'])
    tau_hi_finite_count = sum(1 for r in results if r['tau_hi'] is not None)
    gate_justified_count = sum(1 for r in results if r['gate_justified'])
    survived_count = sum(1 for r in results if r['survived'])
    
    print(f"\nWorlds survived: {survived_count}/{n_worlds}")
    print(f"tau identified (both bounds): {tau_identified_count}/{n_worlds}")
    print(f"tau has finite upper bound: {tau_hi_finite_count}/{n_worlds}")
    print(f"gate justified: {gate_justified_count}/{n_worlds}")
    
    # Save results
    output_path = ROOT / "results" / f"active_explore_validation_{band_start}.json"
    output_path.parent.mkdir(exist_ok=True)
    with open(output_path, 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"\nResults saved to: {output_path}")
    
    # Verdict
    if tau_hi_finite_count >= n_worlds * 0.6:  # At least 60% get upper bounds
        print("\n[SUCCESS] Active exploration gives tau upper bounds in real worlds!")
        print("Validation passed. Ready for full certification on band 2195000.")
        return 0
    else:
        print("\n[WARNING] Active exploration did not give tau upper bounds in most worlds.")
        print("This may indicate the explore strategy needs tuning.")
        return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"\n[ERROR] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
