"""One-off: rewrite the header block of auto-state-agi.md for RSI round 818-819."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 19:01，二者不一致，记录备查）",
    "docs_cursor": "819",
    "round_line": "axisA（本轮做 RSI 818–819，下一轮回轴 A 820）",
    "next_axisA": "820 块级向量必须落盘：给「块级配对差」类结果加契约（JSON 须含 block_values，"
                  "长度 == blocks），先出提案 + 契约测试，不动既有结果文件；否则 design_check 记 FAIL",
    "next_rsi": "821 回到 785 种子数交叉：先用 791 的形状估块间相关性，再决定种子扩容值不值",
    "last_rsi": "docs/818–819（决策线风险画像：聚合可复算、中位块不可复算；期望正但右偏）",
    "last_blocks": "0 命（只读 791/787 的 JSON）",
    "last_mde": "0.011090（791 存盘；本轮不产生新 MDE）",
    "last_verdict_word": "risk_profile_recomputes（聚合可复算/块向量缺失，如实记账）",
}

SECTION = """## 本轮（818–819，RSI）要点

- **风险画像收口**：`scripts/risk_profile.py` 只读 791/787 的 JSON。C1 由 `196/432` 精确二项重算
  符号检验 p = **0.060477**（存盘 0.0605，差 <5e-4）；C2 mean == CI 中点、mde == 半宽，自洽。
- **发现一个记账洞**：两份决策 JSON 里**没有任何 ≥432 长的数值数组**——块级配对差从未落盘。
  所以 791 那句"**中位块负**"现在 `不可复算`。但它**判决不依赖它**：`decision_value_undecidable`
  是拿"块多数 196/432 + 符号 p 0.0605 + 洗牌 p 1.000"判的，三个量都不用中位数。
  结论不动，**那句风险描述降级为"当时的观察，块向量已失"**。
- **能说的形状**：期望 +0.048032 [+0.036943, +0.059122]，下界距 0 有 3.4 个 MDE；
  但只有 **45.37%** 的块为正。由 mean×blocks 推得全部块差之和 **20.7498**，
  于是**正块平均 ≥ 0.10587**（推导下界，前提负块 ≤ 0）——**收益集中在少数块**。
- 判决词 `risk_profile_recomputes`；门禁 **6 checks 全绿**（`avoidable gaps` 查 6 份、0 违约）。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（816"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
