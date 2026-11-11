"""One-off: rewrite the header block of auto-state-agi.md for RSI round 799-800."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 15:40，二者不一致，记录备查）",
    "docs_cursor": "800",
    "round_line": "axisA（本轮做 RSI 799–800，下一轮回轴 A 801）",
    "next_axisA": "801 把 power.py 的矛盾写进 blocking 并请 owner 裁定：要么承认 bands_needed 的地板语义"
                  "（同时把公式改成「新带预测」口径），要么改守卫与 test_heterogeneity_puts_a_floor_on_precision"
                  "（那要在 docs 留更正记录）；本轮只报告、不动代码与测试",
    "next_rsi": "802 τ 的敏感性：用 6 个带均值自举给出 τ 的区间，再把 800 §4 的两套表按 τ 的下/上界各算一遍，"
                "让「要多大样本」有一个带误差的答案",
    "last_rsi": "docs/799–800（功效表：σ=0.006373、τ=0.001321；0.004→2 带；撞出 bands_needed 地板与公式矛盾）",
    "blocking": "①预测层面成立：sparse_8 三对带两对过门、sparse_short6 跨族过门；②决策层面已结案（791）；"
                "③P7 判 holds_threshold_only（783 条 0.003731<0.004，擦边 0.00027；四点单调性 False）；"
                "④**power.py 内部矛盾**：`bands_needed` 的 `z·τ` 地板与模块自己的 `Var=τ²/k+σ²/(km)` 不符"
                "（后者随 k 趋于 0），且被 `test_heterogeneity_puts_a_floor_on_precision` 钉住 → 需 owner 裁定，"
                "本轮未改代码/测试；⑤**W1 的复现是代数恒等**（矩估计代回公式 ≡ Var(带均值)/k），不能当作"
                "「理论模块描述数据」的证据；⑥功效答案分两套：0.004→2 带（一致）、0.002→6 带（公式）／不可能"
                "（API）；⑦台账语义已分开（failed 只查 P1–P4；P5 definitional、P7 threshold-only）；"
                "⑧覆盖率仍 4 条可判伪，748–788 的 11 条 empirical_only；⑨均值运输闸是恒等式（748 §3）；"
                "⑩族表覆盖 20/102；⑪IDENTITY 门含四键 + question 词表 + anchor/blocks/seeds 取值 + "
                "两处账本交叉 + 账本必填；⑫760 单调判据作废；⑬registry 无 anchor 字段；"
                "⑭sparse_mid6@2290 两臂差 ≈1.3%；⑮均值过门、符号不过门四次（772/780/788/792）；"
                "⑯拟合带最优到留出带会反向（784）",
    "last_blocks": "4,608 命（同种子复核 2710–2765k）；144 块单元",
    "last_mde": "0.001946（k=6, m=24, z=2.571）；表：k=20 → 0.001066",
    "last_verdict_word": "power_table_consistent（但 W1 是代数恒等、地板规则与公式矛盾）",
}

SECTION = """## 本轮（799–800，RSI）要点

- 799 要把 Brier 增益折成功效：`Var=τ²/k+σ²/(km)` 缺 τ、σ，台账没存逐块值 → **同种子复核**
  2710–2765k（4,608 命，14.8 s），Δ 逐位等于 **+0.003731**（零漂移）。
- 分解：σ=**0.006373**、τ=**0.001321**；公式 MDE 在 k=6/m=24 处 **0.001946**，与 795 实测相同。
- 表：k=6→20 的 MDE 从 0.001946 降到 0.001066；**0.004 只需 2 条带**（我原猜 6，错）。
- **两处装置发现**：
  1. W1 的"完美复现"是**代数恒等**（矩估计代回公式 ≡ Var(带均值)/k），不能当经验验证；
  2. `bands_needed` 的 **z·τ 地板**与模块自己的公式矛盾（Var 随 k 趋于 0，没有地板；
     z·τ 是"预测新带"的半径），而这条守卫被既有测试钉住 → **只报告、不改代码/测试**，升级给人。
- 结论：0.004→2 带（两套一致）；0.002→6 带（公式）或"不可能"（API）。答案取决于裁哪一套。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（797"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
