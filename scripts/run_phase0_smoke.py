"""Run a deterministic minimal episode and write a verifiable event log."""

from dataclasses import asdict
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.environment import (  # noqa: E402
    Action,
    EnvironmentConfig,
    Hazard,
    Resource,
    ViabilityEnv,
)
from viability_agi.event_log import JsonlEventLog  # noqa: E402


def main() -> None:
    config = EnvironmentConfig(
        width=10.0,
        height=10.0,
        initial_position=(1.0, 1.0),
        initial_energy=50.0,
        max_energy=100.0,
        initial_integrity=80.0,
        max_integrity=100.0,
        passive_energy_cost=1.0,
        move_energy_cost=2.0,
        rest_energy_gain=3.0,
        forage_energy_gain=20.0,
        hazard_damage=10.0,
        interaction_radius=1.0,
        sensor_radius=4.0,
        sensor_noise_std=0.0,
        max_move_distance=1.0,
        resources=(Resource("food-a", 2.0, 1.0, energy=15.0),),
        hazards=(Hazard("hot-a", 5.0, 5.0),),
        seed=7,
    )
    log = JsonlEventLog(PROJECT_ROOT / "results" / "smoke_events.jsonl")
    env = ViabilityEnv(config)
    initial = env.reset()
    log.append("reset", initial.step, {"config": asdict(config), "observation": asdict(initial)})

    actions = [Action.sense(), Action.move(1.0, 0.0), Action.forage(), Action.rest()]
    result = None
    for action in actions:
        result = env.step(action)
        log.append(
            "step",
            result.observation.step,
            {
                "action": action.to_dict(),
                "observation": asdict(result.observation),
                "done": result.done,
                "info": result.info,
            },
        )
        if result.done:
            break

    assert result is not None
    summary = {
        "steps": result.observation.step,
        "alive": result.observation.alive,
        "position": result.observation.position,
        "energy": result.observation.energy,
        "integrity": result.observation.integrity,
        "event_count": len(log.read()),
        "log_verified": log.verify(),
        "log_path": str(log.path),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
