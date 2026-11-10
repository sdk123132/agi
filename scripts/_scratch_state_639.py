"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 638-639."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 12:20
docs_cursor: 639
band_cursor: 轴A 638 用 1364700（24 块，1364700–1367099）；下一空窗需重查；RSI 段 1339200–1340799、1367800–1387500 仍有余量
running: 无
round_line: axisA（本轮为轴 A；下一轮做 rsi）
next_axisA: 641 干预缓冲——能量穿过 20 时强制提前进餐，看存活是否跟着抬（628 之后第一个值得做干预的通道）
next_rsi: 640 多值——存活换成小向量（能量余量/完整度/覆盖），先测同批臂在三维上是否分歧
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500
running_axisA: 无
running_rsi: 无
last_axisA: docs/639（本轮）
last_rsi: docs/637（提交 b0d2d96）
blocking: 机制叙述待重写（628 起）：摄入/危险/能效三条率通道否证；639 的缓冲通道 2/3 成立，待干预确认
last_blocks: 24
last_mde: 1.82–3.05（639，单位=能量点）
last_verdict_word: 两族成立一族否证（639：minE +9.58/+4.26/+2.08；sparse_mid 区间跨 0）
"""

SECTION = """## 本轮（638–639，轴 A）要点

- 638 预注册：能量缓冲（最低能量、低于 10 的步数），逐族判据，无跨族合并规则。
- 639：**2/3 成立、1/3 否证**。2,304 命 11.3 s。
  - mid6：minE **+9.58 [7.76,11.39]**、低于 10 步数 +2.90、存活 +0.255 → 成立
  - sparse_8：minE **+4.26 [1.57,6.96]**、+2.43、+0.224 → 成立
  - sparse_mid：minE +2.08 [−0.97,+5.12] → **否证**
- 意义：四个否证后第一个活口；差别在"离饿死有多远"，不是任何平均率。
- 仍只是相关；下一步做干预（能量穿 20 强制提前进餐）。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（637，RSI）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
