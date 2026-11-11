"""docs/846 contract tests: the symbol gate must bite from 846 on, spare older documents,
and require `z` to say which quantile factor it means."""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import symbol_scan  # noqa: E402

FORMULA = "方差是 τ²/k + σ²/(k·m)。\n"


def doc(n, body):
    return (n, "%d_预注册_x.md" % n, "theory_id: none\n\n" + body)


def test_missing_symbols_line_is_a_violation():
    v = symbol_scan.scan_violations([doc(846, FORMULA)])
    assert [x["why"] for x in v] == ["no symbols: line"]


def test_declared_symbols_line_passes():
    body = "symbols: τ=带间SD, σ=带内SD, k=条带数, m=每带块数\n\n" + FORMULA
    assert symbol_scan.scan_violations([doc(846, body)]) == []


def test_old_documents_are_not_judged():
    assert symbol_scan.scan_violations([doc(845, FORMULA)]) == []


def test_z_must_name_its_value():
    body = "symbols: z=分位系数, k=条带数\n\n区间是 z·sd/√n。\n"
    v = symbol_scan.scan_violations([doc(846, body)])
    assert [x["why"] for x in v] == ["z declared without 1.96 or 2.571"]


def test_z_with_value_passes():
    body = "symbols: z=分位系数（2.571）, k=条带数\n\n区间是 z·sd/√n。\n"
    assert symbol_scan.scan_violations([doc(846, body)]) == []


def test_malformed_line_is_a_violation():
    body = "symbols: τ 带间SD\n\n" + FORMULA
    v = symbol_scan.scan_violations([doc(846, body)])
    assert [x["why"] for x in v] == ["malformed symbols: line"]
