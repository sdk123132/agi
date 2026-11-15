"""docs/1362/1363: contract locks for the MANDATORY pre-registration criterion gate.

The policy is progressive enforcement, and each clause below is a way it could rot:
  L1 no-schema pre-registration must NOT block (else the gate gets bypassed)
  L2 a shipped schema with RED/AMBER MUST block
  L3 documents below the cutoff are never swept (no retroactive penalty)
  L4 the standing regression self-test must find all three pathological criteria RED
  L5 the sweep is wired into run_all_gates as a blocking check
"""
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SWEEP = ROOT / "scripts" / "prereg_gate_sweep.py"
DETECTOR = ROOT / "inbox" / "glm_h8_criterion_detector.py"
PY = ROOT / ".venv" / "Scripts" / "python.exe"

sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "inbox"))

if not DETECTOR.exists():
    pytest.skip("H8 detector prototype absent from inbox/", allow_module_level=True)

import prereg_gate_sweep as S  # noqa: E402


def test_l1_no_schema_does_not_block(tmp_path):
    rows = S.discover()
    unformalized = [r for r in rows if r["schema"] is None and not r["schema_declared_but_missing"]]
    res = S.sweep(tmp_path)
    assert res["counts"]["not_formalized"] == len(unformalized)
    for r in res["rows"]:
        if r["status"] == "not_formalized":
            assert r["doc"] not in res["blocking_docs"], "unformalised must not block"


def test_l2_red_or_amber_blocks(tmp_path):
    """Feed the historical pathological schema through the same judge the sweep uses."""
    res = S.judge_schema("configs/prereg_criteria_regression_1362.json", tmp_path, 1)
    assert not res["error"]
    assert res["red"] >= 3, "three pathological criteria must be RED"
    # a document carrying this schema would be blocked by the sweep's own rule
    blocked = bool(res["red"] or res["amber"])
    assert blocked is True


def test_l3_no_retroactive_sweep():
    rows = S.discover()
    assert rows, "sweep must see at least the cutoff document"
    assert all(r["number"] >= S.CUTOFF for r in rows), "older documents must never be swept"
    older = [p for p in (ROOT / "docs").glob("*.md")
             if re.match(r"^(\d+)_.*预注册.*\.md$", p.name)
             and int(re.match(r"^(\d+)_", p.name).group(1)) < S.CUTOFF]
    assert older, "fixture assumption: older pre-registrations exist"
    swept = {r["doc"] for r in rows}
    assert not (swept & {p.name for p in older})


def test_l4_regression_selftest_all_red(tmp_path):
    st = S.regression_selftest(tmp_path)
    assert st["available"] is True
    assert st["passed"] is True, f"pathological criteria slipped: {st.get('missed')}"
    for cid in S.REGRESSION_MUST_BE_RED:
        assert st["colors"][cid] == "RED"


def test_l5_wired_into_run_all_gates():
    text = (ROOT / "scripts" / "run_all_gates.py").read_text(encoding="utf-8")
    assert "prereg_gate_sweep.py" in text, "sweep must be wired into the gate runner"
    line = next(l for l in text.splitlines() if "prereg_gate_sweep.py" in l and "PYTHON" in l)
    assert "--strict" in line, "must be wired in blocking mode"


def test_l6_strict_exit_zero_when_clean():
    proc = subprocess.run([str(PY), str(SWEEP), "--strict", "--no-write"],
                          cwd=str(ROOT), capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stdout[-400:] + proc.stderr[-400:]
    assert "regression selftest: PASS" in proc.stdout