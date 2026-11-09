"""One-off: rewrite the header block of auto-state-agi.md for the axis-A roll-up round.

Line-prefix based, so it does not depend on exact CJK punctuation matching.
"""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 01:20
docs_cursor: 616
band_cursor: 轴 A 剩 1234400–1235599（一段，仅够 12 块）；RSI 段 1235600–1247599 未用（下一对 1235600 / 1238000）
running: 无
round_line: axisA（本轮为轴 A；下一轮做 rsi）
next_axisA: 617 sense_long 测 farthest:0.10 与 safe（冻结语法，24 块；需新带段，从 1247600 起，先向人申请）
next_rsi: 617+ sparse_mid 的 S1>S2 24 块复判（RSI 段 1235600 起；不与轴 A 共用带）
band_axisA: 1223600–1235599（1223600–1234399 已被 RSI 610/611/613/615 消耗；剩 1234400–1235599 一段）
band_rsi: 1235600–1247599（未用）
running_axisA: 无
running_rsi: 无
last_axisA: docs/616（本轮）
last_rsi: docs/615（提交 cca25d0）
blocking: 无（轴 A 做 24 块需新带段；现剩一段只够 12 块）
last_blocks: 24
last_mde: 0.0516–0.1126（616 七个 24 块条目）
last_verdict_word: 显著优于（616：五族 24 块全过门；sense_long 低于可判门；P3 交互 12 块显著劣于）
"""

SECTION = """## 本轮（616，轴 A）要点

- 收口一页（docs/616）：五族效应 + 机制 + 边界 + P3 次可加 + v10 与回退。
- 数字全部从逐命行重算：`results/axisA_rollup_20261109_c.json`，最大偏差 4e-05；三族机制数无逐命行，已标「源文件汇总值」。
- P3：24 块上组合 +0.2552 < 单 cells +0.2865（差 −0.031 低于可判门）；12 块交互 −0.2083 [−0.3533,−0.0633] → 次可加。
- 下一轮属 RSI 线（round_line=axisA 已写回）。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    # drop any leftover standalone "next:" line inside the header block
    body = [l for l in lines[start:end + 1] if not l.startswith("next:")]
    assert body, "empty header"
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（614–615）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("rewrote header at lines %d-%d; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
