"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 728-729."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 23:10
docs_cursor: 729
band_cursor: 轴A 728 用 1835000（sparse_8）与 1845000（sparse_mid4，各 48 块）；下一空窗 1850000 起
running: 无
round_line: rsi（本轮做轴 A，下一轮回 RSI 728）
next_axisA: 730 元分析（不跑新实验）——六带差值随机效应合并，给 pooled 估计 + 带间 SD(τ)，并反解"要几条带"
next_rsi: 728 v5——D 闸改用跨带合并效应（三态：consistent / inconsistent / undecidable_no_pooled_effect）
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799、1645000–1647399、1655000–1659799、1705000–1709799、1715000–1719799、1745000–1749799、1755000–1759799、1785000–1789799、1795000–1799799、1805000–1809799、1835000–1839799、1845000–1849799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000、1665000–1669799、1675000–1679799、1685000–1689799、1695000–1699799、1725000–1729799、1735000–1739799、1765000–1769799、1775000–1779799、1815000–1819799、1825000–1829799
running_axisA: 无
running_rsi: 无
last_axisA: docs/729（本轮，交互不可判）
last_rsi: docs/727（E2 通过但 D 闸前提失效）
blocking: ①**姿态×世界交互不可判**：I=−0.0052 [−0.0796,+0.0692]，MDE 0.0744 → 按预注册停止在这条线找交互；②这是第三次同类否证（708→717、725→729）；③根因是带间波动（本带 sparse_8 aggr 仅 +0.0026 vs 六带均值 +0.084），交互继承四份带间噪声；④下一步做元分析，把带间 SD 变成可报告的误差条
last_blocks: 48（两族）
last_mde: 0.0744（交互项）
last_verdict_word: 交互不可判（729：I −0.0052，区间跨 0）
"""

SECTION = """## 本轮（728–729，轴 A）要点

- 728 预注册：两姿态（aggr 0.20|h1.5、mild 0.10|h1.0）× 两族（`sparse_8` 带 1835000、`sparse_mid4` 带 1845000），各 48 块，**直接估交互项** `I = 姿态差(S8) − 姿态差(M4)`，2,304 命 14.8 s。
- 729 判决 **`interaction_undecidable`**：
  - `sparse_8`：cells 0.5078 / aggr 0.5104（+0.0026）/ mild 0.5260（+0.0182）；
  - `sparse_mid4`：cells 0.8125 / aggr 0.7917（−0.0208）/ mild 0.8021（−0.0104）；
  - **I = −0.0052 [−0.0796, +0.0692]，MDE 0.0744**。
- 第三次同类否证（708→717、725→729）：**停止在姿态×世界交互上继续挖**。
- 根因写清：本带 sparse_8 的 aggr 只有 +0.0026（六带均值 +0.084）→ 带间波动 0.08 量级，交互继承四份噪声。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（726–727，RSI）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
