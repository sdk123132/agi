"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 698-699."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 12:10
docs_cursor: 699
band_cursor: 轴A 698 用 1595000（48 块）；下一空窗 1599800 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 700 nearest+margin1.20（≈纯最近）对 margin0.20，判「值带是否做功」；48 块 3 臂约 5 s
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/699（本轮，H1/H2 双否）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①机制两条已排除（死亡边缘 affordability、每餐路费 efficiency），仍未识别；②唯一显著中介=首次进食提前 0.613 步；③「值带是否做功」待 700 判；④h1.5 去留仍未定（697 交互 MDE 0.074）
last_blocks: 48
last_mde: 0.086（died_far 占比差）/ 0.049（死时能量）
last_verdict_word: 双否（699：H1、H2 都不成立）
"""

SECTION = """## 本轮（698–699，轴 A）要点

- **底层读数**（`curiosity_exploration.py` L1540–1600）：`value = new_cells × rho × meal × h − steps × step_cost`；`thr = vmax − margin×max(1,|vmax|)`；`cells` 只挑 new_cells 最大（**不看步数/价值**），`nearest` 挑池内步数最少。
- 698 预注册两条由代码推出的假说；699 判决 **neither**：
  - H1 死亡边缘：死在远处占比 −0.037 [−0.141,+0.066]、死时能量 +0.347 [−0.141,+0.836] → **不成立**。
  - H2 每餐路费：0.6362 → 0.6650，+0.0288 [−0.0275,+0.0852]（方向相反）→ **不成立**。
  - 唯一显著：**首次进食提前 0.613 步 [−1.191,−0.034]**。
- 两处统计更正（都已出 `_b`）：697 的剂量形状（平局被字典序决定）、699 的每餐路费（每条命比值均值被 1 餐样本炸掉，首版误判 h2）。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（696–697，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
