"""Thompson Sampling agent for viability world.

Uses Beta distributions to model uncertainty about resource locations and
success probabilities. Instead of point estimates, samples from posterior
distributions to balance exploration and exploitation.

Key differences from CuriosityAgent:
- Models uncertainty explicitly (Beta distributions)
- Samples to make decisions (not argmax of expected value)
- Naturally explores uncertain options
- No hand-coded exploration heuristics

Run:
  python scripts/thompson_agent.py --mode smoke
  python scripts/thompson_agent.py --mode full
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.environment import Action, ActionType, Observation, ViabilityEnv
from viability_agi.perturbations import SEED_BANDS, perturbed_world

HORIZON = 300


class ThompsonAgent:
    """Thompson Sampling agent with Beta-distributed beliefs."""

    version = "thompson_v0.1"
    name = "thompson"

    def __init__(self, config, **kwargs):
        self.cfg = config
        self.reset()

    def reset(self):
        """Reset per-life state."""
        # Beta distributions for each grid cell: (alpha, beta)
        # alpha = successes + 1, beta = failures + 1
        # Prior: Beta(1, 1) = uniform
        self.cell_beliefs: Dict[Tuple[int, int], List[float]] = {}

        # Track visited cells
        self.visited = set()

        # Current position
        self.pos = None

        # Energy tracking
        self.energy = None
        self.max_energy = None

        # Step counter
        self.step = 0

    def _get_cell(self, x: float, y: float) -> Tuple[int, int]:
        """Convert continuous position to grid cell."""
        return (int(x), int(y))

    def _get_belief(self, cell: Tuple[int, int]) -> List[float]:
        """Get or initialize Beta parameters for a cell."""
        if cell not in self.cell_beliefs:
            self.cell_beliefs[cell] = [1.0, 1.0]  # Beta(1, 1) prior
        return self.cell_beliefs[cell]

    def _sample_value(self, cell: Tuple[int, int]) -> float:
        """Sample from Beta distribution for a cell."""
        alpha, beta = self._get_belief(cell)
        return random.betavariate(alpha, beta)

    def _update_belief(self, cell: Tuple[int, int], success: bool):
        """Update Beta distribution based on outcome."""
        belief = self._get_belief(cell)
        if success:
            belief[0] += 1  # alpha += 1
        else:
            belief[1] += 1  # beta += 1

    def _distance(self, pos1: Tuple[float, float], pos2: Tuple[float, float]) -> float:
        """Euclidean distance."""
        return math.sqrt((pos1[0] - pos2[0])**2 + (pos1[1] - pos2[1])**2)

    def act(self, obs: Observation) -> Action:
        """Choose action using Thompson Sampling."""
        self.pos = (obs.position[0], obs.position[1])
        self.energy = obs.energy
        current_cell = self._get_cell(*self.pos)
        self.visited.add(current_cell)

        # Survival reflex: if energy critical, rest
        if self.energy < 20:
            return Action(kind=ActionType.REST)

        # Get candidate cells (neighbors + nearby unvisited)
        candidates = []
        for dx in range(-3, 4):
            for dy in range(-3, 4):
                cell = (current_cell[0] + dx, current_cell[1] + dy)
                if 0 <= cell[0] < 20 and 0 <= cell[1] < 20:
                    candidates.append(cell)

        if not candidates:
            return Action(kind=ActionType.REST)

        # Thompson Sampling: sample value for each candidate
        # Value = sampled_success_prob - travel_cost
        best_cell = None
        best_value = -float('inf')

        for cell in candidates:
            # Sample success probability from Beta distribution
            success_prob = self._sample_value(cell)

            # Estimate travel cost (distance * energy_per_step)
            cell_center = (cell[0] + 0.5, cell[1] + 0.5)
            dist = self._distance(self.pos, cell_center)
            travel_cost = dist * 2.5  # Approximate energy cost

            # Expected meal value (assume 25 energy per successful forage)
            meal_value = 25.0

            # Net value = success_prob * meal_value - travel_cost
            net_value = success_prob * meal_value - travel_cost

            # Bonus for unvisited cells (exploration)
            if cell not in self.visited:
                net_value += 5.0

            if net_value > best_value:
                best_value = net_value
                best_cell = cell

        if best_cell is None or best_cell == current_cell:
            # Try to forage at current location
            return Action(kind=ActionType.FORAGE)

        # Move towards best cell
        target = (best_cell[0] + 0.5, best_cell[1] + 0.5)
        dx = target[0] - self.pos[0]
        dy = target[1] - self.pos[1]

        # Normalize to unit step
        dist = math.sqrt(dx**2 + dy**2)
        if dist > 0:
            dx /= dist
            dy /= dist

        return Action(kind=ActionType.MOVE, dx=dx, dy=dy)

    def learn_step(self, action: Action, info: dict, next_obs: Observation):
        """Update beliefs based on outcome."""
        self.step += 1
        current_cell = self._get_cell(next_obs.position[0], next_obs.position[1])

        # If we tried to forage, update belief based on success
        if action.kind == ActionType.FORAGE:
            success = info.get("forage_success", False)
            self._update_belief(current_cell, success)

        # If we moved and found food nearby, update that cell
        if action.kind == ActionType.MOVE:
            # Check if we're near a resource
            for resource in info.get("visible_resources", []):
                res_cell = self._get_cell(resource["x"], resource["y"])
                # Small positive update for seeing resource
                belief = self._get_belief(res_cell)
                belief[0] += 0.1  # Weak positive signal


def run_episode(agent_class, config, seed: int) -> dict:
    """Run one episode and return results."""
    env = ViabilityEnv(config)
    agent = agent_class(config)
    agent.reset()

    obs = env.reset()
    steps = 0

    for _ in range(HORIZON):
        if not obs.alive:
            break

        action = agent.act(obs)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)

        obs = result.observation
        steps += 1

    return {
        "survived": obs.alive,
        "steps": steps,
        "final_energy": obs.energy if obs.alive else 0,
    }


def run_experiment(mode: str = "smoke"):
    """Run experiment comparing Thompson vs Curiosity."""
    from scripts.curiosity_exploration import CuriosityAgent

    if mode == "smoke":
        conds = ["clean", "p_body"]
        n_seeds = 10
    else:
        conds = ["clean", "p_resource_layout", "p_dynamics", "p_vision",
                 "p_hazard", "p_body", "p_scarcity"]
        n_seeds = 80

    results = {}

    for cond in conds:
        print(f"\n{cond}:")
        band = list(SEED_BANDS[cond])[:n_seeds]

        thompson_surv = 0
        curiosity_surv = 0

        for seed in band:
            cfg = perturbed_world(cond, seed)

            # Thompson agent
            result_t = run_episode(ThompsonAgent, cfg, seed)
            if result_t["survived"]:
                thompson_surv += 1

            # Curiosity agent
            result_c = run_episode(CuriosityAgent, cfg, seed)
            if result_c["survived"]:
                curiosity_surv += 1

        t_rate = thompson_surv / len(band)
        c_rate = curiosity_surv / len(band)

        results[cond] = {
            "thompson": t_rate,
            "curiosity": c_rate,
            "thompson_surv": thompson_surv,
            "curiosity_surv": curiosity_surv,
            "n": len(band)
        }

        print(f"  Thompson: {t_rate:.3f} ({thompson_surv}/{len(band)})")
        print(f"  Curiosity: {c_rate:.3f} ({curiosity_surv}/{len(band)})")
        print(f"  Δ: {t_rate - c_rate:+.3f}")

    # Save results
    out_file = ROOT / "results" / f"thompson_vs_curiosity_{mode}.json"
    out_file.parent.mkdir(exist_ok=True)
    out_file.write_text(json.dumps(results, indent=2))
    print(f"\nSaved → {out_file}")

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["smoke", "full"], default="smoke")
    args = parser.parse_args()

    run_experiment(args.mode)
