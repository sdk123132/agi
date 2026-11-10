"""One-off: rewrite the header block of auto-state-agi.md for RSI round 718-719."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 19:10
docs_cursor: 719
band_cursor: RSI 718 用 1725000（W1）与 1735000（W2，各 48 块）；轴 A 下一空窗 1659800 起
running: 无
round_line: axisA（本轮做 RSI，下一轮回轴 A）
next_axisA: 718 同姿态复核——nearest|0.20|h1.5 对 cells，在 sparse_mid4 与 sparse_short4 各 48 块，给「族内特例」定边界
next_rsi: 720 v3——锚点 20 登记 early_energy/early_meals（覆盖 1.000）+ B 闸改 IPW + F 闸阈值放宽到 0.15
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799、1645000–1647399、1655000–1659799、1705000–1709799、1715000–1719799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000、1665000–1669799、1675000–1679799、1685000–1689799、1695000–1699799、1725000–1729799、1735000–1739799
running_axisA: 无
running_rsi: 无
last_axisA: docs/717（无翻转）
last_rsi: docs/719（本轮，v2：9/9 selection_warning）
blocking: ①第六道闸（截断缺口 > 0.05）把 9/9 全挡，**这不是机制结论，是装置结论**；②唯一缺口为 0 的锚点 20 没登记任何中介 → 框架把唯一可用锚点空着；③分离时间线：能量不单调（+5.46/−0.33/+3.99/−1.45），餐数单调下降（+0.26→−2.16）→ 候选一生吃得更少，第三次独立观测；④v3 需 IPW + 锚点 20 中介
last_blocks: 48（两世界）
last_mde: 0.0577（W1）/ 0.0389（W2）
last_verdict_word: 装置全挡（719：0/9，全 selection_warning）
"""

SECTION = """## 本轮（718–719，RSI）要点

- 718 预注册框架 v2：锚点 20/60/120/180、新增 `late_reserve`/`late_stress`/`turning`、新增**第六道闸**（两臂截断缺口 > 0.05 → `selection_warning`）。
- 719 首跑（1,536 命 7.9 s）：
  - W1 0.5208 → 0.5521（+0.0313 [−0.0265,+0.0890]，低于可判门）；W2 0.8698 → 0.8073（**−0.0625 [−0.1014,−0.0236]**，显著更差，与 694 同向）。
  - **9/9 全 `selection_warning`**：缺口 a60 0.0755、a120 0.0660、a180 0.0599；只有 a20 缺口 0.000。
  - 分离时间线：能量来回跳（+5.46/−0.33/+3.99/−1.45，**不单调**）；餐数单调下降 +0.26→−0.91→−1.42→**−2.16**。
- 两条装置缺陷已写进 blocking：闸太钝（0.05 在存活 0.53 的世界里必然触发）、唯一无偏差锚点（20）没登记中介。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（716–717，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
