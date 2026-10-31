"""Verify an episode event log and replay it against the frozen world.

Two independent things are checked:

1. the hash chain, which detects tampering;
2. re-simulation, which re-runs the recorded action sequence on the world
   rebuilt from the recorded seed and checks that every recorded observation
   matches. A hash chain alone only proves the file was not edited; it proves
   nothing about whether the recorded interaction could actually have happened.
"""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from .environment import Action, ActionType, ViabilityEnv
from .episode import EVENT_SCHEMA_VERSION, make_world, step_reward
from .event_log import JsonlEventLog
from .perturbations import perturb
from .world_families import family_from_json, generate_world

POSITION_TOLERANCE = 1e-9


def replay(path: Path) -> dict[str, object]:
    log = JsonlEventLog(path)
    records = log.read()
    report: dict[str, object] = {
        "log": path.name,
        "kind": "episode",
        "events": len(records),
        "chain_verified": log.verify(),
        "schema_version": None,
        "replayed": False,
        "steps": 0,
        "reward": 0.0,
        "energy_gained": 0.0,
        "resources_consumed": 0,
        "policy_version": None,
        "perturbation": None,
        "mismatches": [],
    }
    if not records:
        report["kind"] = "empty"
        report["mismatches"].append("empty log")
        return report
    if records[0]["event_type"] != "reset":
        # A hash-chained audit log (e.g. model updates) is a different artifact:
        # its chain can still be verified, but it is not an episode to replay.
        report["kind"] = "audit"
        report["chain_verified"] = log.verify()
        return report

    reset = records[0]
    if reset["event_type"] != "reset":
        report["mismatches"].append("first event is not a reset")
        return report
    payload = reset["payload"]
    report["schema_version"] = payload.get("schema_version")
    if payload.get("schema_version") != EVENT_SCHEMA_VERSION:
        report["mismatches"].append(
            f"schema_version {payload.get('schema_version')} != {EVENT_SCHEMA_VERSION}"
        )
        return report
    world_seed = payload.get("world_seed")
    if world_seed is None:
        report["mismatches"].append("reset event has no world_seed")
        return report

    # A perturbation episode records the family it was evaluated under, because
    # the world those episodes ran in is a registered derivation of make_world
    # (docs/09 §1), not a different world. Logs without the key are clean-world
    # episodes and rebuild exactly as before.
    #
    # An H2 family episode (docs/34 §2.2-6/7) instead records the registered
    # family triple in the reset payload: the world is rebuilt from
    # ``(family_json, family_digest, world_seed)`` with the same
    # ``family_from_json(verify_digest=...)`` + ``generate_world(family, seed)``
    # calls the evaluation side used — tampered payloads are refused, not
    # reinterpreted. The two replay paths do not interfere (docs/31 §4.5): a
    # payload without ``family_json`` takes the registered make_world/perturb
    # path below, unchanged.
    family_json = payload.get("family_json")
    if family_json is not None:
        family_digest = payload.get("family_digest")
        family_id = payload.get("family_id")
        if family_digest is None or family_id is None:
            report["mismatches"].append(
                "reset payload has family_json without family_digest/family_id"
            )
            return report
        try:
            family = family_from_json(str(family_json), verify_digest=str(family_digest))
        except ValueError as error:
            report["mismatches"].append(f"family rebuild refused: {error}")
            return report
        # No special-casing around generate_world: a clustered family that hits
        # the placement cap simply places fewer entities (docs/31 §4.4) and the
        # evaluation side consumed the config exactly as returned, so the replay
        # rebuilds it with the identical call and nothing else.
        config = generate_world(family, int(world_seed))
    else:
        perturbation = payload.get("perturbation")
        try:
            config = (
                make_world(int(world_seed))
                if perturbation is None
                else perturb(str(perturbation), make_world(int(world_seed)))
            )
        except ValueError as error:
            report["mismatches"].append(f"unknown perturbation: {error}")
            return report
        report["perturbation"] = perturbation
    env = ViabilityEnv(config)
    observation = env.reset()
    if observation_differs(payload["observation"], asdict(observation)):
        report["mismatches"].append("step 0 observation differs from the rebuilt world")

    reward_total = 0.0
    energy_gained = 0.0
    for record in records[1:]:
        if record["event_type"] != "step":
            report["mismatches"].append(f"unexpected event type {record['event_type']}")
            continue
        step_payload = record["payload"]
        try:
            result = env.step(action_from_payload(step_payload["action"]))
        except RuntimeError as error:
            report["mismatches"].append(f"step {record['step']} cannot be replayed: {error}")
            break
        if observation_differs(step_payload["observation"], asdict(result.observation)):
            report["mismatches"].append(f"step {record['step']} observation differs")
        if step_payload.get("done") != result.done:
            report["mismatches"].append(f"step {record['step']} done flag differs")
        reward = step_reward(observation, result, result.done)
        if abs(float(step_payload.get("reward", 0.0)) - reward) > 1e-9:
            report["mismatches"].append(f"step {record['step']} reward differs")
        # The recorded bookkeeping fields are recomputed from the simulation, not
        # trusted. Otherwise editing them and rehashing the chain would pass.
        simulated_info = {
            "consumed_resource_id": result.info["consumed_resource_id"],
            "energy_gained": round(float(result.info["energy_gained"]), 9),
        }
        logged_info = step_payload.get("info", {})
        if logged_info.get("consumed_resource_id") != simulated_info["consumed_resource_id"]:
            report["mismatches"].append(f"step {record['step']} consumed_resource_id differs")
        if abs(float(logged_info.get("energy_gained", 0.0)) - simulated_info["energy_gained"]) > 1e-9:
            report["mismatches"].append(f"step {record['step']} energy_gained differs")
        if simulated_info["consumed_resource_id"] is not None:
            report["resources_consumed"] = int(report["resources_consumed"]) + 1
        energy_gained += simulated_info["energy_gained"]
        reward_total += reward
        observation = result.observation
        report["steps"] = int(report["steps"]) + 1

    policy_version = payload.get("policy_version")
    if not isinstance(policy_version, str) or not policy_version:
        report["mismatches"].append("reset event has no policy_version")
    for record in records[1:]:
        if record["payload"].get("controller") != payload.get("controller"):
            report["mismatches"].append(
                f"step {record['step']} controller changed mid-log"
            )
            break
    report["policy_version"] = policy_version
    report["energy_gained"] = round(energy_gained, 6)
    report["reward"] = round(reward_total, 6)
    report["replayed"] = not report["mismatches"]
    return report


def action_from_payload(payload: dict[str, object]) -> Action:
    return Action(
        ActionType(payload["kind"]), float(payload["dx"]), float(payload["dy"])
    )


def observation_differs(
    expected: dict[str, object], actual: dict[str, object]
) -> bool:
    for key in ("energy", "integrity", "step", "alive"):
        if expected[key] != actual[key]:
            return True
    if len(expected["position"]) != len(actual["position"]):
        return True
    if any(
        abs(float(left) - float(right)) > POSITION_TOLERANCE
        for left, right in zip(expected["position"], actual["position"])
    ):
        return True
    for key in ("visible_resources", "visible_hazards"):
        if len(expected[key]) != len(actual[key]):
            return True
        for left, right in zip(expected[key], actual[key]):
            if left["entity_id"] != right["entity_id"]:
                return True
            if abs(float(left["x"]) - float(right["x"])) > POSITION_TOLERANCE:
                return True
            if abs(float(left["y"]) - float(right["y"])) > POSITION_TOLERANCE:
                return True
    return False
