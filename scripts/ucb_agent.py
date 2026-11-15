"""UCB (Upper Confidence Bound) agent for viability world.

Uses UCB1 algorithm to balance exploration and exploitation.
UCB = mean_reward + sqrt(2 * ln(total_steps) / cell_visits)

Key idea: explore cells with high uncertainty (few visits) or high mean reward.
More conservative than Thompson Sampling, but theoretically grounded.

Run:
  python scripts/ucb_agent.py --mode smoke
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.environment import Action, ActionType, Observation, ViabilityEnv
from viability_agi.perturbations import SEED_BANDS, perturbed_world

HORIZON = 300


class UCBAgent:
    """UCB1 agent for exploration-exploitation balance."""

    version = "ucb_v0.1"
    name = "ucb"

    def __init__(self, config, **kwargs):
        self.cfg = config
        self.reset()

    def reset(self):
        """Reset per-life state."""
        # Track successes and visits per cell
        self.cell_stats: Dict[Tuple[int, int], Dict[str, float]] = {}
        self.total_steps = 0
        self.pos = None
        self.energy = None

    def _get_cell(self, x: float, y: float) -> Tuple[int, int]:
        return (int(x), int(y))

    def _get_stats(self, cell: Tuple[int, int]) -> Dict[str, float]:
        if cell not in self.cell_stats:
            self.cell_stats[cell] = {"successes": 0.0, "visits": 0.0}
        return self.cell_stats[cell]

    def _ucb_value(self, cell: Tuple[int, int]) -> float:
        """Compute UCB1 value for a cell."""
        stats = self._get_stats(cell)

        if stats["visits"] == 0:
            return float('inf')  # Unvisited cells have infinite UCB

        mean_reward = stats["successes"] / stats["visits"]
        exploration_bonus = math.sqrt(2 * math.log(self.total_steps + 1) / stats["visits"])

        return mean_reward + exploration_bonus

    def _distance(self, pos1: Tuple[float, float], pos2: Tuple[float, float]) -> float:
        return math.sqrt((pos1[0] - pos2[0])**2 + (pos1[1] - pos2[1])**2)

    def act(self, obs: Observation) -> Action:
        self.pos = (obs.position[0], obs.position[1])
        self.energy = obs.energy
        current_cell = self._get_cell(*self.pos)
        self.total_steps += 1

        # Survival reflex
        if self.energy < 15:
            return Action(kind=ActionType.REST)

        # Get candidate cells
        candidates = []
        for dx in range(-4, 5):
            for dy in range(-4, 5):
                cell = (current_cell[0] + dx, current_cell[1] + dy)
                if 0 <= cell[0] < 20 and 0 <= cell[1] < 20:
                    candidates.append(cell)

        if not candidates:
            return Action(kind=ActionType.REST)

        # UCB selection with travel cost
        best_cell = None
        best_value = -float('inf')

        for cell in candidates:
            ucb = self._ucb_value(cell)

            # Travel cost
            cell_center = (cell[0] + 0.5, cell[1] + 0.5)
            dist = self._distance(self.pos, cell_center)
            travel_cost = dist * 2.5

            # Net value (UCB is in [0, 1] range, scale to energy)
            meal_value = 25.0
            net_value = ucb * meal_value - travel_cost

            if net_value > best_value:
                best_value = net_value
                best_cell = cell

        if best_cell is None or best_cell == current_cell:
            return Action(kind=ActionType.FORAGE)

        # Move towards best cell
        target = (best_cell[0] + 0.5, best_cell[1] + 0.5)
        dx = target[0] - self.pos[0]
        dy = target[1] - self.pos[1]

        dist = math.sqrt(dx**2 + dy**2)
        if dist > 0:
            dx /= dist
            dy /= dist

        return Action(kind=ActionType.MOVE, dx=dx, dy=dy)

    def learn_step(self, action: Action, info: dict, next_obs: Observation):
        current_cell = self._get_cell(next_obs.position[0], next_obs.position[1])
        stats = self._get_stats(current_cell)
        stats["visits"] += 1

        if action.kind == ActionType.FORAGE:
            if info.get("forage_success", False):
                stats["successes"] += 1


def run_episode(agent_class, config, seed: int) -> dict:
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

        ucb_surv = 0
        curiosity_surv = 0

        for seed in band:
            cfg = perturbed_world(cond, seed)

            result_u = run_episode(UCBAgent, cfg, seed)
            if result_u["survived"]:
                ucb_surv += 1

            result_c = run_episode(CuriosityAgent, cfg, seed)
            if result_c["survived"]:
                curiosity_surv += 1

        u_rate = ucb_surv / len(band)
        c_rate = curiosity_surv / len(band)

        results[cond] = {
            "ucb": u_rate,
            "curiosity": c_rate,
            "ucb_surv": ucb_surv,
            "curiosity_surv": curiosity_surv,
            "n": len(band)
        }

        print(f"  UCB: {u_rate:.3f} ({ucb_surv}/{len(band)})")
        print(f"  Curiosity: {c_rate:.3f} ({curiosity_surv}/{len(band)})")
        print(f"  Delta: {u_rate - c_rate:+.3f}")

    out_file = ROOT / "results" / f"ucb_vs_curiosity_{mode}.json"
    out_file.parent.mkdir(exist_ok=True)
    out_file.write_text(json.dumps(results, indent=2))
    print(f"\nSaved -> {out_file}")

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["smoke", "full"], default="smoke")
    args = parser.parse_args()

    run_experiment(args.mode)
