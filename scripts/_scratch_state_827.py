"""One-off: rewrite the header block of auto-state-agi.md for RSI round 826-827."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 19:58，二者不一致，记录备查）",
    "docs_cursor": "827",
    "round_line": "axisA（本轮做 RSI 826–827，下一轮回轴 A 828）",
    "next_axisA": "828 三份检查器汇成「记账健康度」一页，并把不可复算清单接进 design_check；"
                  "顺带立一条「同一符号两个文档必须同定义」的契约（g 的方差比/MDE 比之争）",
    "next_rsi": "829 换个能定 τ 的问题：不是「τ 是多少」，而是「要几条带才能把 τ 定到 ±0.001」，"
                "用 811 的 σ 反解，并与 802–803 的池化失败对齐",
    "last_rsi": "docs/826–827（分窗口 τ 簇自举：T1 精确复现、T3 稳过、T4 死于 g 的两种定义）",
    "last_blocks": "0 命（复用 811 的 576 块 digest，2000 次簇重抽）",
    "last_mde": "不适用（输出 τ 与 g 的自举分布；τ 区间见 JSON）",
    "last_verdict_word": "tau_bootstrap_partial（T1/T2/T3 过，T4 按写法未过）",
}

SECTION = """## 本轮（826–827，RSI）要点

- **分窗口 τ 的簇自举**（2000 次、种子 20261120、6 带 × 24 块，全部复用 811 的 digest，零新命）。
- **T1 是精确复现**：四窗口 `τ̂` 与存盘 τ **六位小数全同** → 823 的 τ 就是这个插件估计量算的，
  不是手抄的。
- **T3 稳过**：W2/W4 的 `P(g* < 1.99) = 1.000`（2000 次重抽里"块数不如条带"一次没被翻掉）。
- **T4 死了，死在我自己身上**：823 的 `g` 是**方差比**（τ=0 时 =2.0），826 脚本的 `g` 是**MDE 比**
  （τ=0 时 =0.7071），互为 `1/g²`。我把 823 的阈值（≥1.90）用在 826 的量（≤1）上，
  **从定义上就不可能过**——与 734 的 `se`/`sd` 同类。
- 换算回 823 口径后中位数 1.43/1.32/1.93/1.24，**W1 仍不到 1.90**；原因是 `τ̂` 在 0 处截断 +
  簇重抽放大带间方差，`τ̂*` 被向上偏。所以 **"重抽里 τ̂*>0"不能读成"真 τ>0"**，
  T4 在这套估计量上是坏判据——照写不修改，只说明它为什么坏。
- 判决词 `tau_bootstrap_partial`；门禁 **7 checks 全绿**；`design_check` 826/827 各 0 issue。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    head = []
    for line in lines[start:end + 1]:
        key = line.split(":", 1)[0] if ":" in line else ""
        head.append(f"{key}: {UPDATES[key]}" if key in UPDATES else line)
    new = lines[:start] + head + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（824"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
