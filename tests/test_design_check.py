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

def symbol_issues(path: Path) -> list:
    return [issue for issue in design_check.check(path) if issue[0] == "SYMBOLS-LINE"]


def test_formula_without_symbols_line_fails(tmp_path):
    """docs/834: a new document that writes tau^2/k must say what tau and k are."""
    p = make(tmp_path, "834_预注册_x.md",
             "theory_id: none\n\n方差是 τ²/k + σ²/(k·m)。\n")
    assert len(symbol_issues(p)) == 1


def test_formula_with_symbols_line_passes(tmp_path):
    p = make(tmp_path, "834_预注册_y.md",
             "theory_id: none\n\nsymbols: τ=带间SD, σ=带内SD, k=条带数, m=每带块数\n\n"
             "方差是 τ²/k + σ²/(k·m)。\n")
    assert symbol_issues(p) == []


def test_unknown_symbol_key_fails(tmp_path):
    p = make(tmp_path, "834_预注册_z.md",
             "theory_id: none\n\nsymbols: w=某个没登记的量, k=条带数\n\n方差是 τ²/k。\n")
    assert len(symbol_issues(p)) == 1


def test_prose_mention_is_not_a_formula(tmp_path):
    p = make(tmp_path, "834_预注册_w.md",
             "theory_id: none\n\n这轮用了六个条带，也就是 k 条带。\n")
    assert symbol_issues(p) == []


def test_old_documents_are_exempt(tmp_path):
    p = make(tmp_path, "833_结果_x.md", "theory_id: none\n\n方差是 τ²/k。\n")
    assert symbol_issues(p) == []

def pool_issues(path: Path) -> list:
    return [issue for issue in design_check.check(path) if issue[0] == "POOL-CITE"]


def test_merged_delta_with_non_poolable_question_fails(tmp_path, monkeypatch):
    """docs/842: the registry says Q3_tier_4x is comparable, so it may not be summed."""
    monkeypatch.setattr(design_check, "REG_STATUS", {"Q3_tier_4x": "comparable"})
    p = make(tmp_path, "844_预注册_x.md",
             "theory_id: none\n\n把 Q3_tier_4x 的 delta 合并后得到 +0.01。\n")
    assert len(pool_issues(p)) == 1


def test_merged_delta_without_question_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(design_check, "REG_STATUS", {"Q3_tier_4x": "comparable"})
    p = make(tmp_path, "844_预注册_y.md",
             "theory_id: none\n\n把三族的 delta 合并后得到 +0.01。\n")
    assert len(pool_issues(p)) == 1


def test_merged_delta_with_poolable_question_passes(tmp_path, monkeypatch):
    monkeypatch.setattr(design_check, "REG_STATUS", {"Q9_stub": "poolable"})
    p = make(tmp_path, "844_预注册_z.md",
             "theory_id: none\n\n把 Q9_stub 的 delta 合并后得到 +0.01。\n")
    assert pool_issues(p) == []


def test_plain_delta_talk_is_not_a_merge_claim(tmp_path, monkeypatch):
    monkeypatch.setattr(design_check, "REG_STATUS", {"Q3_tier_4x": "comparable"})
    p = make(tmp_path, "844_预注册_w.md",
             "theory_id: none\n\nQ3_tier_4x 的两个族 delta 分别是 +0.01 与 +0.02。\n")
    assert pool_issues(p) == []
