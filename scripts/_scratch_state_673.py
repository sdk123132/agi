"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 672-673."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 03:05
docs_cursor: 673
band_cursor: 轴A 672 用 1520400（24 块，1520400–1522799）；下一空窗 1522800 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 674 天花板判定——在低基线两族（sparse_short 0.438 / sparse_8 0.500）把 horizon_mult=2.0、rest_floor、commit_steps=3 压在 cells 之上各跑一次
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/673（本轮）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①乐观整类在已采纳规则下无增量（671 step_cost、673 meal），v13 保持 v10 行为；②机制仍未识别；③采纳前必须先跑组合臂（工具已就位：scripts/adopt_precheck.py）
last_blocks: 24
last_mde: 0.031–0.103（673 各族各方向）
last_verdict_word: 否证（673：meal ×1.5 与 ×0.67 十组全跨 0；乐观 = 弱策略的替代品）
"""

SECTION = """## 本轮（672–673，轴 A）要点

- 672 预注册：立流程（`scripts/adopt_precheck.py`：入库前必须跑组合臂）+ 测新旋钮 `meal_scale`。
- 673：**两方向全不过，不写 config**。2,880 命 13.8 s。
  - ×1.5：+0.021 / +0.016 / +0.026 / −0.042 / +0.036（全跨 0）
  - ×0.67：0.000 / −0.010 / 0.000 / −0.010 / −0.036（全跨 0）
  - 基线：0.880 / 0.812 / 0.500 / 0.438 / 0.609
- **结论**：乐观不是额外能力，是**弱策略的替代品**——在 value 上值 0.20，在 cells 上约等于 0。
- 工具已就位，以后任何 config 写入必须先过 `adopt_precheck.py`。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（670–671，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
