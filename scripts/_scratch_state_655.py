"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 654-655."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 19:10
docs_cursor: 655
band_cursor: 轴A 654 用 1495400（24 块，1495400–1497799）；下一空窗 1497800 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 线按 owner 指示暂停**）
next_axisA: 656 扫乐观幅度——成本先验 0.4/0.5/0.6/0.75/1.0 五档，看存活曲线是否有峰
next_rsi: **停**（owner 指示）——无任务；649 底座三选一未裁
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停中）
running_axisA: 无
running_rsi: 无
last_axisA: docs/655（本轮）
last_rsi: docs/649（提交 230c9a3，线已停）
blocking: ①跨世界无共享空间结构（649）——记忆落地须改底座，等人裁；②机制叙述待重写（628 起）；③乐观成本先验（655）若成立需登记，不并入旧结论
last_blocks: 24
last_mde: 0.032–0.229（655 各差）
last_verdict_word: 否证（655：物理携带 C 输给半价 B −0.229/−0.229/−0.156；B 反超真相 +0.16~+0.23）
"""

SECTION = """## 本轮（654–655，轴 A）要点

- 654 预注册：把物理拿走——智能体只看估计的 step_cost（A 精确 / B 半价 / C 携带 / D 1.5×）。
- 655：**携带否证**，但拿到更强的结果。
  - 装置更正：实测物理曾算成 3.5（移动步已含被动，重复计入）；修正后实测 2.5，C 与 A **逐位相同**（A−C = 0.000）。
  - **B（以为路费半价）三族全胜真相**：+0.229 / +0.229 / +0.156；D（1.5×）明显更差。
  - 判决：预注册要求 C 同时胜 B 与 D，实际 C 输 B → 否证。
- 含义：底层物理一条命就学准，携带无增量；有价值的是**乐观的成本先验**（与 docs/95–96 的价值乐观同向、作用点不同，未并入旧结论）。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（652–653，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
