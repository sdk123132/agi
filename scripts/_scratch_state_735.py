"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 735."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-20 02:55
docs_cursor: 735
band_cursor: 轴A 735 未跑新带（审计）；下一空窗 1950000 起
running: 无
round_line: rsi（本轮做轴 A，下一轮回 RSI 736）
next_axisA: 736 建 results/comparison_registry.json（每条 delta 标 arm/control/anchor/question_id），只合并同 question_id，再重做族表
next_rsi: 736 复现两条链——6 条新带/世界（避开 1875–1905k、1920–1945k），判据见 docs/734 §6
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799、1645000–1647399、1655000–1659799、1705000–1709799、1715000–1719799、1745000–1749799、1755000–1759799、1785000–1789799、1795000–1799799、1805000–1809799、1835000–1839799、1845000–1849799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000、1665000–1669799、1675000–1679799、1685000–1689799、1695000–1699799、1725000–1729799、1735000–1739799、1765000–1769799、1775000–1779799、1815000–1819799、1825000–1829799、1855000–1859799、1865000–1869799、1875000–1877399、1880000–1882399、1885000–1887399、1890000–1892399、1895000–1897399、1905000–1907399、1920000–1922399、1925000–1927399、1930000–1932399、1935000–1937399、1940000–1942399、1945000–1947399
running_axisA: 无
running_rsi: 无
resources: **AC922 不得调用**（owner 2026-11-20 明示：要让其它任务在上面跑）。所有扫荡只在本机，workers ≤6；本机实测 61.6（1）/ 132.1（6）/ 140.9（12）/ 101.9（24）命每秒 → 百万级扫荡约 2 小时/次，不再指望远程加速。
last_axisA: docs/735（本轮，族表审计不可判）
last_rsi: docs/734（两条链首次过六闸，待复现）
blocking: ①**族表审计不可判**：`results/` 里同族 delta 混了不同臂/对照/锚点（sparse_8 k=102），合并后 τ=0.153（vs 同臂六带 τ=0）→ 是"混错了"的报警，不是科学结论；②根因：delta 没有「比较身份」（arm/control/question_id）；③736 建 comparison_registry.json 后重做；④4× 档全仓只有 1–3 条 delta，证据强度弱
last_blocks: 63 个文件扫描
last_mde: 不适用（审计轮）
last_verdict_word: 不可判（735：混合 delta，τ 报警）
"""

SECTION = """## 本轮（735，轴 A）要点

- 735 审计：`scripts/axisA_family_table.py` 扫 63 个 `results/axisA_*.json`，抽出 9 个族名下的 per-band delta 并做 DL 合并。
- **结论：不可判**。`sparse_8` 的 k=102 不是 102 次复现，而是不同臂/对照/锚点的混合；合并后 **τ=0.153**，而同臂六带 τ=0.000 → τ 是"混错了"的报警器。
- `sparse_mid6` k=69、τ=0.265 同理；`sparse_short5` 只有 **1 条**（single-band），4× 档整体只有 1–3 条 → 721/725 的结论证据强度**弱**。
- 修法（736）：每条 delta 记 `comparison {arm, control, anchor, question_id}`，只合并同 `question_id`。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（733–734，RSI）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
