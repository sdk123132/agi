"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 621-622."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 04:20
docs_cursor: 622
band_cursor: 轴A 621 用 1327900 / 1330900 / 1336300（段 1327800–1339199）；RSI 下一对 1240400 / 1242800
running: 无
round_line: axisA（本轮为轴 A；下一轮做 rsi）
next_axisA: 623 指纹→规则表（第 20 步世界指纹建表，留一族测试，加洗牌控制）
next_rsi: 623+ 记忆第一块——只存「每族每臂采集率计数」，让选择器读它（不存均值、不存先验）
band_axisA: 1327800–1339199（619 用 1327900–1330299；621 用 1330900–1333299、1336300–1338699）
band_rsi: 1235600–1247599（617 用 1235600–1240399；下一对 1240400 / 1242800）
running_axisA: 无
running_rsi: 无
last_axisA: docs/622（本轮）
last_rsi: docs/618（提交 502b4e1）
blocking: 无（620 的冲突已判掉：sense_long 封板「带依赖，无可采纳规则」）
last_blocks: 24
last_mde: 0.0345–0.0390（622 合并 72 块）；带内 0.0488–0.0721
last_verdict_word: 封板（622：safe 与 farthest 各 1/3 带过门，合并未达多数门槛；sense_long 无族级规则）
"""

SECTION = """## 本轮（621–622，轴 A）要点

- 621 预注册：sense_long 三条带重复，多数带（≥2/3）+ 合并 72 块双闸。
- 622：**封板**。safe 1/3、farthest 1/3；合并 safe +0.0365 [−0.0025,+0.0754]、farthest +0.0417 [+0.0072,+0.0762]（后者区间不含 0 但带数不够，不采纳）。
- 关键：带内基线 0.7396 vs 0.8125 vs 0.8073 —— **带的差别（0.07）大于臂的差别（0.02–0.09）**；620 的 +0.09 是单带现象。
- configs 未改、v11 未生成；2,880 命，约 26 s。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（619–620，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
