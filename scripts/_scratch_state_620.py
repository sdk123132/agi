"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 619-620."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 03:05
docs_cursor: 620
band_cursor: 轴A 619 用 1327900–1330299（新段 1327800–1335599）；RSI 617 用 1235600–1240399，下一对 1240400 / 1242800
running: 无
round_line: axisA（本轮为轴 A；下一轮做 rsi）
next_axisA: 621 sense_long 三条带重复（1327900 已跑，再取两条空窗），合并判决规则写死；等人裁 blocking 后执行
next_rsi: 621+ 记忆第一块——只存「每族每臂采集率计数」，让选择器读它（不存均值、不存先验）
band_axisA: 1327800–1335599（原段 1223600–1235599 已耗尽）
band_rsi: 1235600–1247599（617 用 1235600–1240399；下一对 1240400 / 1242800）
running_axisA: 无
running_rsi: 无
last_axisA: docs/620（本轮）
last_rsi: docs/618（提交 502b4e1）
blocking: **sense_long 与「无规则」冲突**（620）：四条臂全部过门（safe +0.0938、farthest +0.0833、cells +0.0781、nearest +0.0573），cells 动作差 0.2929 不再空操作；v11 未写、v10 未动，等人裁（① 降级为带依赖 ② 三条带重复）
last_blocks: 24
last_mde: 0.0488–0.0654（620 四臂）
last_verdict_word: 显著优于（620：sense_long 四条臂均过门；与 docs/580/607 的「无规则」冲突）
"""

SECTION = """## 本轮（619–620，轴 A）要点

- 619 预注册：sense_long 测 farthest/safe，装置门 0.10（预期剂量 0.29–0.53），过则采纳、不过封板。
- 620：带 1327900，24 块 × 5 臂。value 0.7396；safe 0.8333（+0.0938 [0.0330,0.1545]）、farthest 0.8229（+0.0833）、cells 0.8177（+0.0781）、nearest 0.7969（+0.0573），全部显著优于。
- 探针（回跑 606 带 1214400，6 块）：value 0.7917、cells 动作差 0.304 → 「cells 空操作 0.000」只是 1178400 那条带的性质。
- 处置：**blocking，不写 config**；建议三条带重复后再谈采纳。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（617–618，RSI）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
