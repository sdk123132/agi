"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 676-677."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 04:40
docs_cursor: 677
band_cursor: 轴A 677 为纯读分析（无新种子）；下一空窗 1525200 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 678 给 oracle gap 去偏——分半交叉（半选臂、半评估），判「8 臂内是否仍有 ≥0.10 的可拿余量」
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/677（本轮，纯读）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①cells 对现成旋钮已达天花板（675）；但 8 臂内仍有 oracle 余量 0.149（上界，未去偏）；②机制未识别；③乐观整类无增量
last_blocks: 12（644 那批带）
last_mde: 0.048–0.075（参考）
last_verdict_word: 不可判（677：族平均 gap +0.149，阈值 0.15；三族 ≥0.15、两族 ≤0.10）
"""

SECTION = """## 本轮（676–677，轴 A）要点

- 676 预注册：用 oracle（每块 8 臂事后最优）与已采纳臂比，判世界天花板 vs 策略类天花板。纯读 644 数据，无新种子。
- 677：**不可判**（压线）。族平均 gap **+0.149**，阈值 0.15。
  - sparse_8 **+0.219**、sparse_short **+0.213**、sparse_mid **+0.156** → 余量确实存在
  - mid6 +0.099、short6 +0.057 → 已接近天花板
- oracle 带赢家诅咒，gap 是**上界**；真实缺口 ≤0.149。
- 结论形态：675 的"天花板"不均匀——**弱族封顶、强族仍有 ~0.2 缺口**，而现有旋钮不是补缺口的东西。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（674–675，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
