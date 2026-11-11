"""Contract tests for docs/749: a pre-registration at or after 749 must name its theory id.

The rule exists because docs/746 could only measure coverage 0.33 after the fates were known.
These tests pin the four shapes that must fail, the three that must pass, and the two
exemptions (history <=748, and result documents) so a later loosening of the regex cannot
silently turn the gate into a rubber stamp.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import design_check  # noqa: E402

BODY = "# stub\n\nMDE: not applicable, this stub runs zero lives.\n\n"


def make(tmp_path: Path, name: str, extra: str = "") -> Path:
    path = tmp_path / name
    path.write_text(BODY + extra, encoding="utf-8")
    return path


def theory_issues(path: Path) -> list:
    return [issue for issue in design_check.check(path) if issue[0] == "THEORY-ID"]


def test_missing_line_fails(tmp_path):
    assert len(theory_issues(make(tmp_path, "749_预注册_x.md"))) == 1


def test_empty_value_fails(tmp_path):
    assert len(theory_issues(make(tmp_path, "749_预注册_x.md", "theory_id:\n"))) == 1


def test_tbd_fails(tmp_path):
    assert len(theory_issues(make(tmp_path, "750_预注册_x.md", "theory_id: TBD\n"))) == 1


def test_uppercase_none_fails(tmp_path):
    assert len(theory_issues(make(tmp_path, "749_预注册_x.md", "theory_id: None\n"))) == 1


def test_none_passes(tmp_path):
    assert theory_issues(make(tmp_path, "751_预注册_x.md", "theory_id: none\n")) == []


def test_p_id_passes(tmp_path):
    assert theory_issues(
        make(tmp_path, "752_预注册_x.md", "theory_id: P5_transport_consistency\n")) == []


def test_short_p_id_passes(tmp_path):
    assert theory_issues(make(tmp_path, "752_预注册_x.md", "theory_id: P6\n")) == []


def test_note_line_does_not_count_as_the_id(tmp_path):
    assert len(theory_issues(
        make(tmp_path, "752_预注册_x.md", "theory_id_note: P5 is only mentioned here\n"))) == 1


def test_history_is_exempt(tmp_path):
    assert theory_issues(make(tmp_path, "744_预注册_x.md")) == []


def test_result_document_is_not_checked(tmp_path):
    assert theory_issues(make(tmp_path, "750_结果_x.md")) == []

def cite_issues(path: Path) -> list:
    return [issue for issue in design_check.check(path) if issue[0] == "CITE-UNRECOMPUTABLE"]


def test_citing_unrecomputable_median_fails(tmp_path):
    """docs/828: a new document that leans on 791's median must carry the warning."""
    p = make(tmp_path, "828_预注册_x.md",
             "theory_id: none\n\n引用 docs/791 的中位数作为风险描述。\n")
    assert len(cite_issues(p)) == 1


def test_citing_unrecomputable_with_warning_passes(tmp_path):
    p = make(tmp_path, "828_预注册_y.md",
             "theory_id: none\n\n引用 docs/791 的中位数，但标注 不可复算（块级向量未落盘）。\n")
    assert cite_issues(p) == []


def test_citing_without_distribution_words_passes(tmp_path):
    """Talking about 791 for something other than its distribution is not a violation."""
    p = make(tmp_path, "828_预注册_z.md",
             "theory_id: none\n\ndocs/791 的判决词是 decision_value_undecidable。\n")
    assert cite_issues(p) == []


def test_history_is_exempt(tmp_path):
    p = make(tmp_path, "827_结果_x.md",
             "theory_id: none\n\n引用 docs/791 的中位数。\n")
    assert cite_issues(p) == []
