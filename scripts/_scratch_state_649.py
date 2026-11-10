"""One-off: rewrite the header block of auto-state-agi.md for RSI round 648-649."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 16:20
docs_cursor: 649
band_cursor: RSI 648 用 1444000–1474000 六个世界基座（每族 6 世界各 3 命）；轴A 下一空窗 1475000 起（严格 |s-u| ≥ 2400）
running: 无
round_line: rsi（本轮为 RSI；下一轮做 axisA）
next_axisA: 650 量「能量 < 35 时可见资源为 0 的步数占比」——判「提前吃」在这套感知下是否可能
next_rsi: 停（等底座决定）——记忆需世界带共享结构；三选一：固定布局族 / 布局先验 / 降为同世界重生
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800（探针 6 块）
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000
running_axisA: 无
running_rsi: 无
last_axisA: docs/647（提交 a855d6b）
last_rsi: docs/649（本轮）
blocking: **跨世界无共享空间结构**（649：0/6 族，r_same 0.011–0.110）——记忆要落地必须改世界底座（固定布局族 / 布局先验 / 降为同世界重生），属主口径级改动，等人裁；另 628 起机制叙述待重写
last_blocks: 6
last_mde: 0.065（648 块级参考；本设计判图间相关，用置换零分布定界）
last_verdict_word: 无共享结构（649：0/6 通过；同族跨世界相关全部低于 0.11，零点 0.02–0.03）
"""

SECTION = """## 本轮（648–649，RSI）要点

- 648 预注册：跨世界空间结构——6 族 × 6 世界 × 3 命，进餐点落 16×16 网格，比同族/异族相关与置换零分布。
- 649：**0/6 有共享结构**。108 命 2.2 s。r_same 0.011–0.110，r_cross 0.003–0.052，null95 0.021–0.032。
- 含义：世界每次重开都重抽布局 → 「记住食物在哪」在跨世界层面没有对象；真假记忆对照必然打平，且打平是正确结果。
- 处置：blocking——记忆要推进必须改世界底座（三选一），引擎与 perturbations 未动。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（646–647，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
