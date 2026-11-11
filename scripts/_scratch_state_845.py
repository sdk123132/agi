"""One-off: rewrite the header block of auto-state-agi.md for RSI round 844-845."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 22:44，二者不一致，记录备查）",
    "docs_cursor": "845",
    "round_line": "axisA（本轮做 RSI 844–845，下一轮回轴 A 846）",
    "next_axisA": "846 把 symbol_scan.py 从告警转成门禁（≥846 起用符号如变量却没 symbols: 行直接 FAIL），"
                  "并把 z 的两套取值纳入检查",
    "next_rsi": "847 换问题：功效五问（效应量/块数/参数/最省/一条带）已答完，回到 746 的 IPW 探针——"
                "先对 sparse_short*/sense_long 各 200 命统计 20 步前死亡率，选最高且 ≥5% 的族",
    "last_rsi": "docs/844–845（一条带 MDE 0.003187；区间跨 0，连「效应不为零」都判不了；τ 不可估）",
    "last_blocks": "24 块（1 带 × 24 块）；1,152 个任务 / 11.4 s；测试侧 384 条命",
    "last_mde": "0.003187（一条带的 σ 侧下界）",
    "last_verdict_word": "one_band_mde_reported（W1–W5 全过；MDE 预期被否证）",
}

SECTION = """## 本轮（844–845，RSI）要点

- **一条带的真实分辨率**：`sparse_8`，拟合 6 带 + **测试 1 带**（2740000）× 24 块 × 8 种子 =
  1,152 个任务 / 11.4 s；测试侧 384 条命。按 820 契约落 **24 个 `block_values`**。
- **结果**：块差均值 **+0.002964**（与 841 那带逐位相同）、sd 0.006072、**MDE 0.003187**、
  95% 区间 **[−0.000222, +0.006151] 跨 0** —— 这一条带的 24 块**连「效应不为零」都判不了**。
- **预期**：均值命中（+0.002964）；MDE 我说 0.0034–0.0040，实测 **0.003187**（低于下限，被否证）。
- **为什么不写「够用」**：k=1 时 `Var = τ²/1 + σ²/24`，τ² 没有带间自由度 → **τ 不可估**，
  0.003187 只是 σ 一侧的**下界**。若 τ>0（827/833 说 6 带都定不住），真实 MDE 更大。
- 零漂移逐位相同（`0.000e+00`）；门禁 **7 checks 全绿**；`block vectors` files 17 / **ok 2**。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（842"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
