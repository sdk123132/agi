"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 625-626."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 06:25
docs_cursor: 626
band_cursor: 轴A 625 用 1343200（建表 12 块）/ 1345600（留出 24 块）；下一空窗从 1348000 起需再查；RSI 下一批 1242800 起
running: 无
round_line: axisA（本轮为轴 A；下一轮做 rsi）
next_axisA: 627 机制因果——用逐命行把采集率对存活的贡献分解，列替代解释（含反向因果）
next_rsi: 627 记忆第二块——只存「每族头名 + 采集率计数」，新带 12 块判是否不更差
band_axisA: 1327800–1339199、1343200–1347999（625 用后者）
band_rsi: 1235600–1247599 + 1339200–1340799（623 用 1339600）
running_axisA: 无
running_rsi: 无
last_axisA: docs/626（本轮）
last_rsi: docs/624（提交 5d48499）
blocking: 无
last_blocks: 24（留出族）；建表 12
last_mde: 0.1017（626 留出带 24 块）
last_verdict_word: 表无效／实质不可判（626：预测−最优 −0.0208 [−0.1225,+0.0809]；洗牌 2/8）
"""

SECTION = """## 本轮（625–626，轴 A）要点

- 625 预注册：第 20 步 5 维指纹（rho/资源/危险/能量/已观测格）在四族建表，留出 sparse_mid，新带 24 块判，加 8 次映射洗牌。
- 626：按规则**表无效**（−0.0208 [−0.1225,+0.0809]，MDE 0.1017，下界差 0.021 未守住 −MDE）；但点估计远小于 MDE → **实质不可判**。
- 洗牌 2/8 通过（压线）；预测臂对 value +0.2708 [0.1680,0.3737] 显著优于默认。
- 附带：建表带最优臂与 v10 有 2/4 族不一致（mid6→nearest:0.1、short6→rate）；留出族到最近邻距离 1.405、次近 1.668，映射摇摆。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（623–624，RSI）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
