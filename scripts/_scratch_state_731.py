"""One-off: rewrite the header block of auto-state-agi.md for RSI round 730-731."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-20 00:05
docs_cursor: 731
band_cursor: RSI 730 用 1855000（W1）与 1865000（W2，各 48 块）；轴 A 下一空窗 1870000 起
running: 无
round_line: axisA（本轮做 RSI，下一轮回轴 A）
next_axisA: 730 元分析——把 731 的 pooled +0.103 [+0.069,+0.137] 写成报告规范（τ 与带数必须同报），并把六带极差与 τ 的关系讲清
next_rsi: 732 A 闸改跨带合并（pooled Δ_mediator），解开「效应门控」：单带 A 不过但多带同向时可检出
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799、1645000–1647399、1655000–1659799、1705000–1709799、1715000–1719799、1745000–1749799、1755000–1759799、1785000–1789799、1795000–1799799、1805000–1809799、1835000–1839799、1845000–1849799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000、1665000–1669799、1675000–1679799、1685000–1689799、1695000–1699799、1725000–1729799、1735000–1739799、1765000–1769799、1775000–1779799、1815000–1819799、1825000–1829799、1855000–1859799、1865000–1869799
running_axisA: 无
running_rsi: 无
last_axisA: docs/729（交互不可判）
last_rsi: docs/731（本轮，D 闸修好；pooled +0.103 [+0.069,+0.137]）
blocking: ①**`sparse_8` 规则首次有误差条**：5 带 DL 合并 +0.103 [+0.069,+0.137]，τ=0（未检出带间异质），1554600 缺区间被排除；②D 闸改造成功：本轮 0/11 全部断在 A/B，**不再断在 D**；③教训：中介检验被效应大小门控（本带总效应 +0.0443 < MDE → 两臂锚点状态分不开）；④下一轮 732：A 闸改跨带合并
last_blocks: 48（两世界）
last_mde: 见 JSON（W1 总效应 +0.0443 [−0.0168,+0.1053]）
last_verdict_word: 基准可判（731：pooled 决定方向；0/11 断在 A/B）
"""

SECTION = """## 本轮（730–731，RSI）要点

- 730 预注册：D 闸改用 **DerSimonian–Laird 合并**（带为独立单位），三态判定（consistent / inconsistent / **undecidable_no_pooled_effect**）。
- 731 结果：
  - **合并基准：+0.103 [0.069, 0.137]，τ=0，k=5**（1554600 无区间被排除）→ 这是 `sparse_8` 规则**第一个真正的误差条**（此前只有"六带均值 +0.084"）。
  - W1 0.4948 → 0.5391（+0.0443 [−0.0168,+0.1053]）；W2 0.8490 → 0.7708（**−0.0781 [−0.1222,−0.0341]**）。
  - **0/11**，但断点从 D 搬到 A（9 条）/B（2 条）→ 装置问题解决后，剩下的失败才关于中介本身。
- 新教训进 blocking：**中介检验被效应门控**（本带总效应低于 MDE，锚点状态自然分不开）。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（728–729，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
