"""docs/1358/1359: contract locks for scripts/prereg_criterion_gate.py.

Why this file exists: the gate was built in 1355 and fixed THREE times
(B1 RED-vs-not-GREEN, B2 relative --schema crash, B3 regression criteria applied to
external schemas) with ZERO test coverage. These locks pin all three plus four design
rules. docs/1359 additionally verifies each lock actually turns red on the matching
buggy variant -- a green test that stays green on the bug locks nothing.

The H8 detector lives in inbox/ (prototype area). If it is absent the tests SKIP
(environment dependency, not a code defect) and the skip is reported, never hidden.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts" / "prereg_criterion_gate.py"
DETECTOR = ROOT / "inbox" / "glm_h8_criterion_detector.py"
PY = ROOT / ".venv" / "Scripts" / "python.exe"

sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "inbox"))

if not DETECTOR.exists():
    pytest.skip("H8 detector prototype absent from inbox/", allow_module_level=True)

import prereg_criterion_gate as G  # noqa: E402


def _healthy_case(with_prov: bool = True) -> dict:
    v = [{"name": "a", "domain": {"kind": "interval", "lo": 0.0, "hi": 1.0}},
         {"name": "b", "domain": {"kind": "interval", "lo": 0.0, "hi": 1.0}}]
    case = {"criterion_id": "t_healthy", "variables": v, "preconditions": [],
            "precondition_provenance": [], "confirm_branch": "a - b >= 0.05",
            "expected": "healthy_reachable"}
    if with_prov:
        for x in v:
            x["provenance"] = "rate domain [0,1], structural"
        case["branch_provenance"] = "test fixture: a reachable rate-gap branch"
    return case


def _pathological_case() -> dict:
    c = _healthy_case()
    c["criterion_id"] = "t_patho"
    c["preconditions"] = ["a <= b"]
    c["precondition_provenance"] = "test fixture: dominance precondition"
    c["confirm_branch"] = "a - b >= 0.05"
    c["expected"] = "unreachable_always_false"
    return c


@pytest.fixture(scope="module")
def det():
    return G.load_detector()


# ---- L1: missing provenance must downgrade, never GREEN -----------------------
def test_l1_missing_provenance_downgrades_to_amber(det):
    r = G.judge_one(det, _healthy_case(with_prov=False))
    assert r["verdict"] == "healthy_reachable", "reachability itself is unchanged"
    assert r["gate_color"] == "AMBER", "missing provenance must NOT be GREEN"
    assert r["problems"], "the reason must be reported, not silently downgraded"
    full = G.judge_one(det, _healthy_case(with_prov=True))
    assert full["gate_color"] == "GREEN", "complete provenance stays GREEN"


# ---- L2: an empty schema must never pass --------------------------------------
def test_l2_empty_schema_never_green(det):
    r = G.judge_one(det, {"criterion_id": "t_empty"})
    assert r["gate_color"] != "GREEN"
    assert r["error"] is True and r["problems"]


# ---- L3: all four malformed mutations are caught ------------------------------
def test_l3_all_mutations_caught(det):
    cases = [_healthy_case(), _pathological_case()]
    muts = G.mutations(cases)
    assert len(muts) == 4, "mutation set must stay at four named kinds"
    for name, m in muts:
        r = G.judge_one(det, m)
        assert r["gate_color"] != "GREEN", f"mutation {name} passed silently"


# ---- L4 (B1 lock): AMBER-only healthy is NOT overblocking ---------------------
def test_l4_b1_amber_only_is_not_overblocking():
    a = {"mutations_all_caught": True, "pathological_all_red": True,
         "healthy_any_red": False, "all_matched": True, "n_pathological": 1}
    # B1 buggy implementation judged on `not healthy_all_green`; with all-AMBER
    # healthy rows that returned gate_overblocking. Correct behaviour:
    a["healthy_all_green"] = False
    assert G.verdict_of(a, True, regression=True) == "gate_built_advisory_only"
    a["healthy_any_red"] = True
    assert G.verdict_of(a, True, regression=True) == "gate_overblocking"


# ---- L5 (B3 lock): external all-healthy schema is not "unsafe" ----------------
def test_l5_b3_external_healthy_not_unsafe():
    a = {"mutations_all_caught": True, "pathological_all_red": False,
         "healthy_any_red": False, "all_matched": True, "n_pathological": 0,
         "healthy_all_green": True}
    v = G.verdict_of(a, True, regression=False)
    assert v == "criteria_screened_advisory", "external schema must not inherit H8 regression criteria"
    assert v != "gate_unsafe_do_not_use"


# ---- L6: regression mode must still demand pathological RED ------------------
def test_l6_regression_still_requires_pathological_red():
    a = {"mutations_all_caught": True, "pathological_all_red": False,
         "healthy_any_red": False, "all_matched": True, "n_pathological": 3,
         "healthy_all_green": True}
    assert G.verdict_of(a, True, regression=True) == "gate_unsafe_do_not_use"
    a["mutations_all_caught"] = False
    assert G.verdict_of(a, True, regression=True) == "gate_silent_pass_bug"
    assert G.verdict_of(a, False, regression=True) == "not_deterministic"


# ---- L7 (B2 lock): relative --schema must not crash ---------------------------
def test_l7_b2_relative_schema_runs(tmp_path):
    schema = ROOT / "configs" / "prereg_criteria_1356_dogfood.json"
    if not schema.exists():
        pytest.skip("dogfood schema absent")
    rel = "configs/prereg_criteria_1356_dogfood.json"
    out = tmp_path / "gate_rel.json"
    proc = subprocess.run(
        [str(PY), str(GATE), "--schema", rel, "--out", str(out)],
        cwd=str(ROOT), capture_output=True, text=True, timeout=180)
    assert proc.returncode == 0, f"relative --schema crashed: {proc.stderr[-400:]}"
    assert out.exists(), "product must be written"
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["verdict_mode"] == "external_schema"
    assert payload["verdict"] == "criteria_screened_advisory"