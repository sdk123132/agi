"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 650-651."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 17:10
docs_cursor: 651
band_cursor: 轴A 650 用 1486200（24 块，1486200–1488599）；下一空窗 1489000 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（本轮为轴 A；下一轮做 rsi）
next_axisA: 652 按臂重判——只对 value 判「不可表达」（三族 P0 全 ≥ 0.6 即成立），cells 作对照；判据修正需新文档
next_rsi: 停（等底座决定）——记忆需世界带共享结构；三选一：固定布局族 / 布局先验 / 降为同世界重生
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000
running_axisA: 无
running_rsi: 无
last_axisA: docs/651（本轮）
last_rsi: docs/649（提交 230c9a3）
blocking: ①跨世界无共享空间结构（649）——记忆要落地须改底座，等人裁；②机制叙述待重写（628 起）
last_blocks: 24
last_mde: 0.048（650/651 块级参考；本轮判比例为不可判）
last_verdict_word: 不可判（651：中位数 P0 = 0.774；逐臂 value 0.656–0.898、cells 0.048–0.774）
"""

SECTION = """## 本轮（650–651，轴 A）要点

- 650 预注册：低能量时的视野——能量<35 的步里，可见资源为 0 的比例。
- 651：**按预注册判不可判**（中位数 0.774，落在 0.5–0.8）。
  - 逐臂：value 0.656 / 0.898 / 0.785（低能量步 2,686 / 3,992 / 3,085）；cells 0.048 / 0.774 / 0.681。
  - cells 在 mid6 只有 0.048，因为它几乎不进入低能量区（813 步 vs 2,686）。
  - 判据缺陷：两臂混池取中位数，抹平了「value 抓瞎、cells 不饿」的不对称。
- 连成线：639 谷底高 → 647 干预触发不了 → 651 看不见；「提前吃」= 感知+记忆问题。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（648–649，RSI）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
