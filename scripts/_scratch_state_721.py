"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 720-721."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 19:50
docs_cursor: 721
band_cursor: 轴A 720 用 1745000（sparse_mid4）与 1755000（sparse_short4，各 48 块）；下一空窗 1760000 起
running: 无
round_line: rsi（本轮做轴 A，下一轮回 RSI 720=v3）
next_axisA: 722 同档第二个姿态——nearest|0.10|h1.0 对 cells，在 sparse_mid4 与 sparse_short4 各 48 块，看「负向」是否只属于该姿态；同时把 sparse_8_wide（8 资源×4× 间距）写成 L2 提案待批
next_rsi: 720 v3——锚点 20 登记 early_energy/early_meals（覆盖 1.000）+ B 闸改 IPW + F 闸阈值放宽到 0.15
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799、1645000–1647399、1655000–1659799、1705000–1709799、1715000–1719799、1745000–1749799、1755000–1759799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000、1665000–1669799、1675000–1679799、1685000–1689799、1695000–1699799、1725000–1729799、1735000–1739799
running_axisA: 无
running_rsi: 无
last_axisA: docs/721（本轮，族内特例收窄到 8 资源档）
last_rsi: docs/719（v2：9/9 selection_warning）
blocking: ①「族内特例」现有一个可写的位置：资源数 8 + 默认间距；6 资源（1×/4×）与 12 资源（1×/4×）全部不成立或为负；②8 资源 × 4× 间距这一族不存在 → 资源数与间距未完全正交，不能归因「因为 8 资源」；③sparse_mid4 −0.0703（显著）与 sparse_short4 −0.0469 → 该姿态在 4× 间距下主动有害
last_blocks: 48（两族）
last_mde: 0.0485（mid4）/ 0.0477（short4）
last_verdict_word: 族内特例（721：0/2，边界收窄到 8 资源档）
"""

SECTION = """## 本轮（720–721，轴 A）要点

- 720 预注册：固定间距 4×，只让资源数变——`sparse_mid4`（12 资源，带 1745000）与 `sparse_short4`（6 资源，带 1755000），同一姿态 `nearest|0.20|h1.5` 对 `cells`，各 48 块，1,536 命 9.1 s。
- 721 判决 **`two_coordinate_specific`（0/2）**：
  - `sparse_mid4`：0.8411 → 0.7708，Δ **−0.0703 [−0.1188,−0.0219]**（显著更差），MDE 0.0485；
  - `sparse_short4`：0.7188 → 0.6719，Δ −0.0469 [−0.0946,+0.0008]（低于可判门），MDE 0.0477。
- 边界表（跨 5 个族）：6 资源 1×/4× 不成立、8 资源 1× **+0.084**、12 资源 1×/4× 不成立或显著为负 → **只有 8 资源那一档站住**。
- 诚实缺口：引擎里没有 8 资源 × 非默认间距的族，资源数与间距未正交，不能写「因为 8 资源」。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（718–719，RSI）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
