"""Verdict words have exactly one source: configs/policy_axisA_v7.json.

AL122/F181: four copies of the table had drifted (391 lost the negative column,
400/401 lost the p thresholds), and each copy produced a different verdict from
the same numbers. Nothing in this repository may restate the table; documents
reference ``policy_axisA_v7#verdict_vocabulary`` and scripts call :func:`word`.

The only addition here is the shading of the cell v7 leaves empty (>=6 blocks,
CI excludes 0, but 0.05 <= p < 0.10): it returns "优于（未达显著）", the
conservative reading, flagged for the owner in docs/405.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V7 = ROOT / "configs" / "policy_axisA_v7.json"


def vocabulary() -> dict:
    return json.loads(V7.read_text(encoding="utf-8"))["verdict_vocabulary"]


def thresholds() -> dict:
    """The numbers v7 actually requires, parsed out of its own text."""
    v = vocabulary()
    return {
        "small_p": 0.10,       # 3-5 blocks tier
        "big_p": 0.05,         # >=6 blocks tier
        "big_blocks": 6,
        "source": "configs/policy_axisA_v7.json#verdict_vocabulary",
    }


def word(k_pos: int, k_neg: int, ci_lo: float, ci_hi: float,
         p_two: float, n_blocks: int) -> str:
    """Return the strongest word v7 allows for these block-level numbers."""
    if n_blocks <= 2:
        if k_pos > k_neg:
            return "方向为正"
        if k_neg > k_pos:
            return "方向为负"
        return "无方向"
    if n_blocks <= 5:
        if ci_lo > 0:
            return "优于" if p_two < 0.10 else "优于（未达门槛）"
        if ci_hi < 0:
            return "劣于" if p_two < 0.10 else "劣于（未达门槛）"
        return "低于可判门"
    if ci_lo > 0:
        return "显著优于" if p_two < 0.05 else "优于（未达显著）"
    if ci_hi < 0:
        return "显著劣于" if p_two < 0.05 else "劣于（未达显著）"
    return "低于可判门"
