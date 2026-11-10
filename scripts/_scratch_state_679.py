"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 678-679."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 05:25
docs_cursor: 679
band_cursor: 轴A 678/679 为纯读分析（无新种子）；下一空窗 1525200 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 680 收口——把 671/673/675/677/679 压成一页「手段到顶、不是世界到顶」，并写死 L2 提案格式
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/679（本轮，纯读）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①**手段到顶**：旋钮零增量（675）、乐观零增量（671/673）、8 臂内重选 +0.017（679）；继续要 L2 新形态；②机制未识别
last_blocks: 6（分半后每半 6 块）
last_mde: 0.068（6 块参考）
last_verdict_word: 世界天花板（679：分半去偏 gap_cv 族平均 +0.017；4/5 族 ≤0.05）
"""

SECTION = """## 本轮（678–679，轴 A）要点

- 678 预注册：分半交叉去偏（半选臂、半评估，两向平均），判 8 臂内是否仍有 ≥0.10 的可拿余量。纯读 644 数据。
- 679：**世界天花板**。族平均 **+0.017**，4/5 族 ≤0.05。
  - mid6 +0.010、short6 −0.010、sparse_8 +0.099、sparse_short +0.010、sparse_mid −0.026
  - 677 的 0.149 几乎全是赢家诅咒。
- 三线合读：旋钮零增量（675）+ 乐观零增量（671/673）+ 8 臂重选 +0.017（679）→ **到顶的是「手段」，不是「世界」**。
- 下一步：680 收口 + 写死 L2 提案格式（新动作原语/新规则形态）。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（676–677，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
