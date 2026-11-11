"""Contract tests for docs/808: a preregistration must name the gaps it faces."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import avoidable_gap_check as ag  # noqa: E402


def make(tmp_path: Path, name: str, body: str) -> str:
    path = tmp_path / name
    path.write_text(body, encoding="utf-8")
    return str(path)


def test_missing_line_is_reported(tmp_path):
    p = make(tmp_path, "900_预注册_x.md", "# x\n\ntheory_id: none\n")
    row = ag.check_doc(p, {"C01", "C02"})
    assert row["status"] == "missing_line" and row["violations"]


def test_unknown_id_is_reported(tmp_path):
    p = make(tmp_path, "900_预注册_x.md", "theory_id: none\n\ngaps_considered: C99\n")
    row = ag.check_doc(p, {"C01", "C02"})
    assert row["status"] == "violation" and any("C99" in v for v in row["violations"])


def test_none_and_known_ids_pass(tmp_path):
    p_none = make(tmp_path, "901_预注册_a.md", "gaps_considered: none\n")
    p_ids = make(tmp_path, "902_预注册_b.md", "gaps_considered: C01, C02\n")
    kw = {"C01": ["恒等式"], "C02": ["Brier"]}
    assert ag.check_doc(p_none, {"C01", "C02"}, kw)["status"] == "ok"
    assert ag.check_doc(p_ids, {"C01", "C02"}, kw)["status"] == "violation"  # no keywords


def test_keyword_missing_is_reported(tmp_path):
    p = make(tmp_path, "903_预注册_c.md",
             "gaps_considered: C02\n\n本文只谈别的。\n")
    row = ag.check_doc(p, {"C02"}, {"C02": ["Brier", "逐命"]})
    assert row["status"] == "violation" and any("keyword_missing" in v for v in row["violations"])


def test_keyword_present_passes(tmp_path):
    p = make(tmp_path, "904_预注册_d.md",
             "gaps_considered: C02\n\n本文讨论逐命 Brier 的差别。\n")
    assert ag.check_doc(p, {"C02"}, {"C02": ["Brier", "逐命"]})["status"] == "ok"
