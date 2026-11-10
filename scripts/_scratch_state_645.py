"""One-off: rewrite the header block of auto-state-agi.md for RSI round 644-645."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 14:45
docs_cursor: 645
band_cursor: RSI 644 用 1404400–1440000 的 12 条带（各 1200 宽，间隔 1300）；轴A 下一空窗 1441000 起（严格 |s-u| ≥ 2400）
running: 无
round_line: rsi（本轮为 RSI；下一轮做 axisA）
next_axisA: 646 换剂量重做缓冲干预——阈值 35 且持续接管，跑前先做 6 块剂量探针（确认 ≥30 步/命）
next_rsi: 647 RSI 侧收口（624/629/634/641/645 五份结果压成一页，写明选择层可判上限）
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000
running_axisA: 无
running_rsi: 无
last_axisA: docs/643（提交 8c8e5aa）
last_rsi: docs/645（本轮）
blocking: 机制叙述待重写（628 起）：三条率通道否证；639 缓冲 2/3；643 剂量不足；645 选择层三准则不可区分
last_blocks: 12
last_mde: 0.066–0.179（645 各族 S2/S3−S1 的 MDE；三族空比较为 0）
last_verdict_word: 不可区分（645：S2 0/6、S3 0/6 胜；更亏 3/6 与 2/6，均未达 4/6）
"""

SECTION = """## 本轮（644–645，RSI）要点

- 644 预注册：三种选择准则对打——S1 均值 / S2 多值（无差异集内取覆盖）/ S3 尾险（最差块），A 选 B 判。
- 645：**不可区分**。9,216 命 48.7 s。S2 胜 0/6、S3 胜 0/6；更亏 3/6 与 2/6（门槛 4/6）。
- 空比较占一半：S2 有 3 族选中与 S1 同臂，S3 也有 3 族；有效样本 3 族。
- regret 量级 −0.010~−0.104，与 634 一致——差别被压在小量级里，12 块分辨不出。
- 与 641 合读：真正分歧的维度是完整度，本轮的 S2 用的是覆盖，维度选错。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（642–643，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
