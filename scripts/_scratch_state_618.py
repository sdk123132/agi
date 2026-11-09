"""One-off: rewrite the header block of auto-state-agi.md for RSI round 617-618."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 02:10
docs_cursor: 618
band_cursor: RSI 617 用 1235600–1237999（训练）与 1238000–1240399（验证）；下一对 RSI 1240400 / 1242800；轴 A 剩 1234400–1235599 一段
running: 无
round_line: rsi（本轮为 RSI；下一轮做 axisA）
next_axisA: 617 sense_long 测 farthest:0.10 与 safe（冻结语法，24 块；需新带段，从 1247600 起，先向人申请）
next_rsi: 619 记忆第一块——只存「每族每臂采集率计数」，让选择器读它（不存均值、不存先验）
band_axisA: 1223600–1235599（1223600–1234399 已被 RSI 610/611/613/615 消耗；剩 1234400–1235599 一段）
band_rsi: 1235600–1247599（617 已用 1235600–1240399；下一对 1240400 / 1242800）
running_axisA: 无
running_rsi: 无
last_axisA: docs/616（提交 48a4ca1）
last_rsi: docs/618（本轮）
blocking: 无（轴 A 做 24 块需新带段；现剩一段只够 12 块）
last_blocks: 24
last_mde: 0.0682（618 探索族 S1−S2；主判空比较无 MDE）
last_verdict_word: 不可判（618：sparse_mid 主判空比较；探索族 −0.0677 低于可判门）
"""

SECTION = """## 本轮（617–618，RSI）要点

- 617 预注册：sparse_mid 的 S1>S2 用 24 块复判；含空比较止损条款。
- 618：**主判不可判（空比较）**——S1 与 S2 同选 nearest:0.25。探索族 sparse_mid6：−0.0677 [−0.1359,+0.0005]，MDE 0.0682 → 低于可判门。
- 三轮空比较 7/14 族：选择准则在这套语法上大多不可分辨 → 停支线，预算转记忆。
- 6,144 命，54.9 s；C1 0 失败；未落库。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（616，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
