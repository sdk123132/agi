"""Smoke test for MechAgent: verify it can run episodes with a trained MechLearner.

This test loads a trained MechLearner from band 2193000 and runs a few episodes
with MechAgent to verify the integration works.

Usage:
  .venv/Scripts/python.exe scripts/_mech_agent_smoke_test.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import MechAgent, MechLearner
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import make_world, run_episode


def main():
    print("=" * 70)
    print("MechAgent smoke test")
    print("=" * 70)
    
    # Load trained MechLearner from band 2193000
    result_path = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
    if not result_path.exists():
        print(f"ERROR: {result_path} not found")
        sys.exit(1)
    
    print(f"\nLoading trained learner from {result_path.name}...")
    with open(result_path, encoding="utf-8") as f:
        data = json.load(f)
    learner = MechLearner.from_dict(data["learner"])
    print(f"Loaded {len(learner.mechanisms())} mechanisms")
    
    # Test probe mode
    print("\nTesting probe mode...")
    agent = MechAgent(learner, mode="probe", seed=42)
    env = ViabilityEnv(make_world(100000))
    
    episode = run_episode(env, agent, horizon=50)
    print(f"  Probe mode: {episode.steps} steps, survived={episode.survived}, "
          f"final_energy={episode.energy:.1f}, final_integrity={episode.integrity:.1f}")
    
    # Test mechanism mode
    print("\nTesting mechanism mode...")
    agent = MechAgent(learner, mode="mechanism", seed=42, horizon=3)
    env = ViabilityEnv(make_world(100001))
    
    episode = run_episode(env, agent, horizon=50)
    print(f"  Mechanism mode: {episode.steps} steps, survived={episode.survived}, "
          f"final_energy={episode.energy:.1f}, final_integrity={episode.integrity:.1f}")
    
    # Run multiple episodes to check stability
    print("\nRunning 10 episodes in mechanism mode...")
    survived_count = 0
    total_steps = 0
    
    for i in range(10):
        agent = MechAgent(learner, mode="mechanism", seed=100000 + i, horizon=3)
        env = ViabilityEnv(make_world(200000 + i))
        episode = run_episode(env, agent, horizon=100)
        survived_count += episode.survived
        total_steps += episode.steps
        if (i + 1) % 3 == 0:
            print(f"  [{i+1}/10] steps={episode.steps}, survived={episode.survived}")
    
    print(f"\nSummary:")
    print(f"  Total episodes: 10")
    print(f"  Survived: {survived_count}/10 ({100*survived_count/10:.0f}%)")
    print(f"  Average steps: {total_steps/10:.1f}")
    print(f"  Total steps: {total_steps}")
    
    # Check predictions are logged
    print(f"\nLast prediction: {agent.last_prediction}")
    print(f"Last derivation: {agent.last_derivation}")
    
    print("\n" + "=" * 70)
    print("Smoke test PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()
