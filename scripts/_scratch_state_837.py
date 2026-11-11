"""One-off: rewrite the header block of auto-state-agi.md for RSI round 836-837."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 21:24，二者不一致，记录备查）",
    "docs_cursor": "837",
    "round_line": "axisA（本轮做 RSI 836–837，下一轮回轴 A 838）",
    "next_axisA": "838 族表重做第一步：建 results/comparison_registry.json，把「哪些 delta 可合并、"
                  "哪些不可」摊平（735 已判混合 delta 不可合并，τ=0.153 是报警）",
    "next_rsi": "839 用 837 右列做真实验证：W4 最便宜（2 带 × 24 块 = 48 块），按 820 契约落 block_values，"
                "检验「最省设计」算的 48 块是否真达到 0.004 的 MDE——功效线第一次用新数据验自己的表",
    "last_rsi": "docs/836–837（功效线收口：三个问题分三行 + 最省设计；无约束列是 m=1 的模型作弊）",
    "last_blocks": "0 命（解析轮；k ≤ 500 穷举）",
    "last_mde": "不适用（输出块数/条带数）",
    "last_verdict_word": "power_price_table_final（P1–P5 全过；两条预期被否证）",
}

SECTION = """## 本轮（836–837，RSI）要点

- **功效线收口**：`scripts/power_price_table.py` 把三个问题分三行——效应量精度（815）、块数边际价值（823）、
  参数精度（833）——每行带 `level: mean`，并补一条新规则：**给定 δ 时总块数最小的 (k, m)**。
- **无约束那一列是作弊**：最省解把 m 压到 **1**（W2 149 块、W4 18 块），因为公式把 σ 当**已知**；
  可 σ 要从带内块估（811 用 24 块/带）。约束 m≥24 后的真答案是：W2 **k=9,m=25 → 225 块**（省 6%）、
  W4 **k=2,m=24 → 48 块**（一分不省）、W1 **1×36=36**、W3 **1×58=58**。
- **中途抓到自己一个 bug**：约束档第一版用 `if m < m_min: continue`，把"抬到 m_min 仍可行"丢掉，
  W4 误报 61 块、漏掉 48 块。修正后另存 `..._b.json`，**两个文件都留**（append-only）。
- **预期被否证两处**：W2 我猜 160–200（实测 149 / 225，两侧都在区间外）、W4 我猜 60–100（实测 18 / 48）；
  W1/W3 "在 k 上平坦" 命中（`flat_in_k=True`）。原因：最优会往边界跑（要么 m→1 要么 k→1），
  不是我以为的"中等 k、中等 m"。
- 判决词 `power_price_table_final`；门禁 **7 checks 全绿**（avoidable gaps 15 份 0 违约）。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（834"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
