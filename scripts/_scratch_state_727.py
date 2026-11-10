"""One-off: rewrite the header block of auto-state-agi.md for RSI round 726-727."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 22:25
docs_cursor: 727
band_cursor: RSI 726 用 1815000（W1）与 1825000（W2，各 48 块）；轴 A 下一空窗 1830000 起
running: 无
round_line: axisA（本轮做 RSI，下一轮回轴 A）
next_axisA: 726 两姿态×两族 2×2 交互——sparse_8 与 sparse_mid4，0.20|h1.5 与 0.10|h1.0 + cells，各 48 块，判据用交互项区间
next_rsi: 728 v5——D 闸改用跨带合并效应（三态：consistent / inconsistent / undecidable_no_pooled_effect）
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799、1645000–1647399、1655000–1659799、1705000–1709799、1715000–1719799、1745000–1749799、1755000–1759799、1785000–1789799、1795000–1799799、1805000–1809799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000、1665000–1669799、1675000–1679799、1685000–1689799、1695000–1699799、1725000–1729799、1735000–1739799、1765000–1769799、1775000–1779799、1815000–1819799、1825000–1829799
running_axisA: 无
running_rsi: 无
last_axisA: docs/725（温和姿态 0/3）
last_rsi: docs/727（本轮，E2 通过但 D 闸设计前提失效）
blocking: ①E2 定量闸按设计工作（early_reserve S=+12.43 [7.55,17.32] > 阈值 7.94；reserve S=+3.59 不过）；②**D 闸用单带总效应符号做基准，而带间符号会翻**（本带 −0.0026 [−0.0622,+0.0570]）→ 0/11 里两条真正的链都断在 D，这不是机制结论；③v5 改用跨带合并效应三态判定；④"无效应世界"也不空：W2 本带 −0.0833 [−0.1171,−0.0496]
last_blocks: 48（两世界）
last_mde: 0.0596（W1）/ 0.0338（W2）
last_verdict_word: 方向不可判（727：0/11，断点在 D；本带总效应低于 MDE）
"""

SECTION = """## 本轮（726–727，RSI）要点

- 726 预注册：E 闸升级为 **E2 定量**——`S = a_W1 − a_W2`，`se = sqrt(se1²+se2²)`，要求 S 区间不跨 0 **且** `|S| ≥ 2×MDE_max`；`chain_supported` 一律改写为 `chain_supported_pending_replication`。
- 727 首跑（1,536 命 7.7 s）：
  - W1 `sparse_8` 0.4688 → 0.4661，**总效应 −0.0026 [−0.0622,+0.0570]**（MDE 0.0596）→ **这一带没有效应**；
  - W2 `sparse_short6` 0.8464 → 0.7630，**−0.0833 [−0.1171,−0.0496]**（候选显著更差）。
  - **0/11**：`early_reserve`（A +5.95、B +0.0078、C 过、**E2 过**）断在 **D**（路径 +1 vs 总效应 −1）；`reserve` 断在 D 且 E2 也不过（S=3.59 < 5.01）；其余 9 条断在 A。
- 新缺陷进 blocking：**D 闸拿单带符号当方向基准**，而六带均值 +0.084、带宽 −0.003~+0.141 → v5 改跨带合并三态。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（724–725，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
