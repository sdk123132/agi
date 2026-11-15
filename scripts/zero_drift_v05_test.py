"""Zero-drift test for v0.5.5 active exploration (D8 partial).

docs/967: Run 10 worlds twice with same seeds, verify all counts are identical.
This tests the deterministic nature of ActiveExploreAgent with seeded randomness.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import ActiveExploreAgent, ChainObserver, MechLearner
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import make_world, run_episode
from viability_agi.event_log import JsonlEventLog


def run_world(seed, learner, log_dir, role, horizon):
    log_path = log_dir / f"life_{seed}.jsonl"
    log = JsonlEventLog(log_path)
    agent = ActiveExploreAgent(learner, mode="explore", seed=seed, explore_budget=150)
    observer = ChainObserver(learner, log_path, role=role)
    result = run_episode(ViabilityEnv(make_world(seed)), agent, horizon=horizon,
                         log=log, transition_observer=observer)
    return result


def get_learner_stats(learner):
    """Extract key statistics from learner for comparison."""
    return {
        "active_explores": len(learner._active_explores),
        "hits": len(learner._hits),
        "misses": len(learner._misses),
        "tau_lo": learner.params.get("sensor_tolerance").lo if learner.params.get("sensor_tolerance") else None,
        "tau_hi": learner.params.get("sensor_tolerance").hi if learner.params.get("sensor_tolerance") else None,
        "r_lo": learner.params.get("resource_radius").lo if learner.params.get("resource_radius") else None,
        "r_hi": learner.params.get("resource_radius").hi if learner.params.get("resource_radius") else None,
        "rest_gain_lo": learner.params.get("rest_gain").lo if learner.params.get("rest_gain") else None,
        "rest_gain_hi": learner.params.get("rest_gain").hi if learner.params.get("rest_gain") else None,
        "move_cost_lo": learner.params.get("move_cost").lo if learner.params.get("move_cost") else None,
        "move_cost_hi": learner.params.get("move_cost").hi if learner.params.get("move_cost") else None,
    }


def main():
    print("=" * 70)
    print("Zero-Drift Test for v0.5.5 Active Exploration (docs/967)")
    print("Running 10 worlds twice with same seeds, verifying deterministic behavior")
    print("=" * 70)
    
    seeds = list(range(2197000, 2197010))  # 10 worlds, new band
    horizon = 300
    
    # Run 1
    print("\n[Run 1] Generating trajectories...")
    learner1 = MechLearner()
    log_dir1 = ROOT / "logs" / "zero_drift_run1"
    log_dir1.mkdir(exist_ok=True)
    
    for seed in seeds:
        run_world(seed, learner1, log_dir1, "fit", horizon)
    
    stats1 = get_learner_stats(learner1)
    print(f"Run 1 stats: {stats1}")
    
    # Run 2
    print("\n[Run 2] Generating trajectories (same seeds)...")
    learner2 = MechLearner()
    log_dir2 = ROOT / "logs" / "zero_drift_run2"
    log_dir2.mkdir(exist_ok=True)
    
    for seed in seeds:
        run_world(seed, learner2, log_dir2, "fit", horizon)
    
    stats2 = get_learner_stats(learner2)
    print(f"Run 2 stats: {stats2}")
    
    # Compare
    print("\n" + "=" * 70)
    print("COMPARISON")
    print("=" * 70)
    
    all_match = True
    for key in stats1:
        v1, v2 = stats1[key], stats2[key]
        match = "[OK]" if v1 == v2 else "[FAIL]"
        if v1 != v2:
            all_match = False
        print(f"{key:20s}: Run1={v1}, Run2={v2} {match}")
    
    print("\n" + "=" * 70)
    if all_match:
        print("[PASS] ZERO-DRIFT TEST PASSED: All statistics identical across runs")
        print("ActiveExploreAgent is deterministic with seeded randomness")
    else:
        print("[FAIL] ZERO-DRIFT TEST FAILED: Statistics differ across runs")
        print("There may be non-deterministic behavior in ActiveExploreAgent")
    print("=" * 70)
    
    # Save results
    result = {
        "test": "zero_drift_v05_active_exploration",
        "seeds": seeds,
        "horizon": horizon,
        "run1": stats1,
        "run2": stats2,
        "all_match": all_match,
        "verdict": "zero_drift_confirmed" if all_match else "zero_drift_failed"
    }
    
    out_path = ROOT / "results" / "zero_drift_v05_2197000_20261112.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    
    print(f"\nResults saved to: {out_path}")


if __name__ == "__main__":
    main()
