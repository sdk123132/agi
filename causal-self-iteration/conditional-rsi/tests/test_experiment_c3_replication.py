"""Contract tests for the C3-1 independent replication (D6).

Red-capable: the replication must reproduce the frozen C3 readout exactly.  A
drifted replica changes the canonical bytes and fails.  The on-disk byte-equal
check against ``results/C3_run1.json`` is exercised only once that file exists
(the runner writes it after the green test phase, so it is skipped on the very
first test pass and enforced on any later pass).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from conditional_receiver.c3_design import predict_c3
from conditional_receiver.experiment_c3 import build_result as base_c3
from conditional_receiver.experiment_c3_replication import C3_WORLDS, replicate

ROOT = Path(__file__).resolve().parents[1]
STORED = ROOT / "results" / "C3_run1.json"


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
    base = base_c3()
    assert _readout(rep) == _readout(base)
    assert rep["predictions"] == base["predictions"]
    assert rep["diffs"] == base["diffs"]
    assert rep["total_diff"] == base["total_diff"]
    assert rep["core_pass"] is True


def test_replication_matches_frozen_prediction_table():
    frozen = predict_c3()
    assert _readout(replicate()) == _readout(frozen)


def test_replication_is_deterministic():
    assert _canonical(replicate()) == _canonical(replicate())


def test_replication_worlds_are_the_frozen_three():
    assert C3_WORLDS == ("c3_affine_world", "c3_quadratic_world", "c3_const_world")


def test_replication_equality_is_red_capable():
    """Perturbing one readout value must break the base-byte match (non-vacuous)."""
    payload = replicate()
    payload["worlds"]["c3_affine_world"]["RECEIVER"]["mae"] = 1.0
    assert _canonical(payload) != _canonical(base_c3())


def test_replication_reports_strict_positive_transfer():
    rep = replicate()
    assert all(rep["predictions"].values())
    assert rep["diffs"]["c3_affine_world"] == 10.0
    assert rep["total_diff"] == 10.0


@pytest.mark.skipif(not STORED.exists(), reason="C3_run1.json written after the green test phase")
def test_replication_matches_stored_c3_run1_bytes():
    """D6 evidence: independent re-derivation equals the stored first run byte-for-byte."""
    assert _canonical(replicate()) == STORED.read_bytes()