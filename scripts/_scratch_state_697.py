"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 696-697."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 11:35
docs_cursor: 697
band_cursor: 轴A 696 用 1585000（48 块）；下一空窗 1589800 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 698 margin 0.17/0.20/0.23 三点加密（48 块）判 0.20 是否内部峰；若窗口确实窄则收口转 RSI/换世界
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/697（本轮，部件归因 carried_by_pick）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①sparse_8 的效应由 pick 携带（pick 主效应 +0.0482 [+0.0023,+0.0941]），horizon 单独为零（+0.0065），交互未测出（MDE 0.074）→ h1.5 去留未定，v17 不动；②剂量窄窗（仅 0.20 显著），形状判「内部峰」但两侧不显著，需 698 加密；③机制仍未识别（中介：走得更远 +5.30、覆盖更多 +17.86）
last_blocks: 48
last_mde: 0.0459（pick 主效应）/ 0.0744（交互）
last_verdict_word: 选择器携带（697：pick 显著、horizon 单独为零）
"""

SECTION = """## 本轮（696–697，轴 A）要点

- 696 预注册：**因果分解**，2×2 因子（pick × horizon）+ margin 剂量，48 块，带 1585000，3,456 命 11.7 s。
- 697：
  - **pick 主效应 +0.0482 [+0.0023,+0.0941]**（显著）；**horizon +0.0065 [−0.0267,+0.0397]**（零）；交互 +0.0286 [−0.0457,+0.1030]（未测出）。
  - both vs base +0.0547 [+0.0014,+0.1080]；pick vs base +0.0339（不显著）→ **单靠 pick 也不够稳，成对才显著**。
  - 剂量：0.10 +0.055 / 0.15 +0.008 / **0.20 +0.055（唯一显著）** / 0.25 +0.042 / 0.30 +0.026 → 内部峰（首版形状误判为 margin_irrelevant，已出 `_b` 更正）。
  - 中介（描述性）：coverage **+17.86**、dist **+5.30**（**走得更远**）、meals +4.25（ns）→ "少走冤枉路"直觉被否。
- 处置：**v17 不动**（交互分辨力不足，删 h1.5 属赌）。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（694–695，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
