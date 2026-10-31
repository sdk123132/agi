import json

import pytest

from viability_agi.agents import build_controller
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import make_world, run_episode
from viability_agi.event_log import JsonlEventLog
from viability_agi.replay import replay


def episode_log(tmp_path, controller_name="reflex", seed=0, horizon=40):
    config = make_world(seed)
    path = tmp_path / f"{controller_name}-seed{seed}.jsonl"
    log = JsonlEventLog(path)
    result = run_episode(
        env := ViabilityEnv(config),
        build_controller(controller_name, config, seed=seed),
        horizon=horizon,
        log=log,
    )
    return path, log, result, env


def test_replay_reproduces_the_recorded_episode(tmp_path):
    path, _, result, _ = episode_log(tmp_path)

    report = replay(path)

    assert report["chain_verified"]
    assert report["replayed"], report["mismatches"]
    assert report["schema_version"] == 1
    assert report["steps"] == result.steps
    assert report["resources_consumed"] == result.resources_consumed
    assert report["reward"] == pytest.approx(round(result.total_reward, 6))


def test_replay_detects_a_tampered_record(tmp_path):
    path, _, _, _ = episode_log(tmp_path)
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    records[2]["payload"]["observation"]["energy"] = 999.0
    path.write_text(
        "\n".join(json.dumps(record, ensure_ascii=False, sort_keys=True) for record in records) + "\n",
        encoding="utf-8",
    )

    report = replay(path)

    assert not report["chain_verified"]
    assert not report["replayed"]


def test_replay_refuses_a_log_without_a_world_seed(tmp_path):
    path = tmp_path / "legacy.jsonl"
    log = JsonlEventLog(path)
    log.append("reset", 0, {"controller": "reflex", "observation": {}})

    report = replay(path)

    assert report["mismatches"] == ["schema_version None != 1"]


def test_replay_rejects_an_empty_log(tmp_path):
    path = tmp_path / "empty.jsonl"
    path.write_text("", encoding="utf-8")

    assert replay(path)["mismatches"] == ["empty log"]


def test_replay_detects_a_world_that_does_not_match_the_seed(tmp_path):
    path, _, _, _ = episode_log(tmp_path)
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    records[0]["payload"]["world_seed"] = 999
    path.write_text(
        "\n".join(json.dumps(record, ensure_ascii=False, sort_keys=True) for record in records) + "\n",
        encoding="utf-8",
    )

    report = replay(path)

    assert not report["chain_verified"]
    assert not report["replayed"]


def test_a_rewritten_action_with_a_rebuilt_hash_chain_is_still_caught(tmp_path):
    """The chain only proves nobody edited the file; replay proves it happened.

    An attacker who rewrites a step and recomputes every hash produces a log
    whose chain verifies. Re-simulation is the only thing that catches it, which
    is why docs/04 registers replay and not just chain verification.
    """
    import hashlib

    from viability_agi.event_log import JsonlEventLog

    path = tmp_path / "rewritten.jsonl"
    config = make_world(3)
    log = JsonlEventLog(path)
    run_episode(
        ViabilityEnv(config),
        build_controller("reflex", config, seed=0),
        horizon=12,
        log=log,
    )
    assert replay(path)["replayed"]

    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    step_index = next(index for index, item in enumerate(records) if item["event_type"] == "step")
    records[step_index]["payload"]["action"] = {"kind": "rest", "dx": 0.0, "dy": 0.0}

    previous = "0" * 64
    for index, record in enumerate(records):
        record["event_id"] = index + 1
        record["previous_hash"] = previous
        unsigned = {key: value for key, value in record.items() if key != "record_hash"}
        digest = hashlib.sha256(
            json.dumps(
                unsigned, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
        ).hexdigest()
        record["record_hash"] = digest
        previous = digest
    path.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False, sort_keys=True) for item in records) + "\n",
        encoding="utf-8",
    )

    report = replay(path)

    assert report["chain_verified"], "the rebuilt chain is self-consistent by construction"
    assert not report["replayed"], "re-simulation must reject the rewritten step"
    assert any("differs" in mismatch for mismatch in report["mismatches"])
