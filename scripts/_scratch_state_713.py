"""One-off: rewrite the header block of auto-state-agi.md for RSI round 712-713."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 16:40
docs_cursor: 713
band_cursor: RSI 712 用 1665000 与 1675000（各 48 块）；轴 A 下一空窗 1659800 起
running: 无
round_line: axisA（本轮 owner 指定做 RSI；下一轮回轴 A）
next_axisA: 714A 补 707 遗留：farthest|0.30|h1.5 对 cells，sparse_8 与 sparse_mid6 各 48 块（姿态是否随世界翻转）
next_rsi: 714 引擎 v2——中介换成状态量（energy@60 / e_min@60 / Δenergy），其余闸门不变；仍只写 proposal
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799、1645000–1647399、1655000–1659799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000、1665000–1669799、1675000–1679799
running_axisA: 无
running_rsi: 无
last_axisA: docs/709（检索备忘）
last_rsi: docs/713（本轮，引擎 v1/v1.1：0/3，提案撤回）
blocking: ①引擎 v1 靠特异性挡掉 dist/meals，cov 被方向一致性挡掉 → **0/3**；②W1 锚点前死亡两臂差 5.7pp（143 vs 121/384），B 环是条件样本；③活动量类中介全灭，下一步换状态量（energy@60）
last_blocks: 48（RSI，两世界）
last_mde: 见 JSON（A 环 cov 区间半宽 4.97）
last_verdict_word: 零链（713：0/3，方向不一致 + 非特异）
"""

SECTION = """## 本轮（712–713，RSI）要点

- 712 预注册：**因果链引擎 v1**——早窗口锚定（`step==60`）+ 出生点协变量 + **跨世界特异性**（W1 `sparse_8` 有效应 / W2 `sparse_short6` 无效应），2×2×48 块 = 1,536 命 9.2 s。
- 713：
  - 基线：W1 0.4844 → 0.5182；W2 0.8151 → 0.7604（与 694 方向一致）。锚点前死亡 W1 143/121，差 5.7pp。
  - `dist60`、`meals60` → **non_discriminating**（两世界都动）；`cov60` 过特异性但 **B 斜率为负**。
  - 补上**方向一致性**（A 符号 × B 符号 = 总效应符号）后 → 三条全灭：**0/3**，`chain_v1` 提案撤回。
  - 硬信息：早期覆盖 +6.99、路程 +1.59、餐数 −0.78；**增益不是"早期多探多吃"买来的**，矛头转向"决策节奏"。
- 引擎现在有三道闸：特异性、方向一致性、截断诊断。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（710–711，RSI）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
