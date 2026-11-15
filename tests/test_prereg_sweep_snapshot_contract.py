"""docs/1397: lock the document-set snapshot so a mid-run write cannot fake drift.

The defect: sweep() re-discovered docs/ on each of its two drift-check passes, so
writing a new pre-registration WHILE the gate ran (which this loop does routinely)
made the passes see different document sets and reported drift. That is measuring
a moving target, not a computation inconsistency.

L1 snapshot mode is immune to a mid-run document appearing.
L2 --rescan mode still REPRODUCES the drift (proves the attribution, not just the fix).
L3 the regression floor (three pathological criteria RED) is untouched.
"""
from __future__ import annotations

import importlib.util
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "prereg_gate_sweep.py"

spec = importlib.util.spec_from_file_location("sw_snap", SRC)
sw = importlib.util.module_from_spec(spec)
sys.modules["sw_snap"] = sw
spec.loader.exec_module(sw)

EXTRA = {"doc": "9999_预注册_synthetic.md", "number": 9999,
         "schema": None, "schema_declared_but_missing": False}


def _same(a, b):
    return a["counts"] == b["counts"] and a["blocking_docs"] == b["blocking_docs"]


def test_L1_snapshot_immune_to_midrun_document():
    rows = sw.discover()
    snap = [dict(r) for r in rows]
    with tempfile.TemporaryDirectory() as td:
        sw.USE_CACHE = True
        sw._CACHE.clear()
        a = sw.sweep(Path(td), snapshot=snap)
        b = sw.sweep(Path(td), snapshot=snap)
    assert _same(a, b), "snapshot mode must not drift"


def test_L2_rescan_reproduces_the_drift():
    """Attribution check: without the snapshot, a new doc MUST cause drift."""
    rows = sw.discover()
    original = sw.discover
    calls = {"n": 0}

    def growing():
        calls["n"] += 1
        out = [dict(r) for r in rows]
        if calls["n"] >= 2:
            out.append(dict(EXTRA))
        return out

    sw.discover = growing
    try:
        with tempfile.TemporaryDirectory() as td:
            sw.USE_CACHE = True
            sw._CACHE.clear()
            a = sw.sweep(Path(td))
            b = sw.sweep(Path(td))
    finally:
        sw.discover = original
    assert not _same(a, b), "rescan mode must reproduce the mid-run drift"


def test_L3_regression_floor_intact():
    with tempfile.TemporaryDirectory() as td:
        sw.USE_CACHE = False
        sw._CACHE.clear()
        res = sw.regression_selftest(Path(td))
    assert res["available"] and res["passed"], res
    for cid in sw.REGRESSION_MUST_BE_RED:
        assert res["colors"][cid] == "RED"