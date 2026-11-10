"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 642-643."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 13:55
docs_cursor: 643
band_cursor: 轴A 642 用 1401400（24 块，1401400–1403799）；下一空窗 1404400 起需严格查（|s-u| ≥ 2400）
running: 无
round_line: axisA（本轮为轴 A；下一轮做 rsi）
next_axisA: 644 换剂量重做——阈值抬到 35 且持续接管，跑前先做 6 块剂量探针（确认 ≥30 步/命）
next_rsi: 645 lexicographic 测序（存活→覆盖→完整度 / 存活→完整度→覆盖 / 覆盖→存活，比 regret）
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500
running_axisA: 无
running_rsi: 无
last_axisA: docs/643（本轮）
last_rsi: docs/641（提交 043e69b）
blocking: 机制叙述待重写（628 起）：三条率通道否证；639 缓冲 2/3 成立；643 干预剂量不足未检验
last_blocks: 24
last_mde: 0.031–0.046（643 各族 ΔD 的 MDE）
last_verdict_word: 剂量不足（643：接管 1 步/命；1/3 缓冲因果、2/3 不可判）
"""

SECTION = """## 本轮（642–643，轴 A）要点

- 642 预注册：能量 < 20 时接管动作（走向最近可见资源并进食），2×2 四臂，判 ΔB 与机制自检 ΔD。
- 643：**剂量不足**。2,304 命 12.4 s，每命只被接管 **~1 步**（阈值 20 低于 value 的实际谷底 22）。
  - ΔB +0.042 / +0.042 / +0.036（三族区间均不含 0），但这是"临死救一口"，不是抬谷底。
  - ΔD +0.052 / +0.042 / +0.047，两族超 MDE → 机制自检不过。
  - 判决：1/3 缓冲因果、2/3 不可判；不做合并结论。
- 教训：干预前先做剂量探针；下一轮 644 把阈值抬到 35 并持续接管。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（640–641，RSI）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
