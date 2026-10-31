"""Measure how much the observation abstraction loses under each perturbation.

``docs/10`` reports that every controller collapses on ``p_vision`` and that the
candidate fails ``p_dynamics``. Those are outcomes; this script measures the
mechanism, without training anything:

* how many distinct abstract states an agent actually visits in a condition;
* perceptual aliasing — from one abstract state and one action, how many
  different abstract successors actually occur;
* sector churn — how often the "direction to the nearest resource" flips while
  the agent stands still, which is pure sensor noise leaking into the state key.

A high alias factor means the abstraction cannot support predicting the effect
of an action; high churn means the key is unstable between steps. Both make a
learned model useless regardless of how much data it gets.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import replace
import json
from pathlib import Path
import statistics
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.agents import build_controller  # noqa: E402
from viability_agi.environment import Action, ViabilityEnv  # noqa: E402
from viability_agi.episode import make_world  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402
from viability_agi.rl_agent import SECTOR_COUNT, encode_state  # noqa: E402

HORIZON = 300
EPISODES = 20
AGENT_SEED = 0


def encode(config, observation) -> tuple:
    return encode_state(
        observation,
        config.max_energy,
        config.interaction_radius,
        config.sensor_radius,
        config.interaction_radius + config.max_move_distance,
        max_integrity=config.max_integrity,
    )


def sector_of(config, observation) -> int | None:
    if not observation.visible_resources:
        return None
    nearest = min(
        observation.visible_resources,
        key=lambda item: (item.x - observation.position[0]) ** 2
        + (item.y - observation.position[1]) ** 2,
    )
    import math

    angle = math.atan2(nearest.y - observation.position[1], nearest.x - observation.position[0])
    return int(round(angle / (2.0 * math.pi / SECTOR_COUNT))) % SECTOR_COUNT


def analyse(condition: str, config_for) -> dict[str, object]:
    states: Counter = Counter()
    successors: dict[tuple[tuple, str], Counter] = defaultdict(Counter)
    flips = 0
    stationary_steps = 0
    for episode in range(EPISODES):
        config = config_for(episode)
        env = ViabilityEnv(config)
        controller = build_controller("reflex", config, seed=AGENT_SEED)
        observation = env.reset()
        previous_sector = sector_of(config, observation)
        while True:
            state = encode(config, observation)
            action = controller.act(observation)
            states[state] += 1
            if action.kind.value in ("rest", "sense"):
                current_sector = sector_of(config, observation)
                if current_sector is not None and previous_sector is not None:
                    stationary_steps += 1
                    flips += int(current_sector != previous_sector)
                previous_sector = current_sector
            result = env.step(action)
            successors[(state, action.kind.value)][encode(config, result.observation)] += 1
            observation = result.observation
            if result.done:
                break

    alias = [
        len(counter)
        for counter in successors.values()
        if sum(counter.values()) >= 3
    ]
    total_pairs = len(successors)
    ambiguous = sum(1 for counter in successors.values() if len(counter) > 1)
    return {
        "condition": condition,
        "episodes": EPISODES,
        "distinct_states": len(states),
        "distinct_state_action": total_pairs,
        "alias_factor_mean": round(statistics.fmean(alias), 3) if alias else 0.0,
        "alias_factor_max": max(alias) if alias else 0,
        "ambiguous_pair_share": round(ambiguous / total_pairs, 3) if total_pairs else 0.0,
        "stationary_steps": stationary_steps,
        "sector_flip_rate": round(flips / stationary_steps, 3) if stationary_steps else None,
    }


def churn(config_for, episodes: int = 5, steps: int = 40) -> float | None:
    """Sector flips while the body does not move: pure sensor noise in the key."""
    flips = transitions = 0
    for episode in range(episodes):
        config = config_for(episode)
        if not config.resources:
            continue
        # Stand where something is visible: the registered start position keeps
        # resources at arm's length, so a stationary probe there sees nothing.
        anchor = config.resources[0]
        config = replace(
            config,
            initial_position=(
                min(max(anchor.x - 2.0, 0.0), config.width),
                min(max(anchor.y, 0.0), config.height),
            ),
        )
        env = ViabilityEnv(config)
        observation = env.reset()
        previous = {
            item.entity_id: sector_of(
                config,
                type(observation)(
                    position=observation.position,
                    energy=observation.energy,
                    integrity=observation.integrity,
                    step=observation.step,
                    alive=observation.alive,
                    visible_resources=(item,),
                    visible_hazards=(),
                ),
            )
            for item in observation.visible_resources
        }
        for _ in range(steps):
            result = env.step(Action.rest())
            observation = result.observation
            for item in observation.visible_resources:
                current = sector_of(
                    config,
                    type(observation)(
                        position=observation.position,
                        energy=observation.energy,
                        integrity=observation.integrity,
                        step=observation.step,
                        alive=observation.alive,
                        visible_resources=(item,),
                        visible_hazards=(),
                    ),
                )
                if item.entity_id in previous and previous[item.entity_id] is not None:
                    transitions += 1
                    flips += int(current != previous[item.entity_id])
                previous[item.entity_id] = current
            if result.done:
                break
    return round(flips / transitions, 3) if transitions else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--conditions",
        default="clean,p_vision,p_dynamics,p_hazard,p_scarcity",
    )
    parser.add_argument(
        "--out", default=str(PROJECT_ROOT / "results" / "abstraction_diagnosis.json")
    )
    args = parser.parse_args()

    report = {"protocol": {"episodes": EPISODES, "horizon": HORIZON, "agent_seed": AGENT_SEED}, "conditions": []}
    for condition in [item.strip() for item in args.conditions.split(",") if item.strip()]:
        if condition == "clean":
            config_for = lambda episode: make_world(episode)
        else:
            config_for = lambda episode, family=condition: perturbed_world(family, 700 + episode * 7)
        entry = analyse(condition, config_for)
        entry["stationary_sector_flip_rate"] = churn(config_for)
        report["conditions"].append(entry)
        print(json.dumps(entry, ensure_ascii=False))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nreport: {out}")


if __name__ == "__main__":
    main()
