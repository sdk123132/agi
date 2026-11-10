"""One-off: rewrite the header block of auto-state-agi.md for RSI round 640-641."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 13:05
docs_cursor: 641
band_cursor: RSI 640 用 1241700（12 块）；轴A 下一空窗需重查；RSI 段 1244400 起仍有余量
running: 无
round_line: rsi（本轮为 RSI；下一轮做 axisA）
next_axisA: 641+ 干预缓冲——能量穿过 20 时强制提前进餐，看存活是否跟着抬
next_rsi: 642 lexicographic 测序——三种次序（存活→覆盖→完整度 / 存活→完整度→覆盖 / 覆盖→存活）在臂上比 regret
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099
band_rsi: 1235600–1247599（640 用 1241700）、1339200–1340799、1367800–1387500
running_axisA: 无
running_rsi: 无
last_axisA: docs/639（提交 e81b378）
last_rsi: docs/641（本轮）
blocking: 机制叙述待重写（628 起）：三条率通道否证；639 缓冲 2/3 成立；641 显示缓冲与存活共线、完整度是分歧但不致命
last_blocks: 12
last_mde: 存活 0.092–0.131、能量 3.43–4.09、完整度 1.04–1.59、覆盖 13.9–23.2（641 逐维）
last_verdict_word: 多值有内容（641：3/4 族存在 τ ≤ 0.5 的维度对；分歧主要来自完整度）
"""

SECTION = """## 本轮（640–641，RSI）要点

- 640 预注册：四维（存活/最低能量/完整度/覆盖）是否只是同一个东西；逐维 MDE 作可用性门槛。
- 641：**多值有内容（3/4）**。3,072 命 18.4 s。
  - 存活×最低能量 τ = 1.00 / 0.857 / 0.643 / 0.643 → 缓冲与存活几乎共线，不是新维度。
  - 真正分歧在完整度：×存活 0.429 / 0.143，×覆盖 0.071 / 0.143 —— 但 632 已知完整度不致死，所以它“分歧但不付款”。
  - sparse_8 压线（τ 0.500）；sense_long 冗余。
- 含义：lexicographic 次序只能是 存活 → 覆盖 → 完整度。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（638–639，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
