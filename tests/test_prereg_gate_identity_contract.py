"""docs/1373/1374 contract locks for the criterion gate's identity exemption.

Three defects this round fixed, each locked here:
  B1 an honestly-declared safety identity was recoloured nowhere, so the sweep
     blocked its own pre-registration (red>0 ignores `expected`);
  B2 the exemption must NOT grandfather pathological tautologies -- the first
     draft keyed on `expected` alone, which would have whitened
     case_994_d5v2_tautology and broken the regression self-test;
  B3 reuse of one product filename across the two drift sweeps made the second
     sweep hit the detector's refuse-to-overwrite guard and report false drift.

L1-L3 and L5-L6 stub the subprocess so they are fast and deterministic; L4 runs
the real regression schema (0.2s) because the floor must be measured, not mocked.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

_spec = importlib.util.spec_from_file_location(
    "sweep_mod", ROOT / "scripts" / "prereg_gate_sweep.py")
sw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sw)


def _fake_run_factory(payload):
    """Stand in for the detector: write the product the caller expects."""
    calls = {"n": 0}

    def fake(cmd, **kw):
        calls["n"] += 1
        out = Path(cmd[cmd.index("--out") + 1])
        out.write_text(json.dumps(payload), encoding="utf-8")

        class P:
            returncode = 0
            stdout = ""
            stderr = ""
        return P()
    return fake, calls


def _schema_file(tmp_path, cases):
    p = tmp_path / "schema.json"
    p.write_text(json.dumps({"cases": cases}), encoding="utf-8")
    return p


def _payload(criterion_id, verdict, color):
    return {"verdict": "criteria_screened_advisory",
            "rows": [{"criterion_id": criterion_id, "verdict": verdict,
                      "gate_color": color}]}


def test_L1_declared_identity_is_recoloured_green(tmp_path, monkeypatch):
    schema = _schema_file(tmp_path, [
        {"criterion_id": "c1", "expected": "tautology_always_true",
         "identity_by_design": True}])
    fake, _ = _fake_run_factory(_payload("c1", "tautology_always_true", "RED"))
    monkeypatch.setattr(sw.subprocess, "run", fake)
    sw.USE_CACHE = False
    sw._CACHE.clear()
    res = sw.judge_schema(str(schema), tmp_path, 1)
    assert res["red"] == 0 and res["green"] == 1
    assert res["rows"][0]["recolored"] == "declared_identity"


def test_L2_undeclared_tautology_stays_red(tmp_path, monkeypatch):
    """The docs/994 shape: same `expected`, NO intent flag => still pathological."""
    schema = _schema_file(tmp_path, [
        {"criterion_id": "c1", "expected": "tautology_always_true"}])
    fake, _ = _fake_run_factory(_payload("c1", "tautology_always_true", "RED"))
    monkeypatch.setattr(sw.subprocess, "run", fake)
    sw.USE_CACHE = False
    sw._CACHE.clear()
    res = sw.judge_schema(str(schema), tmp_path, 2)
    assert res["red"] == 1 and res["green"] == 0
    assert "recolored" not in res["rows"][0]


def test_L3_flag_without_matching_verdict_stays_red(tmp_path, monkeypatch):
    """Claiming an identity that is not actually tautological is a false claim."""
    schema = _schema_file(tmp_path, [
        {"criterion_id": "c1", "expected": "tautology_always_true",
         "identity_by_design": True}])
    fake, _ = _fake_run_factory(_payload("c1", "healthy_reachable", "RED"))
    monkeypatch.setattr(sw.subprocess, "run", fake)
    sw.USE_CACHE = False
    sw._CACHE.clear()
    res = sw.judge_schema(str(schema), tmp_path, 3)
    assert res["red"] == 1
    assert "recolored" not in res["rows"][0]


def test_L4_regression_three_pathologies_still_red():
    """Measured floor, not mocked: the gate must never become a silent no-op."""
    with tempfile.TemporaryDirectory() as td:
        sw.USE_CACHE = False
        sw._CACHE.clear()
        res = sw.regression_selftest(Path(td))
    assert res["available"] is True
    assert res["passed"] is True, res
    for cid in sw.REGRESSION_MUST_BE_RED:
        assert res["colors"][cid] == "RED"


def test_L5_cache_hit_skips_subprocess_but_keeps_counts(tmp_path, monkeypatch):
    schema = _schema_file(tmp_path, [
        {"criterion_id": "c1", "expected": "tautology_always_true",
         "identity_by_design": True}])
    fake, calls = _fake_run_factory(_payload("c1", "tautology_always_true", "RED"))
    monkeypatch.setattr(sw.subprocess, "run", fake)
    sw.USE_CACHE = True
    sw._CACHE.clear()
    a = sw.judge_schema(str(schema), tmp_path, 4)
    b = sw.judge_schema(str(schema), tmp_path, 4)
    assert calls["n"] == 1, "second call must be served from cache"
    assert b["cache_hit"] is True and a["cache_hit"] is False
    assert (a["red"], a["green"]) == (b["red"], b["green"])


def test_L6_two_sweeps_use_distinct_product_names(tmp_path, monkeypatch):
    """B3: identical filenames tripped refuse-to-overwrite and faked drift."""
    schema = _schema_file(tmp_path, [{"criterion_id": "c1"}])
    seen = []

    def fake(cmd, **kw):
        out = Path(cmd[cmd.index("--out") + 1])
        seen.append(out.name)
        assert not out.exists(), "product name reused across sweeps"
        out.write_text(json.dumps(_payload("c1", "healthy_reachable", "GREEN")),
                       encoding="utf-8")

        class P:
            returncode = 0
            stdout = ""
            stderr = ""
        return P()

    monkeypatch.setattr(sw.subprocess, "run", fake)
    sw.USE_CACHE = False
    sw._CACHE.clear()
    sw.judge_schema(str(schema), tmp_path, 6)
    sw.judge_schema(str(schema), tmp_path, 6)
    assert len(seen) == 2 and seen[0] != seen[1]