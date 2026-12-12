"""Contract tests for the C2-2 independent replication (B5).

The replication must reproduce the frozen C2 readout exactly.  These tests
are red-capable: they compare the replication against BOTH the C2 driver's
readout and the previously stored ``results/C2_run1.json`` bytes, so a drifted
replica fails instead of silently passing.
"""
from __future__ import annotations

import json
from pathlib import Path

from conditional_receiver.experiment_c2 import build_result as base_c2
from conditional_receiver.experiment_c2_replication import C2_WORLDS, replicate

ROOT = Path(__file__).resolve().parents[1]
STORED = ROOT / "results" / "C2_run1.json"


def _readout(payload: dict) -> dict:
    """Per-world, per-arm scientific readout only (no traces)."""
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
    base = base_c2()
    assert _readout(rep) == _readout(base)
    assert rep["predictions"] == base["predictions"]
    assert rep["active_worlds"] == base["active_worlds"]
    assert rep["per_world"] == base["per_world"]
    assert rep["core_pass"] is True


def test_replication_is_deterministic():
    assert _canonical(replicate()) == _canonical(replicate())


def test_replication_worlds_are_the_frozen_three():
    assert C2_WORLDS == ("affine_neg_world", "quadratic_shift_world", "offset_world")


def test_replication_matches_stored_c2_run1_bytes():
    """B5 evidence: independent re-derivation equals the stored first run byte-for-byte."""
    assert STORED.exists(), f"missing frozen base result: {STORED}"
    assert _canonical(replicate()) == STORED.read_bytes()


def test_replication_equality_is_red_capable():
    """Perturbing one readout value must break the stored-byte match (non-vacuous)."""
    payload = replicate()
    payload["worlds"]["affine_neg_world"]["RECEIVER"]["mae"] = 1.0
    assert _canonical(payload) != STORED.read_bytes()


def test_replication_reports_no_negative_transfer():
    rep = replicate()
    assert all(rep["predictions"].values())
    assert rep["active_worlds"] == 2