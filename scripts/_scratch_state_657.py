"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 656-657."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 20:05
docs_cursor: 657
band_cursor: 轴A 656 用 1501100（24 块，1501100–1503499）；下一空窗 1503500 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 线按 owner 指示暂停**）
next_axisA: 658 测乐观中介——五档记餐数/行走距离/覆盖格数/死亡能量，判「乐观→走更远→更久」是否闭环
next_rsi: **停**（owner 指示）——无任务；649 底座三选一未裁
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停中）
running_axisA: 无
running_rsi: 无
last_axisA: docs/657（本轮）
last_rsi: docs/649（提交 230c9a3，线已停）
blocking: ①跨世界无共享空间结构（649）——记忆落地须改底座，等人裁；②机制叙述待重写（628 起）；③乐观成本先验（655/657）若要入库需人裁「乐观计划、诚实账本」
last_blocks: 24
last_mde: 0.121–0.296（657 最优档对 1.0 档的区间）
last_verdict_word: 有峰（657：2/3 族峰在 0.5，+0.203/+0.208/+0.203；0.4–0.6 为平台）
"""

SECTION = """## 本轮（656–657，轴 A）要点

- 656 预注册：成本先验偏置 0.4/0.5/0.6/0.75/1.0 五档，找峰。
- 657：**有峰（interior_peak）**。2,880 命 19.3 s。
  - mid6：0.812 / **0.839** / 0.828 / 0.755 / 0.635；sparse_mid：0.557 / **0.615** / 0.573 / 0.464 / 0.411。
  - sparse_8 峰在 0.40（0.484），平台 0.4–0.6。
  - 最优档比真相高 **+0.203 / +0.208 / +0.203**，三族区间均不含 0。
- 形状：0.4–0.6 是平台，0.75 下滑，1.0 最差 → 不是「越乐观越好」，而是「估小一半优于估准」。
- 未入库：写进 configs 等于让策略层故意低估物理，需人裁（乐观计划、诚实账本）。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（654–655，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
