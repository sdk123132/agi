"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 705-706."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 14:20
docs_cursor: 706
band_cursor: 轴A 705 用 1625000（24 块，搜索）与 1635000（48 块，确认）；下一空窗 1639800 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 707 把同一套两段式挖掘搬到 sparse_mid6（已知 cells +0.266），看「nearest 家族占前 6 名」是否随世界变化
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/706（本轮，30 姿态挖掘无更优）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①v17 在 30 个姿态里是局部最优（第一段排第 5，第二段 48 块两个候选全被打回，h2.0 显著更差）；②h1.5 **不该删**：同姿态 h1.0 −0.0417、h2.0 −0.0651（显著）→ horizon 只在 nearest 姿态内起作用；③机制原因仍未识别；④跨族仍 0/5
last_blocks: 48（确认段）/ 24（搜索段）
last_mde: 0.0423–0.0515（706 确认段）
last_verdict_word: 局部最优（706：30 姿态样本外全败）
"""

SECTION = """## 本轮（705–706，轴 A）要点

- 705 预注册：**两段式挖掘**——30 个姿态（6 pick × 3 margin × 3 horizon，去掉无意义的组合）+ v17 参照；第一段 24 块排序，第二段 48 块样本外确认，以 **v17 为擂主**。
- 706：
  - 第一段（1625000，5,760 命 17.5 s）：v17 排 **5/30**（0.5417），前 6 名全是 `nearest` 家族。
  - 第二段（1635000，48 块）：`h1.0` −0.0417 [−0.0932,+0.0098]；`h2.0` **−0.0651 [−0.1074,−0.0228]**（显著更差）→ **`v17_is_local_best`**。
  - 副产品：**`h1.5` 不该删**（h1.0/h2.0 都比它差），horizon 是"只在 nearest 姿态里起作用"的项。
- 方法论：第一段把 h1.0/h2.0 推到并列第一，只用 24 块就会错两次；48 块把它们打回。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（704，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
