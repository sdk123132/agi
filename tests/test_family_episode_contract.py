"""Contract tests for the H2 family fields in the episode log (docs/34 §2.2-6/7).

The registered semantic (docs/34 §2.2-6): a family-condition episode's ``reset``
event carries the triple ``family_json``/``family_digest``/``family_id`` so that
replay rebuilds the world from ``(family_json, family_digest, world_seed)``
through ``family_from_json(verify_digest=...)`` — tampering is refused, not
reinterpreted — while the table-reference condition keeps the registered
make_world/perturb path and the two replay paths do not interfere
(docs/31 §4.5). Load-bearing properties, one test each:

1. a family episode records the triple, and the digest is the registered
   docs/34 §2.1 value for its family_id (the §3.2-3 assertion);
2. replay rebuilds the family world and matches the episode step for step;
3. a default call (no family arguments) writes no family fields — the
   negative half of the all-or-nothing rule that keeps frozen behaviour
   byte-identical;
4. a partial triple (any field missing) writes none of them;
5. replay refuses a tampered family_json (verify_digest bite);
6. replay refuses a payload with family_json but an incomplete triple;
7. the evaluation wiring (``scripts/neural_eval.py::run_condition``) records
   exactly the loader-verified canonical string, and its log replays cleanly
   end to end (needs torch; skipped where torch is absent).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from viability_agi.agents import build_controller
from viability_agi.environment import Action, ActionType, ViabilityEnv
from viability_agi.episode import make_world, run_episode
from viability_agi.event_log import JsonlEventLog
from viability_agi.neural.parallel_runner import (
    REGISTERED_H2_FAMILY_DIGESTS,
    load_world_family_file,
)
from viability_agi.replay import replay
from viability_agi.world_families import generate_world

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FAMILY_B_FILE = PROJECT_ROOT / "registered_configs" / "h2_unseen_b_v1.json"

SEED = 455_000  # first seed of the registered unseen-B evaluation band
HORIZON = 60


@pytest.fixture(scope="module")
def family_b():
    return load_world_family_file(FAMILY_B_FILE)


def run_family_episode(tmp_path, family_file, seed=SEED, horizon=HORIZON, **kwargs):
    family = family_file.families[0]
    config = generate_world(family, seed)
    path = tmp_path / f"family-{seed}.jsonl"
    log = JsonlEventLog(path, agent_id=path.stem)
    result = run_episode(
        ViabilityEnv(config),
        build_controller("reflex", config, seed=seed),
        horizon,
        log,
        family_json=family_file.family_jsons[0],
        family_digest=family_file.family_digests[0],
        family_id=family.family_id,
        **kwargs,
    )
    return path, result


def reset_payload(path):
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    assert records[0]["event_type"] == "reset"
    return records[0]["payload"]


def rebuild_chain(records):
    """Re-hash the chain after a payload edit (the test_replay.py pattern)."""
    previous = "0" * 64
    for index, record in enumerate(records):
        record["event_id"] = index + 1
        record["previous_hash"] = previous
        unsigned = {key: value for key, value in record.items() if key != "record_hash"}
        record["record_hash"] = hashlib.sha256(
            json.dumps(
                unsigned, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
        ).hexdigest()
        previous = record["record_hash"]
    return records


def rewrite_log(path, records):
    path.write_text(
        "\n".join(json.dumps(record, ensure_ascii=False, sort_keys=True) for record in records) + "\n",
        encoding="utf-8",
    )


def test_family_reset_payload_carries_the_registered_triple(tmp_path, family_b):
    path, _ = run_family_episode(tmp_path, family_b)

    payload = reset_payload(path)
    family = family_b.families[0]
    assert payload["family_json"] == family_b.family_jsons[0]
    assert payload["family_digest"] == family_b.family_digests[0]
    assert payload["family_digest"] == REGISTERED_H2_FAMILY_DIGESTS[family.family_id]
    assert payload["family_id"] == family.family_id == "h2-unseen-b-clustered-oasis"
    assert payload["world_seed"] == SEED
    # A family condition is not a perturbation condition: no perturbation field.
    assert "perturbation" not in payload


def test_replay_rebuilds_a_family_episode(tmp_path, family_b):
    path, result = run_family_episode(tmp_path, family_b)

    report = replay(path)

    assert report["chain_verified"]
    assert report["replayed"], report["mismatches"]
    assert report["perturbation"] is None
    assert report["steps"] == result.steps
    assert report["resources_consumed"] == result.resources_consumed


def test_default_call_writes_no_family_fields(tmp_path):
    config = make_world(0)
    path = tmp_path / "default.jsonl"
    log = JsonlEventLog(path)
    run_episode(
        ViabilityEnv(config),
        build_controller("reflex", config, seed=0),
        HORIZON,
        log,
    )

    payload = reset_payload(path)
    assert "family_json" not in payload
    assert "family_digest" not in payload
    assert "family_id" not in payload


def test_partial_family_triple_writes_no_fields(tmp_path):
    config = make_world(0)
    path = tmp_path / "partial.jsonl"
    log = JsonlEventLog(path)
    run_episode(
        ViabilityEnv(config),
        build_controller("reflex", config, seed=0),
        HORIZON,
        log,
        family_json='{"family_id":"table_world"}',
    )

    payload = reset_payload(path)
    assert "family_json" not in payload
    assert "family_digest" not in payload
    assert "family_id" not in payload


def test_replay_refuses_a_tampered_family_json(tmp_path, family_b):
    path, _ = run_family_episode(tmp_path, family_b)
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    tampered = json.loads(family_b.family_jsons[0])
    tampered["hazard_count"] = 99  # same shape, different distribution
    records[0]["payload"]["family_json"] = json.dumps(
        tampered, sort_keys=True, separators=(",", ":")
    )
    rewrite_log(path, rebuild_chain(records))  # chain is self-consistent again

    report = replay(path)

    assert report["chain_verified"], "the rebuilt chain alone must not save the log"
    assert not report["replayed"]
    assert any(
        mismatch.startswith("family rebuild refused") for mismatch in report["mismatches"]
    )


def test_replay_refuses_an_incomplete_family_payload(tmp_path, family_b):
    path, _ = run_family_episode(tmp_path, family_b)
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    del records[0]["payload"]["family_digest"]
    del records[0]["payload"]["family_id"]
    rewrite_log(path, rebuild_chain(records))

    report = replay(path)

    assert report["chain_verified"]
    assert not report["replayed"]
    assert "reset payload has family_json without family_digest/family_id" in report["mismatches"]


def test_run_condition_records_the_loader_canonical_string(tmp_path, family_b):
    """End-to-end wiring: the evaluation side writes what replay consumes."""
    pytest.importorskip("torch")
    import sys

    sys.path.insert(0, str(PROJECT_ROOT))

    from scripts.neural_eval import run_condition

    class _RestAgent:
        name = "rest-fake"
        version = "test-v0"

        def reset(self):
            pass

        def act(self, observation):
            return Action(ActionType.REST, 0.0, 0.0)

    agent = _RestAgent()
    record = run_condition(agent, "h2_unseen_b", [SEED], tmp_path, horizon=40, world_family=family_b)
    assert record["episodes"] == 1

    path = tmp_path / f"h2_unseen_b_{SEED}.jsonl"
    payload = reset_payload(path)
    assert payload["family_json"] == family_b.family_jsons[0]
    assert payload["family_digest"] == family_b.family_digests[0]
    assert payload["family_id"] == family_b.families[0].family_id

    report = replay(path)
    assert report["chain_verified"]
    assert report["replayed"], report["mismatches"]
