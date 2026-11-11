"""One-off: rewrite the header block of auto-state-agi.md for RSI round 832-833."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 20:47，二者不一致，记录备查）",
    "docs_cursor": "833",
    "round_line": "axisA（本轮做 RSI 832–833，下一轮回轴 A 834）",
    "next_axisA": "834 符号表从告警转成「新文档必须带 symbols: 行」，并把 z 登记进去（1.96 vs 2.571）",
    "next_rsi": "835 功效线真正收口：把 815（效应量精度）/823（块数边际价值）/833（参数精度）并成"
                "一页价格表，每行标明问的是什么，并给出下次实验选 k 与 m 的决策规则（不再算新数）",
    "last_rsi": "docs/832–833（τ 定到 ±0.001 要 867 条带/16.6 万条命；W1/W3 不可定）",
    "last_blocks": "0 命（解析轮，δ-法；z=2.571 与 1.96 两列并列）",
    "last_mde": "不适用（输出的是「要几条带」）",
    "last_verdict_word": "tau_precision_cost_estimated（U1–U5 全过；两条预期被否证）",
}

SECTION = """## 本轮（832–833，RSI）要点

- **问的是"均值层面"**（按 831 裁定 A）：把 τ 这个**参数**估到 ±0.001 需要几条带。δ-法：
  `SE(τ̂) = (τ²+σ²/m)/(τ·sqrt(2(k−1)))`。
- **答案**：W2 要 **867** 条带（z=2.571）/ 505（1.96）→ 20,808 块 ≈ **16.6 万条命**，是 791 那次的
  约 **48 倍**；W4 要 **91** / 54 → 2,184 块 ≈ 1.7 万条命；**W1/W3 不可定**（τ=0，公式分母为 0）。
- **两条预期被否证**：我预计 W2 约 200（实测 867，低估 4.3 倍）；预计 δ-法半宽比自举**窄**、
  比值 0.7–0.9（实测 **1.65 / 1.43，方向相反**）。原因已查清：827 的自举在 0 处截断**削掉上尾**，
  所以自举区间偏窄；δ-法是无截断的对称近似。**827 的 τ 区间比它应有的更窄。**
- **意义**：801 的地板之争**不是可测事实**（要判它先得有 ±0.001 的 τ，那是 48 倍预算），
  owner 选 A 正是对此处境的正确回应；W1/W3 的 τ=0 永远只是截断值，不是测出的 0。
- 判决词 `tau_precision_cost_estimated`；门禁 **7 checks 全绿**（avoidable gaps 13 份 0 违约）。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（830"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
