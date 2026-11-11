"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 773-774."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 10:25，二者不一致，记录备查）",
    "docs_cursor": "774",
    "round_line": "rsi（本轮做轴 A 773–774，下一轮回 RSI 775）",
    "next_axisA": "776 seed_rows 成为新文件的必填项（现在「没有执行账本」只报数，等于允许新文件不带账本）；"
                  "先告警一轮再收紧",
    "next_rsi": "775 先筛族再检验：固定清单 sparse_short6 @2350–2405k / sparse_mid6 @2410–2465k / "
                "sense_long @2470–2525k，只用拟合侧臂差筛（|臂差| > 0.02），选中后跑 L24；"
                "判据要求区间 + 符号 p<0.05 + 块多数为正；清单无人过筛判 no_family_with_effect",
    "last_axisA": "docs/773–774（blocks × seed_rows 交叉校验上线；真实语料零命中；44/63 可推出执行块数）",
    "blocking": "①交互项的逐命 Brier 优势：三对带（全 sparse_8）L24 全为正（+0.0015/+0.0097/+0.0068），"
                "两对过门；②跨族还没测成：sparse_mid6 那对带臂差只有 ±1.3% → degenerate，且 Δ 的符号检验 "
                "62/144（p=0.113）不支持；③两规格 Brier 在旧带 0.316–0.333 输给常数 0.2489；④旧均值运输闸"
                "是恒等式（748 §3），P5 改判 definitional（台账 4/4）；⑤族表覆盖 20/102（8/25 条带）；"
                "⑥IDENTITY 是第 5 道门（四键 + question 词表 + anchor/blocks 取值 + blocks×seed_rows 交叉）；"
                "⑦门只保证声明在册且自洽，不保证为真；⑧760 的单调判据已作废；⑨registry 的 30 条 entry 没有 "
                "anchor 字段；⑩sparse_mid6 两臂差 ≈1.3%；⑪seed_rows 仍非必填 → 新文件可以不带执行账本，"
                "776 先告警再收紧",
    "last_blocks": "0 命（规则层）；63 个受检文件、447 个 delta 节点、44 个可推出执行块数",
    "last_mde": "不适用（零命；判的是布尔型的声明与执行一致不一致）",
    "last_verdict_word": "blocks_matches_execution",
}

SECTION = """## 本轮（773–774，轴 A）要点

- 770 的 `blocks` 只查类型与范围；773 把它与**执行记录**挂钩：声明值要等于 `seed_rows` 里的块数，
  dict 形与 list 形都认，没记录则记 `blocks_unverifiable`（**报数不拦**）。
- 实测：63 文件/447 节点、violations 0、blocks_mismatch 0、unverifiable 0、exit 0；
  **44 个文件**能推出执行块数；`24=24` 放行、`12≠24` 恰 1 条、`8 块列表 vs 24` 恰 1 条。
- **真实语料零命中**是预期：46 个带 `seed_rows` 的文件全是历史文件，没有一个带 `comparison`。
  这条闸只对今后新写的文件生效——证明的是"闸会响"，不是"语料变干净"。
- 自查抓到一个实现错误：第一版把 `unverifiable` 也算进 violations，与 773 §2 的"只报数不拦"矛盾，
  两条测试当场报红；改成"记桶但计入 with_identity"后 20 例全过。
- 顺带把两种 `seed_rows` 形状写清（dict vs list），避免重演 734 那种"字段名漂移"。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（771"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
