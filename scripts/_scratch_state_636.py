"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 635-636."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 11:00
docs_cursor: 636
band_cursor: 轴A 635 用 1360100（24 块，1360100–1362499）；下一空窗 1364700 起；RSI 段 1339200–1340799、1367800–1387500 仍有余量
running: 无
round_line: axisA（本轮为轴 A；下一轮做 rsi）
next_axisA: 637 能量缓冲——逐命记最低能量/低于 10 的步数/最长低能量连段/饥饿前 30 步斜率，判 cells 是否「把同样的餐摊得更开」
next_rsi: 635+ 记忆收口——排序表 624 否、疤痕 629 否、搬最优臂 634 代价可忽略但收益为零；定稿后转多值
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500
running_axisA: 无
running_rsi: 无
last_axisA: docs/636（本轮）
last_rsi: docs/634（提交 4ec3ac8）
blocking: 机制叙述待重写（628 起）：摄入、危险、选择、能效四通道均已否证；历史 docs 不改，等人裁
last_blocks: 24
last_mde: 22.91–34.57（636，单位=餐/百距离）
last_verdict_word: 否证（636：meals/100dist 三族 +1.66/+19.80/+1.75，区间全跨 0）
"""

SECTION = """## 本轮（635–636，轴 A）要点

- 635 预注册：能效通道——每单位距离的餐数/每餐距离/每单位距离能量，cells 对 value。
- 636：**否证**。2,304 命 11.2 s。meals/100dist +1.66 [−21.3,+24.6] / +19.8 [−14.8,+54.4] / +1.75 [−26.7,+30.2]，MDE 22.9–34.6。
- 关键：率全同、结局差 +0.12~+0.27 → 差别不在「平均多少」，在「什么时候」。下一轮测能量缓冲/回撤深度。
- 自曝：`idle_frac` 四臂恒为 1.000（进餐发生在 forage 步），该指标定义退化，不可用。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（633–634，RSI）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
