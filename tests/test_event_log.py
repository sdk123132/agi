import json

from viability_agi.event_log import JsonlEventLog


def test_jsonl_log_round_trip_and_hash_chain(tmp_path):
    path = tmp_path / "events.jsonl"
    log = JsonlEventLog(path, agent_id="agent-0", environment_id="phase0-v0")

    first = log.append("reset", 0, {"seed": 7})
    second = log.append("step", 1, {"action": "rest"})

    events = log.read()
    assert len(events) == 2
    assert events[0]["event_id"] == first.event_id
    assert events[1]["event_id"] == second.event_id
    assert events[0]["payload"] == {"seed": 7}
    assert events[1]["previous_hash"] == first.record_hash
    assert second.previous_hash == first.record_hash
    assert log.verify()


def test_jsonl_log_reads_only_the_last_record_for_synchronous_readback(tmp_path):
    log = JsonlEventLog(tmp_path / "events.jsonl")
    assert log.read_last() is None
    log.append("reset", 0, {"seed": 7})
    last = log.append("step", 1, {"action": "rest"})
    assert log.read_last()["record_hash"] == last.record_hash


def test_jsonl_log_detects_tampering(tmp_path):
    path = tmp_path / "events.jsonl"
    log = JsonlEventLog(path, agent_id="agent-0", environment_id="phase0-v0")
    log.append("reset", 0, {"seed": 7})

    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    records[0]["payload"]["seed"] = 999
    path.write_text(json.dumps(records[0]) + "\n", encoding="utf-8")

    assert not log.verify()


def test_jsonl_log_requires_dict_payload(tmp_path):
    log = JsonlEventLog(tmp_path / "events.jsonl")

    try:
        log.append("reset", 0, ["not", "a", "dict"])
    except TypeError as error:
        assert "payload" in str(error)
    else:
        raise AssertionError("non-dict payload must be rejected")
