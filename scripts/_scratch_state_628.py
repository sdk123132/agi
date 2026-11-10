"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 627-628."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 07:10
docs_cursor: 628
band_cursor: 轴A 627 用 1351800（24 块，段内空窗 1351800–1354300）；下一空窗 1356800 起；RSI 下一批 1242800 起
running: 无
round_line: axisA（本轮为轴 A，owner 指定先做因果；下一轮做 rsi）
next_axisA: 629 封顶损失——用账本残差量每条命被 max_energy 截断的能量，检验「多吃的部分本来就被浪费」
next_rsi: 629 记忆第二块——疤痕式计数（每族每臂掉坑次数，append-only），不再试排序表
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199
band_rsi: 1235600–1247599 + 1339200–1340799
running_axisA: 无
running_rsi: 无
last_axisA: docs/628（本轮）
last_rsi: docs/624（提交 5d48499）
blocking: **机制叙述需重写**（628）：do(采集率) 干预 m=0.9168 → 「每百步多吃几餐」被否证；历史 docs（578/589/590/597/599）不改，更正只在 628；请人裁：整体降级为「相关」还是先补替代机制（站位/危险暴露/路径）再改
last_blocks: 24
last_mde: 0.0245–0.0582（628 四差）
last_verdict_word: 机制否证（628：m=0.9168 ≥ 0.8；D−C −0.0052 而餐数 −5.86/百步）
"""

SECTION = """## 本轮（627–628，轴 A）要点

- 627 预注册：do(采集率) 钳制——每百步餐数 > 35.0 就把动作替换成 rest；四臂 A/B/C/D。
- 628：**机制否证**。768 命 5.8 s。m = (D−B)/(C−A) = **0.9168**（每块中位 1.0）。
  - 存活 A 0.6875 / B 0.6979 / C 0.8750 / **D 0.8698**；餐数 31.70 / 26.60 / 36.35 / **30.49**。
  - D−C = −0.0052（MDE 0.0245）：餐数被压 5.86/百步，存活不动。
  - 推论：存活不受能量限制；cells 的杠杆在「去哪」而不是「吃多少」。
- 处置：blocking，历史 docs 不改，更正只写 628。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（625–626，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
