"""One-off: rewrite the header block of auto-state-agi.md for RSI round 736-737."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-20 03:40
docs_cursor: 737
band_cursor: RSI 736 用 W1 1955000–1980000、W2 1985000–2010000（各 6 带 × 24 块）；轴 A 下一空窗 2015000 起
running: 无
round_line: axisA（本轮做 RSI，下一轮回轴 A）
next_axisA: 736 建 results/comparison_registry.json（每条 delta 标 arm/control/anchor/question_id），只合并同 question_id，再重做族表
next_rsi: 738 预测力检验——用 v6/v7/六带的 18 条 sparse_8 带，算带级 Δsurvival 与 Δenergy@20 的 Spearman，判链条是否可预测
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799、1645000–1647399、1655000–1659799、1705000–1709799、1715000–1719799、1745000–1749799、1755000–1759799、1785000–1789799、1795000–1799799、1805000–1809799、1835000–1839799、1845000–1849799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000、1665000–1669799、1675000–1679799、1685000–1689799、1695000–1699799、1725000–1729799、1735000–1739799、1765000–1769799、1775000–1779799、1815000–1819799、1825000–1829799、1855000–1859799、1865000–1869799、1875000–1877399、1880000–1882399、1885000–1887399、1890000–1892399、1895000–1897399、1905000–1907399、1920000–1922399、1925000–1927399、1930000–1932399、1935000–1937399、1940000–1942399、1945000–1947399、1955000–1957399、1960000–1962399、1965000–1967399、1970000–1972399、1975000–1977399、1980000–1982399、1985000–1987399、1990000–1992399、1995000–1997399、2000000–2002399、2005000–2007399、2010000–2012399
running_axisA: 无
running_rsi: 无
resources: **AC922 不得调用**（owner 2026-11-20 明示：要让其它任务在上面跑）。所有扫荡只在本机，workers ≤6；本机实测 61.6（1）/ 132.1（6）/ 140.9（12）/ 101.9（24）命每秒 → 百万级扫荡约 2 小时/次，不再指望远程加速。
last_axisA: docs/735（族表审计不可判）
last_rsi: docs/737（本轮，两条链复现成功）
blocking: ①**两条链跨带复现**（`early_reserve` +5.610→+6.534、`early_intake` +0.263→+0.334，六闸全过且落在一致性带内）→ `replicated`，proposal 已写（仍不动 policy）；②但复现≠机制，B 闸仍观察性；③W1 第 5 条带为 −0.094，带间非同质；④D 闸基准仍用旧带 +0.103
last_blocks: 24（每带）/ 6 带每世界
last_mde: 见 JSON（W1 总效应 +0.0356 [+0.0002,+0.0710]）
last_verdict_word: 复现（737：2/2 replicated）
"""

SECTION = """## 本轮（736–737，RSI）要点

- 736 预注册：换**全新 6 带/世界**（W1 1955k–1980k、W2 1985k–2010k），判两条链能否复现；判据=六闸重过 + `|Δa| ≤ 2·sqrt(se²+se²)`。
- 737 结果（4,608 命 23.0 s）：
  - W1 `sparse_8` 0.4852 → 0.5208（+0.0356 [+0.0002,+0.0710]，5/6 带为正，一条 −0.094）；
  - W2 `sparse_short6` 0.8516 → 0.8082（−0.0434 [−0.0651,−0.0217]）。
  - `early_reserve`：A +5.610 → **+6.534 [2.800,10.269]**，差 0.924 vs 带宽 3.259 → **replicated**；
  - `early_intake`：A +0.263 → **+0.334 [0.045,0.624]**，差 0.072 vs 0.297 → **replicated**。
  - proposal：`configs/selfloop_proposals/chain_replicated_20261120.json`（policy 未动）。
- 下一步 738：用 18 条带做**预测力检验**（带级 Δsurvival vs Δenergy@20 的 Spearman），这才区分"链条"与"两件都随带变的事"。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（735，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
