"""Validate active exploration on 100 worlds (band 2195000-2195099).

docs/961: 9/10 success on initial band, now validate on 100 worlds for robustness.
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


def run_one_world(seed: int, explore_budget: int = 150) -> dict:
    """Run one world with ActiveExploreAgent and return statistics."""
    learner = MechLearner()
    agent = ActiveExploreAgent(learner, mode="explore", seed=seed, 
                                explore_budget=explore_budget)
    
    log_dir = ROOT / "logs" / "active_explore_100"
    log_dir.mkdir(exist_ok=True)
    log_path = log_dir / f"life_{seed}.jsonl"
    log = JsonlEventLog(log_path)
    observer = ChainObserver(learner, log_path, role="fit")
    
    env = ViabilityEnv(make_world(seed))
    result = run_episode(env, agent, horizon=300, log=log, transition_observer=observer)
    
    bounds = analyze_tau_bounds(learner)
    
    # Determine status
    tau_lo = bounds['tau_lo']
    tau_hi = bounds['tau_hi']
    
    if tau_lo is not None and tau_hi is not None and tau_hi != float('inf'):
        if tau_lo <= tau_hi:
            status = 'OK'
        else:
            status = 'INVERTED'
    else:
        status = 'FAIL'
    
    return {
        "seed": seed,
        "steps": result.steps,
        "survived": result.survived,
        "status": status,
        "tau_lo": tau_lo,
        "tau_hi": tau_hi if tau_hi != float('inf') else None,
        "r_lo": bounds['r_lo'],
        "hits": bounds['hits_count'],
        "misses": bounds['misses_count'],
        "active_explores": bounds['active_explores_count'],
    }


def main():
    print("=" * 70)
    print("Active Exploration Validation - 100 worlds (docs/961)")
    print("Band: 2195000-2195099")
    print("=" * 70)
    
    band_start = 2195000
    n_worlds = 100
    
    results = []
    for i in range(n_worlds):
        seed = band_start + i
        if (i + 1) % 10 == 0 or i == 0:
            print(f"\nRunning world {seed} ({i+1}/{n_worlds})...")
        
        result = run_one_world(seed)
        results.append(result)
        
        # Print status for each world
        status_str = result['status']
        tau_str = f"[{result['tau_lo']:.3f}, {result['tau_hi']:.3f}]" if result['tau_hi'] is not None else f"[{result['tau_lo']:.3f}, inf]"
        print(f"  {seed}: steps={result['steps']:3d}, tau={tau_str}, {status_str}")
    
    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    
    ok_count = sum(1 for r in results if r['status'] == 'OK')
    inverted_count = sum(1 for r in results if r['status'] == 'INVERTED')
    fail_count = sum(1 for r in results if r['status'] == 'FAIL')
    survived_count = sum(1 for r in results if r['survived'])
    
    avg_steps = sum(r['steps'] for r in results) / len(results)
    avg_hits = sum(r['hits'] for r in results) / len(results)
    avg_misses = sum(r['misses'] for r in results) / len(results)
    avg_active = sum(r['active_explores'] for r in results) / len(results)
    
    print(f"\nTotal worlds: {n_worlds}")
    print(f"Status: OK={ok_count}/{n_worlds} ({100*ok_count/n_worlds:.1f}%), "
          f"INVERTED={inverted_count}/{n_worlds}, FAIL={fail_count}/{n_worlds}")
    print(f"Survived: {survived_count}/{n_worlds} ({100*survived_count/n_worlds:.1f}%)")
    print(f"Avg steps: {avg_steps:.1f}")
    print(f"Avg hits: {avg_hits:.1f}, misses: {avg_misses:.1f}, active: {avg_active:.1f}")
    
    # Save results
    output_path = ROOT / "results" / f"active_explore_100worlds_{band_start}.json"
    output_path.parent.mkdir(exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"\nResults saved to: {output_path}")
    
    # Success criteria
    if ok_count >= 80:  # 80% success rate
        print(f"\n[SUCCESS] {ok_count}/{n_worlds} >= 80% threshold")
        print("Active exploration is robust and ready for D1-D7 certification.")
    elif ok_count >= 60:  # 60% success rate
        print(f"\n[PARTIAL] {ok_count}/{n_worlds} >= 60% but < 80%")
        print("Active exploration works but may need tuning before certification.")
    else:
        print(f"\n[FAILURE] {ok_count}/{n_worlds} < 60%")
        print("Active exploration needs significant improvement.")


if __name__ == "__main__":
    main()
