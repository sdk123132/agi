"""One-off: rewrite the header block of auto-state-agi.md for RSI round 633-634."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 10:05
docs_cursor: 634
band_cursor: RSI 633 用 1367800–1387500 的 12 条带（各 1200 宽）；轴A 下一空窗 1360100 起；RSI 段 1235600–1247599 与 1339200–1340799 仍有余量
running: 无
round_line: rsi（本轮为 RSI；下一轮做 axisA）
next_axisA: 635 能效——逐命记行走距离/每步支出/每餐收益/空跑率，判 cells 是否「每单位能量走得更远」（唯一未被否掉的通道）
next_rsi: 635+ 记忆收口——排序表 624 否、疤痕 629 否、搬最优臂 634 代价可忽略但收益为零；定稿后转多值
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500（634 用 12 条）
running_axisA: 无
running_rsi: 无
last_axisA: docs/632（提交 db675bf）
last_rsi: docs/634（本轮）
blocking: 机制叙述待重写（628 起）：采集率否证、危险暴露否证；历史 docs 不改，等人裁
last_blocks: 12
last_mde: 0.0459–0.1803（634 各族 regret 的 MDE；两族空比较无 MDE）
last_verdict_word: 可保留（634：6/6 族 |regret| ≤ MDE，其中 2 族空比较 → 有效 4/4）
"""

SECTION = """## 本轮（633–634，RSI）要点

- 633 预注册：把 A 带最优臂搬到 B 带，量代价（regret）；判据 |regret| ≤ MDE 覆盖 ≥5/6 族。
- 634：**可保留**。9,216 命 48.3 s。regret −0.010 / −0.021 / −0.042 / −0.083，全部在 MDE 内；sparse_mid 与 sense_long 两族 A/B 同臂（空比较）。
- 与 624 合读：臂序不稳（τ 0.24–0.67）但搬错不亏 → **八条臂彼此靠得太近**，世界对「哪条臂更好」的信息本来就少。
- 含义：搬名字收益为零；躯体里该缝的是能产生差的东西（632 指向能效）。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（631–632，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
