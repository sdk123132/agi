"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 716-717."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 18:20
docs_cursor: 717
band_cursor: 轴A 716 用 1705000（sparse_8）与 1715000（sparse_mid6，各 48 块）；下一空窗 1659800 起
running: 无
round_line: rsi（本轮做了轴 A，下一轮回 RSI 716 号任务=锚点扩展；或按需改）
next_axisA: 718 同姿态复核——nearest|0.20|h1.5 对 cells，在 sparse_mid4 与 sparse_short4 各 48 块，给「族内特例」定边界
next_rsi: 716 锚点扩到 20/60/120/180，让框架自找「哪一步开始分开」；新增 late_reserve 链与切换率代理
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799、1645000–1647399、1655000–1659799、1705000–1709799、1715000–1719799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000、1665000–1669799、1675000–1679799、1685000–1689799、1695000–1699799
running_axisA: 无
running_rsi: 无
last_axisA: docs/717（本轮，无翻转）
last_rsi: docs/715（生物因果链框架 v1：0/6）
blocking: ①「同一把键随世界翻转」已被否：farthest 在 sparse_8 −0.1875（显著更差）、在 sparse_mid6 −0.0312（跨 0），两族是「很差 vs 略差」，不是反向；②707 的 first-stage 第 1 名两次独立复核都被打回（708 第二段 −0.0312；本轮同带 −0.0312）；③真正随世界变的只有增益大小（sparse_8 +0.084 vs 邻域 0/5），不是符号
last_blocks: 48（两族）
last_mde: 0.0580（sparse_8）/ 0.0331（sparse_mid6）
last_verdict_word: 无翻转（717：flip_half，实为「很差 vs 略差」）
"""

SECTION = """## 本轮（716–717，轴 A）要点

- 716 预注册：同一姿态 `farthest|m0.30|h1.5` 对 `cells`，两族各 48 块（`sparse_8` 带 1705000 / `sparse_mid6` 带 1715000），1,536 命 8.3 s。
- 717 判决 **`flip_half`**，实质是**无翻转**：
  - `sparse_8`：0.4922 → 0.3047，Δ **−0.1875 [−0.2455,−0.1295]**，MDE 0.0580，sign_p 0.0000；
  - `sparse_mid6`：0.8906 → 0.8594，Δ **−0.0312 [−0.0643,+0.0018]**，MDE 0.0331，sign_p 0.1338。
- **撤回 708 的「同一把键两族反向」**：两族是「很差 vs 略差」，不是反号。708 第二段 −0.0312 与本轮同带 −0.0312 是同一姿态的稳定复现。
- 真正随世界变的只有**增益大小**（sparse_8 +0.084；邻域五族 0/5），不是符号。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（714–715，RSI）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
