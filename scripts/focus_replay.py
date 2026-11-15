"""focus_replay — the checker docs/109 §2.2 requires.

`replay.py` already refuses to guess: it rebuilds the world and re-runs the
recorded ACTIONS, and it says so itself — "a hash chain alone only proves the
file was not edited; it proves nothing about whether the recorded interaction
could actually have happened". The new optional fields `focus` and
`self_prediction` are covered by the hash chain (so they were not edited), but
nothing yet proves they are what the agent actually did.

This checker closes that gap: it rebuilds the world, re-runs the recorded
actions, and drives a FRESH agent through the same observe -> act -> learn
loop, injecting the recorded `self_prediction` at each step. If the agent's
own focus trail then matches the recorded focus trail step by step, the
recorded internal trajectory really happened.

Run: .venv\\Scripts\\python.exe scripts\\focus_replay.py <log.jsonl>
"""
from __future__ import annotations

import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.episode import make_world, step_reward  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402
from viability_agi.replay import action_from_payload  # noqa: E402


def focus_replay(path: Path, agent_factory) -> dict:
    """Replay an episode log and check the recorded focus trail.

    `agent_factory(cfg, predictions) -> agent` must return an agent whose
    internal predictor yields exactly `predictions[i]` at step i (that is how
    a real run is reconstructed: same prediction in, same decision out).
    """
    log = JsonlEventLog(path)
    records = log.read()
    report = {
        "log": Path(path).name,
        "chain_verified": log.verify(),
        "steps": 0,
        "focus_checked": 0,
        "mismatches": [],
    }
    if not records or records[0]["event_type"] != "reset":
        report["mismatches"].append("not an episode log")
        return report
    payload = records[0]["payload"]
    seed = int(payload["world_seed"])
    perturbation = payload.get("perturbation")
    cfg = (perturbed_world(str(perturbation), seed) if perturbation
           else make_world(seed))
    env = ViabilityEnv(cfg)
    observation = env.reset()

    predictions = [r["payload"].get("self_prediction")
                   for r in records[1:] if r["event_type"] == "step"]
    agent = agent_factory(cfg, predictions)

    for record in records[1:]:
        if record["event_type"] != "step":
            report["mismatches"].append(f"unexpected event {record['event_type']}")
            continue
        step_payload = record["payload"]
        action = action_from_payload(step_payload["action"])
        # 1) the agent decides on the CURRENT observation, exactly as in the
        #    original run (the recorded observation is the one AFTER the step)
        agent.act(observation)
        recorded = step_payload.get("focus")
        produced = agent.last_focus
        if recorded is not None:
            report["focus_checked"] += 1
            if recorded != produced:
                report["mismatches"].append(
                    f"step {record['step']} focus differs: "
                    f"recorded {recorded} vs replayed {produced}")
        # 2) advance the world and let the agent learn from the outcome
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        reward = step_reward(observation, result, result.done)
        if abs(float(step_payload.get("reward", 0.0)) - reward) > 1e-9:
            report["mismatches"].append(f"step {record['step']} reward differs")
        observation = result.observation
        report["steps"] += 1
    report["reproduced"] = not report["mismatches"]
    return report


def episode_log_payloads(env, observation, action, result, agent, step):
    """The exact payload layout `replay.py` expects (docs/109 §2.2)."""
    from viability_agi.episode import EVENT_SCHEMA_VERSION
    payload = {
        "controller": agent.name,
        "action": action.to_dict(),
        "observation": asdict(result.observation),
        "done": result.done,
        "reward": step_reward(observation, result, result.done),
        "info": result.info,
    }
    if agent.last_focus is not None:
        payload["focus"] = dict(agent.last_focus)
    if agent.self_pred is not None:
        payload["self_prediction"] = dict(agent.self_pred)
    return payload


def reset_payload(seed, observation, controller, perturbation=None,
                  policy_version="unknown"):
    from viability_agi.episode import EVENT_SCHEMA_VERSION
    payload = {
        "schema_version": EVENT_SCHEMA_VERSION,
        "world_seed": int(seed),
        "observation": asdict(observation),
        "policy_version": policy_version,
        "controller": controller,
    }
    if perturbation is not None:
        payload["perturbation"] = perturbation
    return payload
