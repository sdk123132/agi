"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 646-647."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 15:30
docs_cursor: 647
band_cursor: 轴A 646 探针用 1442800（6 块）；下一空窗 1444000 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（本轮为轴 A；下一轮做 rsi）
next_axisA: 648 量「能量 < 35 时可见资源为 0 的步数占比」——判「提前吃」在这套感知下是否可能
next_rsi: 649 RSI 侧收口（624/629/634/641/645 五份结果压成一页）
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800（探针 6 块）
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000
running_axisA: 无
running_rsi: 无
last_axisA: docs/647（本轮）
last_rsi: docs/645（提交 a9b489d）
blocking: 机制叙述待重写（628 起）：三条率通道否证；639 缓冲 2/3；643/647 干预两次剂量不足（各 ~1 步/命），缓冲假设仍未检验
last_blocks: 6（探针）
last_mde: 0.043–0.080（647 探针 ΔB 的 MDE；未进入判决）
last_verdict_word: 剂量不足（647：0.7–1.3 步/命，门槛 30；不判假设）
"""

SECTION = """## 本轮（646–647，轴 A）要点

- 646 预注册：阈值 35 重做缓冲干预，**先跑 6 块剂量探针**（预期 ≥30 步/命才继续）。
- 647：**探针不过**。576 命 4.4 s，接管 0.7–1.3 步/命。
  - 阈值 20 与 35 的剂量相同 → 瓶颈不是阈值，是**那一刻看不见任何资源**。
  - 按规则不判假设，24 块正式轮未跑；缓冲假设（639）仍未检验。
- 推理（未测）：抬高谷底的前提是「看不见食物时也知道食物在哪」= 资源位置记忆；它满足 637 的三条准入。
- 下一步 648 先量「低能量时可见资源为 0 的步数占比」。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（644–645，RSI）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
