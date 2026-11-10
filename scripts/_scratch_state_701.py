"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 700-701."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 12:45
docs_cursor: 701
band_cursor: 轴A 700 用 1605000（48 块）；下一空窗 1609800 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 702 farthest-in-band（池内步数最多 + 0.20 带）对 nearest-in-band，判「近」与「带」是否都要；48 块 3 臂约 5 s
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/701（本轮，值带必需）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①机制已识别到「规则形状」：值地板（margin）是必需项，纯就近（margin 1.20）点估计反而低于 cells（−0.057）；②「为什么近优里挑近的更好」仍未识别（699 已排除死在半路/省路）；③「近」与「带」是否都要待 702；④h1.5 去留仍未定（697 交互 MDE 0.074）
last_blocks: 48
last_mde: 0.0606（band − pure）
last_verdict_word: 值带必需（701：band − pure +0.1224 [+0.0618,+0.1830]）
"""

SECTION = """## 本轮（700–701，轴 A）要点

- 700 预注册：`margin=0.20`（v17）对 `margin=1.20`（≈纯最近）对 `cells`，48 块，带 1605000，1,152 命 4.0 s。
- 701：**`band_necessary`**。
  - 存活：base 0.4792｜band 0.5443｜pure 0.4219。
  - band − pure **+0.1224 [+0.0618,+0.1830]**（MDE 0.0606，29/48 为正）。
  - pure − base **−0.0573 [−0.1267,+0.0121]**（方向为负）→ **纯就近比不过 `cells`**。
- 机制压缩：不是"挑最近的"，也不是"挑最值的"，是**"近优里挑最便宜的"**（satisficing）；地板放松到 0.30 已掉到 +0.026，放松到 1.20 变负。
- v17 不动（本轮只判机制归属）。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（698–699，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
