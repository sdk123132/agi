"""Contract tests for the C4-1 independent replication (E6).

Red-capable: the replication must reproduce the frozen C4 readout exactly.  A
drifted replica changes the canonical bytes and fails.  The on-disk byte-equal
check against ``results/C4_run1.json`` is exercised only once that file exists
(it exists after the C4-1 execution; the runner still appends its own file).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from conditional_receiver.c4_design import predict_c4
from conditional_receiver.experiment_c4 import build_result as base_c4
from conditional_receiver.experiment_c4_replication import C4_WORLDS, replicate

ROOT = Path(__file__).resolve().parents[1]
STORED = ROOT / "results" / "C4_run1.json"


def _readout(payload: dict) -> dict:
    return {
        name: {
            arm: (
                item["mae"],
                item["chosen"],
                item["abstained"],
                tuple(item["probes"]),
            )
            for arm, item in arms.items()
        }
        for name, arms in payload["worlds"].items()
    }


def _canonical(payload: dict) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def test_replication_reproduces_base_readout():
    rep = replicate()
    base = base_c4()
    assert _readout(rep) == _readout(base)
    assert rep["predictions"] == base["predictions"]
    assert rep["diffs"] == base["diffs"]
    assert rep["total_diff"] == base["total_diff"]
    assert rep["core_pass"] is True


def test_replication_matches_frozen_prediction_table():
    frozen = predict_c4()["worlds"]
    assert _readout(replicate()) == _readout({"worlds": frozen})


def test_replication_is_deterministic():
    assert _canonical(replicate()) == _canonical(replicate())


def test_replication_worlds_are_the_frozen_three():
    assert C4_WORLDS == ("c4_offset_world", "c4_affine_world", "c4_quadratic_world")


def test_replication_equality_is_red_capable():
    """Perturbing one readout value must break the base-byte match (non-vacuous)."""
    payload = replicate()
    payload["worlds"]["c4_offset_world"]["DESCENDANT"]["mae"] = 1.0
    assert _canonical(payload) != _canonical(base_c4())


def test_replication_reports_cross_generation_gain():
    rep = replicate()
    assert all(rep["predictions"].values())
    assert rep["diffs"]["c4_offset_world"] == 10.0
    assert rep["total_diff"] == 10.0


@pytest.mark.skipif(not STORED.exists(), reason="C4_run1.json written after the green test phase")
def test_replication_matches_stored_c4_run1_bytes():
    """E6 evidence: independent re-derivation equals the stored first run byte-for-byte."""
    assert _canonical(replicate()) == STORED.read_bytes()