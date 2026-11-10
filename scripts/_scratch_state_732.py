"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 732."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-20 00:45
docs_cursor: 732
band_cursor: 轴A 732 未跑新带（收口）；下一空窗 1870000 起
running: 无
round_line: rsi（本轮做轴 A，下一轮回 RSI 732）
next_axisA: 734 族表审计——扫 results/ 把每个族聚合成 k/pooled/CI/τ，单带族标 single-band，产出带区间的族表
next_rsi: 732 A 闸改跨带合并（pooled Δ_mediator），解开「效应门控」
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799、1645000–1647399、1655000–1659799、1705000–1709799、1715000–1719799、1745000–1749799、1755000–1759799、1785000–1789799、1795000–1799799、1805000–1809799、1835000–1839799、1845000–1849799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000、1665000–1669799、1675000–1679799、1685000–1689799、1695000–1699799、1725000–1729799、1735000–1739799、1765000–1769799、1775000–1779799、1815000–1819799、1825000–1829799、1855000–1859799、1865000–1869799
running_axisA: 无
running_rsi: 无
resources: **AC922 不得调用**（owner 2026-11-20 明示：要让其它任务在上面跑）。所有扫荡只在本机，workers ≤6；本机实测 61.6（1）/ 132.1（6）/ 140.9（12）/ 101.9（24）命每秒 → 百万级扫荡约 2 小时/次，不再指望远程加速。
last_axisA: docs/732（本轮，报告规范）
last_rsi: docs/731（D 闸修好；pooled +0.103）
blocking: ①**报告规范已定**：pooled + CI + k + τ 必须同报，缺区间带不得入池，单带族标 single-band；②`sparse_8` 规则现值 **+0.1033 [+0.0694,+0.1373]**，k=5，τ=0，I²=0，Q=2.498；③六带极差 0.1354 但典型带 SE 0.040 → 极差大 ≠ 异质性大；④达到半宽 0.03 需 **7 条带**、0.02 需 **16 条带**（带数与块数不可互换）；⑤AC922 已关闭（owner 借用）
last_blocks: 不适用（收口轮）
last_mde: 不适用
last_verdict_word: 规范（732：pooled +0.1033，k=5，τ=0）
"""

SECTION = """## 本轮（732，轴 A）要点

- 收口 `docs/732_收口_轴A_报告规范.md`：数字由 `scripts/axisA_report_spec.py` 从既有结果算出 → `results/axisA_report_spec_20261119.json`。
- 关键值：**pooled +0.1033 [+0.0694,+0.1373]，k=5，τ=0，I²=0，Q=2.498（df=4）**；六带极差 0.1354，典型带 SE 0.0402。
- 结论：极差大 ≠ 异质性大（Q 未超临界）；要更窄区间需**加带**：半宽 0.03 → 7 带，0.02 → 16 带；带数与块数不可互换。
- 规范四条：报 pooled+CI；报 k 与 τ；缺区间带不入池；单带族标 `single-band`。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（730–731，RSI）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
