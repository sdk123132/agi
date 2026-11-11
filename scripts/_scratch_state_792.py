"""One-off: rewrite the header block of auto-state-agi.md for RSI round 791-792."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 13:55，二者不一致，记录备查）",
    "docs_cursor": "792",
    "round_line": "axisA（本轮做 RSI 791–792，下一轮回轴 A 793）",
    "next_axisA": "793 在下一个预测类实验之前写下 P7：把「交互项在什么条件下可分辨」写成可判伪预测"
                  "（790 §6 的排期）；这是把 0/11 覆盖率变成下一次不再为 0 的唯一办法",
    "next_rsi": "794 决策线已结案，回到预测层面收尾：把 764/768/776 的 Brier 增益折成功效表"
                "（用 theory/power.py 的公式，不跑新命）",
    "last_rsi": "docs/791–792（决策确认：均值 +0.048 [0.037,0.059]、MDE 0.0111，但 196/432 块为正 → "
                "undecidable，按一次性条款结案）",
    "blocking": "①预测层面成立：sparse_8 三对带两对过门、sparse_short6 跨族过门（Δ=+0.004621，91/144，"
                "臂序相反）；②**决策层面已结案**（791 的一次性条款）：三倍样本后均值 +0.048032 "
                "[+0.036943,+0.059122]、MDE 0.011090、下界远超 0，但 **196/432（45.4%）** 块为正、"
                "符号 p=0.0605 → `decision_value_undecidable`；含义是「期望值为正、中位块为负」的风险画像，"
                "不是稳定增益；不再迭代，重开需另写预注册；③方向可学已独立复现：788 的 0.7139 对 792 的 "
                "0.7166（拟合 0.7272）；④理论覆盖 0/11（790）→ 793 写 P7；⑤均值运输闸是恒等式（748 §3，"
                "台账 4/4）；⑥族表覆盖 20/102；⑦IDENTITY 门含四键 + question 词表 + anchor/blocks/seeds "
                "取值 + 两处账本交叉 + 账本必填；⑧门只保证声明在册且自洽；⑨760 单调判据作废；"
                "⑩registry 无 anchor 字段；⑪sparse_mid6@2290 两臂差 ≈1.3%；"
                "⑫均值过门、符号不过门四次（772/780/788/792）；⑬拟合带最优到留出带会反向（784）；"
                "⑭轴 A 账本全为 list 形",
    "last_blocks": "13,824 命（三对新带 2530–2705k）；评估 432 块单元（18 带 × 24 块）",
    "last_mde": "0.011090（确认轮，CR1 G=18，t≈1.96）",
    "last_verdict_word": "decision_value_undecidable（+0.048032，196/432 块为正；一次性条款结案）",
}

SECTION = """## 本轮（791–792，RSI）要点

- 791 是一次性判定：三对新带（2530–2705k）、合并训练 18 条拟合带、评估 18 条测试带 = **432 块单元**，
  模型与超参**完全沿用 787**（只换样本量）。
- 结果：Δ = **+0.048032** [+0.036943,+0.059122]，MDE **0.011090**，下界远超 0；但 **196/432（45.4%）**
  块为正、符号 p=0.0605 → **`decision_value_undecidable`**。词对了、幅度预测（[0.01,0.04]）被否证。
- **含义要写准**：期望值为正、**中位块为负**——多数块略亏、少数块大赚，是风险画像，不是稳定增益。
  按一次性条款**决策层面结案**；重开须另写预注册并说明为何此判定不足。
- **方向可学被独立复现**：788 的 0.7139 → 792 的 **0.7166**（拟合 0.7272），不同带、不同样本，数字几乎相同。
- 判据第四次拦下「均值过门、符号不过门」（772/780/788/792）——收益确实集中在少数块。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（789"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
