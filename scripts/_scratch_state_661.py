"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 660-661."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 21:55
docs_cursor: 661
band_cursor: 轴A 660 用 1506000（24 块，1506000–1508399）；下一空窗 1508400 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 662 分位数行走上限——先量 1.0× 臂 trailing-100 速度分布，取 75% 分位作上限；装置门改双侧（B 全程平均落在 [0.8,1.2]×C）
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/661（本轮）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①机制叙述按 ②c 逐族分别判，历史 docs 未动；②乐观入库仍待定（机制未识别）
last_blocks: 24
last_mde: 0.053–0.088（661 B−C）
last_verdict_word: 装置不成立（661：B 存活塌到 0.06–0.16，钳制把策略钉死；中介未分离）
"""

SECTION = """## 本轮（660–661，轴 A）要点

- 660 预注册：给 0.5× 乐观加行走上限（上限取 1.0× 臂全程平均速度），分离距离中介。
- 661：**装置不成立**。1,728 命 7.4 s。
  - B 存活 0.156 / 0.057 / 0.094，远低于 C（0.672 / 0.349 / 0.453）——钳过头，不是回到 1.0 水平。
  - 原因：把「全程平均速度」当「最近 100 步的瞬时上限」，等于要求它永远不跑快；47–74 步/命被强制休息。
  - 装置门抓到了失败，但报的是「没咬住」，实际是「咬太死」——判据文字需写清两侧。
- 乐观本身的增益仍在（A−C +0.151 / +0.156 / +0.094），只是本轮无法分离中介。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（658–659，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
