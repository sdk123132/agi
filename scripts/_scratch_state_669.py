"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 668-669."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 01:20
docs_cursor: 669
band_cursor: 轴A 668 用 1515600（24 块，1515600–1517999）；下一空窗 1518000 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 670 组合检验——按各族已采纳 pick（cells / nearest:0.1）跑 2×2（pick × cost_prior 1.0/0.5）；不过在已采纳策略上 ≥MDE 就立即回退 v12
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/669（本轮，五族并入 v12）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①**组合未检验**：0.2 增益是在 value 策略上量的，v12 却加在 cells/nearest 族上——670 立即验，不过就回退；②机制仍未识别（v12 标 provisional）
last_blocks: 24
last_mde: 0.076–0.098（669 两族）
last_verdict_word: 显著优于（669：sparse_short6 +0.271、sparse_short +0.224，2/2 过门；v12 五族）
"""

SECTION = """## 本轮（668–669，轴 A）要点

- 668 预注册：把 0.5× 成本先验补到 sparse_short6 与 sparse_short。
- 669：**2/2 过门 → 写 v12**。768 命 3.7 s。
  - short6：0.516→0.786（+0.271 [0.173,0.369]，MDE 0.098，18/24）
  - sparse_short：0.182→0.406（+0.224 [0.148,0.300]，MDE 0.076，21/24）
  - v11 键逐字保留（已校验），两族各加 4 键；supersedes v11，registry docs/669。
- **缺口（下一轮必补）**：确认跑的 play() 没设 frontier_pick → 0.2 是在 value 上量的，而 v12 把它加在 cells/nearest 族上。组合从未一起跑过。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（666–667，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
