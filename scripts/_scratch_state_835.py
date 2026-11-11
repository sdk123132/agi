"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 834-835."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 21:02，二者不一致，记录备查）",
    "docs_cursor": "835",
    "round_line": "rsi（本轮做轴 A 834–835，下一轮回 RSI 836）",
    "next_axisA": "837 还长期欠账——族表重做第一步：建 results/comparison_registry.json，"
                  "把「哪些 delta 可合并、哪些不可」摊平（735 已判混合 delta 不可合并，τ=0.153 是报警）",
    "next_rsi": "836 功效线收口：把 815（效应量精度）/823（块数边际价值）/833（参数精度）并成一页价格表，"
                "每行标明问的是什么，并给出下次实验选 k 与 m 的决策规则（不再算新数）",
    "last_axisA": "docs/834–835（符号行契约上线：≥834 文档用符号如变量必带 symbols: 行；g 与 z 两个冲突入册）",
    "last_blocks": "0 命（规则轮；注册表 6 个符号、扫描 700–899 的文档）",
    "last_mde": "不适用（行在不在、键合不合法）",
    "last_verdict_word": "symbols_line_online（S1–S7 全过，契约测试 18 例）",
}

SECTION = """## 本轮（834–835，轴 A）要点

- **符号行契约上线**：`design_check` 加 `SYMBOLS-LINE`——编号 **≥834** 的文档只要"把符号当变量用"
  （`Var(`/`sqrt(`/`SE(`，或注册符号紧跟 `=`/`×`/`*`/`/`/`²`/`^`），就必须带一行
  `symbols: 键=说明,…`，键须在册（`g/k/m/z/τ/σ`）。**触发故意宽**（`k=6` 也算）：
  误伤代价是一行字，漏检代价是 827 那样一条判据。
- **`z` 入册**：两套取值都记——1.96（`power.py` 默认）/ 2.571（811/815/823/833 的脚本），
  出处逐个写明（831 §4 那个差异现在有地方挂了）。
- **扫描现状**：`conflicts = 2`——`g`（方差比 vs MDE 比）、`z`（1.96 vs 2.571）。
  两者都**不是错误**，是真实并存的口径；契约只要求每份文档自己说清用哪个。
- 历史不追溯：833、823 重跑仍 0 issue；契约测试 `test_design_check.py` **18 例**；门禁 **7 checks 全绿**。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（832"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
