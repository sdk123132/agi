"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 670-671."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 02:10
docs_cursor: 671
band_cursor: 轴A 670 用 1518000（24 块，1518000–1520399）；下一空窗 1520400 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 672 立流程——写 scripts/adopt_precheck.py：入库前必须跑「已采纳 pick + 新键」组合臂，没跑过不许写 config
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/671（本轮，回退）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①v11/v12 已作废（组合检验 0/5），v13 = v10 行为，已核验零差异；②机制仍未识别；③流程缺口：采纳前必须先跑组合臂（672 补）
last_blocks: 24
last_mde: 0.036–0.072（671 各族）
last_verdict_word: 否证（671：0.5× 在已采纳 pick 下 o−b 仅 +0.005~+0.068，全部跨 0；v12 作废）
"""

SECTION = """## 本轮（670–671，轴 A）要点

- 670 预注册：组合检验——按各族已采纳 pick 跑 2×2（pick × cost 1.0/0.5）。
- 671：**0/5 过门 → 全族回退**。2,880 命 14.1 s。
  - o−b：+0.016 / +0.005 / +0.068 / +0.010 / +0.021，区间全部跨 0（MDE 0.036–0.072）。
  - v 臂（value+0.5）复现前几轮：0.859 / 0.776 / 0.547 / 0.406 / 0.573 → 效应真实但**只属于 value**。
  - **v13 已写**：五族 cost_prior 键全删，与 v10 逐键零差异（已核验）。
- 教训：667/669 的采纳跑没设 frontier_pick，把 value 的增益写进 cells 族；一轮后被 670 抓住。**v11/v12 属过早采纳。**
- 机制解读：cells 本就在放松行动门槛，乐观再放松一次 → 作用重叠，叠加≈0。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（668–669，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
