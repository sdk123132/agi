"""One-off: rewrite the header block of auto-state-agi.md for RSI round 795-796."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 14:45，二者不一致，记录备查）",
    "docs_cursor": "796",
    "round_line": "axisA（本轮做 RSI 795–796，下一轮回轴 A 797）",
    "next_axisA": "797 台账重建：把 P7 以 `holds_threshold_only` 写进新台账（旧 5 条不动、P5 仍 definitional），"
                  "并附注「单调性 False、1 处倒挂」",
    "next_rsi": "798 预测层面收尾：用 theory/power.py 把 764/768/776 的 Brier 增益折成功效表"
                "（需要多少条带/多少命才能做出 0.004 的分辨力），不跑新命",
    "last_rsi": "docs/795–796（P7 判定：g=0.024306 → 第 2 条，Δ=+0.003731 < 0.004，p7_holds；但擦边 0.00027、"
                "且四点单调性已被打破 → 数对因错）",
    "blocking": "①预测层面成立：sparse_8 三对带两对过门、sparse_short6 跨族过门；②决策层面已结案"
                "（791 一次性条款）；③**P7 判为 `holds_threshold_only`**：条文成立（Δ=+0.003731 < 0.004），"
                "但**趋势已破**——g=0.024306 的新点 Δ 高于 g=0.042535 的旧点（0.0037 对 0.0015），"
                "单调性 False、1 处倒挂；这是 P6 那类「数对因错」的复刻，不得引作机制证据；"
                "④阈值型预测太容易擦边（余量仅 0.00027）→ 下次应预测关系而非切线；⑤理论覆盖从 0/11 起算，"
                "P7 是第一个事前写下的预测（pending → holds_threshold_only）；⑥均值运输闸是恒等式"
                "（748 §3，台账 4/4）；⑦族表覆盖 20/102；⑧IDENTITY 门含四键 + question 词表 + "
                "anchor/blocks/seeds 取值 + 两处账本交叉 + 账本必填；⑨门只保证声明在册且自洽；"
                "⑩760 单调判据作废；⑪registry 无 anchor 字段；⑫sparse_mid6@2290 两臂差 ≈1.3%；"
                "⑬均值过门、符号不过门四次（772/780/788/792）；⑭拟合带最优到留出带会反向（784）；"
                "⑮轴 A 账本全为 list 形",
    "last_blocks": "4,608 命（P7 判定带 2710–2765k）；评估 144 单元",
    "last_mde": "0.001946（P7 判定轮，CR1 G=6，t=2.571）",
    "last_verdict_word": "p7_holds（但仅 threshold-only：单调性 False、1 处倒挂）",
}

SECTION = """## 本轮（795–796，RSI）要点

- 795 按**位置**指定新带对（2710–2765k，选前未看臂差），先量 `g` 再套 P7 条款；判定由脚本落 JSON。
- 结果：`g = 0.024306` ≤ 0.045 → 套第 2 条（要求 Δ < 0.004）；L24 Δ = **+0.003731**
  [+0.001785,+0.005677]，MDE 0.001946 → **`p7_holds`**。
- **但两件事要一起写**：①擦边——离阈值只差 **0.00027**；②**趋势破了**——`g` 最小的新点拿到
  比 `g=0.0425` 旧点更高的 Δ（0.0037 对 0.0015），四点单调性 False、1 处倒挂。
  这就是 P6 那类「数对因错」：条文成立，条文背后的理由不成立。
- 因此 P7 只记 `holds_threshold_only`，**不得**引作"臂差越大优势越大"的机制证据。
- 流程本身是对的：预测先写下，才有资格发现"数对因错"；若只是事后总结，本轮会被写成
  "验证了 P7"，而那是假的。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（793"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
