"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 688-689."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 09:10
docs_cursor: 689
band_cursor: 轴A 688 用 1538200（24 块）与 1545000（96 块，1545000–1554599）；下一空窗 1554600 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 690 把 sparse_8 的确认读成机制——查候选相对 cells 的覆盖/距离/最低能量/餐数四个中介
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/689（本轮，v15）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①**685 的「基线阶梯」已推翻**：sparse_short（基线 0.44）复现失败、sparse_mid（0.65）96 块转负 → 效果属 sparse_8 特殊结构，不是基线水平的函数；②机制未识别；③跨族仍 0/4（684）
last_blocks: 24（复现）/ 96（sparse_mid）
last_mde: 0.047–0.079（689）
last_verdict_word: 确认（689：sparse_8 +0.141 [0.076,0.205] 第三带；sparse_short 回退、sparse_mid 判死）
"""

SECTION = """## 本轮（688–689，轴 A）要点

- 688 预注册：v14 两条目各 24 块新带复现；`sparse_mid` 用 96 块判死。
- 689：**只活一个**。2,304 命 8.6 s。
  - sparse_8：0.453→0.594，**+0.141 [0.076,0.205]**，MDE 0.065，17/24 → **confirmed（第三带）**
  - sparse_short：+0.057 [−0.022,0.137]，9/24 → **复现失败，回退**
  - sparse_mid：96 块 −0.033 [−0.079,0.014] → **判死**（48 块的 +0.055 是噪声）
- **更正 685**：那条"基线越低越有效"的阶梯被推翻——效果属 sparse_8 的特殊结构，不是基线水平的函数。
- v15：sparse_8 confirmed；sparse_short reverted；sparse_mid 未加键。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（686–687，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
