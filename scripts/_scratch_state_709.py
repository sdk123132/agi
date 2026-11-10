"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 707-709."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 15:05
docs_cursor: 709
band_cursor: 轴A 707 用 1645000（24 块，搜索）与 1655000（48 块，确认）；下一空窗 1659800 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 710 「同一把键、两个方向」——farthest|0.30|h1.5 对 cells，sparse_8 与 sparse_mid6 各 48 块，判姿态是否随世界翻转
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799、1645000–1647399、1655000–1659799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/709（检索备忘，因果链框架现状）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①sparse_mid6 上 cells 仍是局部最优，但 30 姿态差异被高天花板压缩（0.85–0.90）；②Q2（nearest 是否占前 6）k=3 → 按预注册不可判；③**同一把键两族反向**：farthest 在 sparse_mid6 排第 1、在 sparse_8 是最差（703 −0.1432）；④机制原因仍未识别
last_blocks: 48（确认段）/ 24（搜索段）
last_mde: 0.0323–0.0440（708 确认段）
last_verdict_word: 局部最优（708：cells 在 sparse_mid6 仍是局部最优；Q2 不可判）
"""

SECTION = """## 本轮（707–709，轴 A）要点

- 707 预注册：把 705 的两段式挖掘搬到 `sparse_mid6`（擂主 `cells`），并预注册 Q1（能否打过擂主）+ Q2（前 6 名里 nearest 的个数）。
- 708：
  - 第一段（1645000，5,760 命 43.6 s）：`cells` 排 **21/30**（0.8438），第 1 名 `farthest|0.30|h1.5` 0.8854。
  - 第二段（1655000，48 块）：`farthest|0.30|h1.5` **−0.0312** [−0.0752,+0.0127]；`nearest|0.10|h1.0` **+0.0156** [−0.0167,+0.0479] → **`cells_is_local_best`**。
  - **Q2 k=3 → 不可判**（预注册写死：k≥5 / k≤2 / 中间不可判）。
  - 硬发现：**`farthest` 在 `sparse_mid6` 排第 1，在 `sparse_8` 是最差（−0.1432）** → 同一把键两族反向。
- 709 检索备忘：因果链框架分三层——理论（成熟）、工具（DoWhy/EconML/CausalNex/gCastle/Tetrad，今天能用）、**自动因果链（没有成熟方案）**；LLM 一侧的关键证据：Causal Parrots（2308.13067）、Corr2Cause、CLadder（2312.04350）、CARL-GT（2412.17970）、综述 2409.09822、2510.07231、2602.02983。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（705–706，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
