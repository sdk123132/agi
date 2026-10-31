"""Compare observation encoders on stability *and* resolution, per condition.

Reuses the aliasing measurement from ``scripts/diagnose_abstraction.py`` but runs
it for every encoder in ``viability_agi.observations``, so an encoder that looks
stable simply because it collapsed everything into one state is visible as a
collapse instead of a win.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import replace
import json
import math
from pathlib import Path
import statistics
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from viability_agi.agents import build_controller  # noqa: E402
from viability_agi.environment import Action, ViabilityEnv  # noqa: E402
from viability_agi.episode import make_world  # noqa: E402
from viability_agi.observations import ENCODERS, get_encoder  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

EPISODES = 20
HORIZON = 300
AGENT_SEED = 0


def condition_config(condition: str, episode: int):
    if condition == "clean":
        return make_world(episode)
    return perturbed_world(condition, 700 + episode * 7)


def measure(encoder, condition: str) -> dict[str, object]:
    states: Counter = Counter()
    successors: dict[tuple[tuple, str], Counter] = defaultdict(Counter)
    for episode in range(EPISODES):
        config = condition_config(condition, episode)
        env = ViabilityEnv(config)
        controller = build_controller("reflex", config, seed=AGENT_SEED)
        observation = env.reset()
        while True:
            state = encoder(observation, config)
            action = controller.act(observation)
            states[state] += 1
            result = env.step(action)
            successors[(state, action.kind.value)][encoder(result.observation, config)] += 1
            observation = result.observation
            if result.done:
                break
    alias = [len(counter) for counter in successors.values() if sum(counter.values()) >= 3]
    ambiguous = sum(1 for counter in successors.values() if len(counter) > 1)
    # Fraction of the trajectory spent in the single most common state: a very
    # high value means the encoding collapsed, which would fake stability.
    total = sum(states.values())
    dominant = states.most_common(1)[0][1] / total if total else 0.0
    return {
        "distinct_states": len(states),
        "alias_mean": round(statistics.fmean(alias), 3) if alias else 0.0,
        "ambiguous_share": round(ambiguous / len(successors), 3) if successors else 0.0,
        "dominant_state_share": round(dominant, 3),
    }


def churn(encoder, condition: str) -> float | None:
    flips = transitions = 0
    for episode in range(5):
        config = condition_config(condition, episode)
        if not config.resources:
            continue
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
        previous = encoder(observation, config)
        for _ in range(40):
            result = env.step(Action.rest())
            observation = result.observation
            current = encoder(observation, config)
            transitions += 1
            flips += int(current != previous)
            previous = current
            if result.done:
                break
    return round(flips / transitions, 3) if transitions else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conditions", default="clean,p_vision,p_dynamics")
    parser.add_argument(
        "--out", default=str(PROJECT_ROOT / "results" / "encoder_comparison.json")
    )
    args = parser.parse_args()

    conditions = [item.strip() for item in args.conditions.split(",") if item.strip()]
    report: dict[str, object] = {"protocol": {"episodes": EPISODES, "horizon": HORIZON}, "rows": []}
    for condition in conditions:
        for name in ENCODERS:
            encoder = get_encoder(name)
            row = {"condition": condition, "encoder": name}
            row.update(measure(encoder, condition))
            row["stationary_flip_rate"] = churn(encoder, condition)
            report["rows"].append(row)
            print(json.dumps(row, ensure_ascii=False))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nreport: {out}")


if __name__ == "__main__":
    main()
