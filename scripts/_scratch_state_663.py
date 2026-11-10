"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 662-663."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 22:40
docs_cursor: 663
band_cursor: 轴A 662 用 1508400（24 块，1508400–1510799）；下一空窗 1510800 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 664 钳移动频率（不是速度）——每隔 k 步强制 rest，把 0.5× 的移动步占比压到 1.0× 水平；先探针量两臂占比
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/663（本轮）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①机制叙述按 ②c 逐族分别判，历史 docs 未动；②乐观入库仍待定（中介未识别）
last_blocks: 24
last_mde: 0.066–0.076（663 A−C）
last_verdict_word: 装置未生效（663：B 臂被迫休息 0 步，B≡A；cap75 高于 0.5× 臂的瞬时峰值，速度类干预错位）
"""

SECTION = """## 本轮（662–663，轴 A）要点

- 662 预注册：分位数上限（1.0× 臂 trailing-100 的 75% 分位）+ 双侧装置门。
- 663：**装置没咬住**。1,728 命 9.0 s。
  - caps 22.0 / 27.0 / 17.84；B 臂被迫休息 **0 步**，B 与 A 逐位相同。
  - 速率比 1.19 / 1.08 / 1.04（在 [0.8,1.2] 内），所以门"通过"，但那是 B≡A 的假通过。
  - A−C 仍 +0.234 / +0.224 / +0.151——乐观增益稳定，但中介仍未分离。
- 诊断：乐观拉高的是**移动频率**（全程平均 +19%），不是**瞬时速度**——速度类上限天然钳不到。
- 661 钳过头、662 没咬住：两次都是装置错位，假设仍未检验。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（660–661，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
