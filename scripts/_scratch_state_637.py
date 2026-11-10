"""One-off: rewrite the header block of auto-state-agi.md for RSI closure round 637."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 11:40
docs_cursor: 637
band_cursor: 轴A 下一空窗 1364700 起；RSI 段 1339200–1340799、1367800–1387500 仍有余量
running: 无
round_line: rsi（本轮为 RSI；下一轮做 axisA）
next_axisA: 638 能量缓冲——逐命记最低能量/低于 10 的步数/最长低能量连段/饥饿前 30 步斜率（636 排除法给出的唯一剩余假设）
next_rsi: 638 多值——把存活换成小向量（能量余量/完整度/覆盖），先测同批臂在三维上是否分歧，再谈 lexicographic
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500
running_axisA: 无
running_rsi: 无
last_axisA: docs/636（提交 2c55536）
last_rsi: docs/637（本轮，收口）
blocking: 机制叙述待重写（628 起）：摄入、危险、选择、能效四通道均已否证；历史 docs 不改，等人裁
last_blocks: 0（637 为收口，无新数据）
last_mde: —
last_verdict_word: 收口（637：记忆三块皆否——624 序不稳、629 疤痕 0.45、634 搬臂收益为零）
"""

SECTION = """## 本轮（637，RSI）要点

- 收口：记忆三块（排序表 624 / 疤痕 629 / 搬最优臂 634）压成一页，正式定稿「记忆 = 0」。
- 共同原因：八条臂彼此太近——序不稳（τ 0.24–0.67）、搬错不亏（regret −0.010~−0.083）、疤痕把 6–7/8 条臂都判成病人。
- 准入条件（反推）：有方差、会被读、不靠平均；目前无一候选通过。
- 不写 configs；纯文档轮，无新种子。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（635–636，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
