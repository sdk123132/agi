"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 702-703."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 13:15
docs_cursor: 703
band_cursor: 轴A 702 用 1615000（48 块）；下一空窗 1619800 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 704 收口这一支：把「地板必需(701) / 短途必需(702) / h1.5 单独为零(697) / 死亡侧与路费双否(699) / 族内特例(695)」写成一页收口 + 论文措辞限制
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/703（本轮，短途必需）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①规则形状已定：值地板 + 地板内最短（两个都必需）；②「为什么短途有用」仍未识别（死亡侧、路费都已排除）；③h1.5 单独为零、去留未定（交互 MDE 0.074）；④「地板单独够不够」需 margin1.20×farthest，未跑；⑤跨族 0/5（族内特例）
last_blocks: 48
last_mde: 0.0747（near − far）
last_verdict_word: 地板加短途（703：near − far +0.1745 [+0.0997,+0.2492]，far − base −0.1432）
"""

SECTION = """## 本轮（702–703，轴 A）要点

- 702 预注册：同一 0.20 地板内，`farthest` 对 `nearest`，48 块，带 1615000。
- 703：**`floor_and_shortness`**。
  - 存活：base 0.4948｜near 0.5260｜far **0.3516**。
  - near − far **+0.1745 [+0.0997,+0.2492]**（MDE 0.0747，32/48）。
  - far − base **−0.1432 [−0.2102,−0.0763]** → **挑远的一头在主动赔**。
  - near − base +0.0312 [−0.0255,+0.0880]（本带是弱带）。
- 机制三要素齐了：地板必需（701）、短途必需（702）、h1.5 单独为零（697）；死亡侧与路费双否（699）；跨族 0/5（695）。
- v17 不动。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（700–701，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
