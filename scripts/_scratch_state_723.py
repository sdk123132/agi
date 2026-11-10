"""One-off: rewrite the header block of auto-state-agi.md for RSI round 722-723."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 20:35
docs_cursor: 723
band_cursor: RSI 722 用 1765000（W1）与 1775000（W2，各 48 块）；轴 A 下一空窗 1659800 起
running: 无
round_line: axisA（本轮做 RSI，下一轮回轴 A）
next_axisA: 722 同档第二姿态——nearest|0.10|h1.0 对 cells，sparse_mid4 与 sparse_short4 各 48 块；并把 sparse_8_wide（8 资源×4×）写成 L2 提案待批
next_rsi: 724 E 闸升级——把「是否也过」改成「过得多好」：记录 Δ_specificity 并要求 W1 幅度显著大于 W2 或方向相反
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799、1645000–1647399、1655000–1659799、1705000–1709799、1715000–1719799、1745000–1749799、1755000–1759799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000、1665000–1669799、1675000–1679799、1685000–1689799、1695000–1699799、1725000–1729799、1735000–1739799、1765000–1769799、1775000–1779799
running_axisA: 无
running_rsi: 无
last_axisA: docs/721（族内特例收窄到 8 资源档）
last_rsi: docs/723（本轮，v3：0/11；early_reserve 过 A/B/C/D 但 E 否）
blocking: ①`early_reserve`（第 20 步能量）是迄今最像机制的候选：A +4.43 [0.68,8.17]、B +0.0081（ESS 768），但**两世界都过 → 判普适关系，不是机制**；②中介量的符号随世界翻转（W1 +4.43 / W2 负），而存活符号不翻转——两件事可同时成立；③v2 的 0.05 硬拦在本批数据上会全灭（缺口只有 0.042/0.039），阈值已按 722 放宽到 0.15
last_blocks: 48（两世界）
last_mde: 0.0622（W1）/ 0.0506（W2）
last_verdict_word: 零链（723：0/11，唯一幸存者被判 non_discriminating）
"""

SECTION = """## 本轮（722–723，RSI）要点

- 722 预注册框架 v3：锚点 20 登记 `early_reserve`/`early_intake`；B 闸改 **IPW**（w=1/p，截断 5）；F 闸硬拦阈值 0.05 → **0.15**（0.05–0.15 只标记不拦）。
- 723 首跑（1,536 命 9.9 s）：
  - W1 0.4870 → 0.5234（+0.0365 [−0.0257,+0.0986]，MDE 0.0622）；W2 0.7891 → 0.7656（−0.0234 [−0.0740,+0.0271]）。
  - 覆盖：锚点 20 两臂均 1.000；60 缺口 0.042；180 缺口 0.039 → **F 闸一条没拦**（0.05 阈值在本批会全灭）。
  - **0/11**。唯一过 A/B/C/D 的是 `early_reserve`（A +4.43 [0.68,8.17]、B +0.0081、ESS 768），但 **E 闸否决**：同一链在 W2 也全过 → `non_discriminating`。
  - 已知：第 20 步两臂**确实分开**（且 W2 里方向相反）→ 中介随世界翻转、存活不翻转。
- 教训：E 闸是最锋利的一把；没有它 `early_reserve` 会被当成"机制找到了"。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（720–721，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
