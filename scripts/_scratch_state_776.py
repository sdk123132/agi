"""One-off: rewrite the header block of auto-state-agi.md for RSI round 775-776."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 10:50，二者不一致，记录备查）",
    "docs_cursor": "776",
    "round_line": "axisA（本轮做 RSI 775–776，下一轮回轴 A 777）",
    "next_axisA": "777 seed_rows 成为新文件的必填项（现在「没有执行账本」只报数，等于允许新文件不带账本）；"
                  "先告警一轮再收紧",
    "next_rsi": "778 从「预测更准」到「选择更好」：用拟合好的 SCM 给每条命选预测存活更高的臂，"
                "在留出带上比实测存活（块级配对 + CR1），判据要求差异 ≥ MDE 且符号检验通过；"
                "否则结论是「预测增益换不到决策增益」",
    "last_rsi": "docs/775–776（跨族过门：sparse_short6，臂序相反仍 Δ=+0.0046）",
    "blocking": "①交互项的逐命 Brier 优势：sparse_8 三对带 L24 全为正（+0.0015/+0.0097/+0.0068），"
                "两对过门；**sparse_short6 跨族过门**（Δ=+0.004621，MDE 0.001842，区间下界 +0.002779，"
                "91/144 块为正，符号 p=0.0019），且该族臂序是反的（拟合 −0.037、测试 −0.049）；"
                "②跨族用拟合侧筛（固定清单第一个即过），后两个候选未跑；③两规格 Brier 在旧带 0.316–0.333 "
                "输给常数 0.2489；④旧均值运输闸是恒等式（748 §3），P5 改判 definitional（台账 4/4）；"
                "⑤族表覆盖 20/102（8/25 条带）；⑥IDENTITY 是第 5 道门（四键 + question 词表 + anchor/blocks "
                "取值 + blocks×seed_rows 交叉），历史仍豁免；⑦门只保证声明在册且自洽，不保证为真；"
                "⑧760 的单调判据已作废；⑨registry 的 30 条 entry 没有 anchor 字段；"
                "⑩sparse_mid6@2290 两臂差 ≈1.3% 不可用；⑪seed_rows 仍非必填，777 先告警再收紧",
    "last_blocks": "4,608 命（L24）+ 2,304 命（筛族）；评估 144 单元",
    "last_mde": "0.001842（L24，CR1 G=6，t=2.571）",
    "last_verdict_word": "advantage_crosses_family（sparse_short6；臂序相反仍过门）",
}

SECTION = """## 本轮（775–776，RSI）要点

- 775 把"换族"改成**先筛后测**：固定清单（sparse_short6 / sparse_mid6 / sense_long），
  只用**拟合侧**臂差筛（|gap| > 0.02），选中后跑 L24——筛选不碰评估侧，避免看过答案再选题。
- 结果：第一个候选 `sparse_short6` 拟合侧 gap **−0.037326** 即过筛；L24 Δ = **+0.004621**
  [+0.002779, +0.006463]，MDE 0.001842，**91/144** 块为正，符号 p=0.0019，洗牌 p=0.000
  → **`advantage_crosses_family`**，点预测成立。
- **关键结构**：该族臂序是**反的**（拟合 −0.037、测试 −0.049，候选臂更差），Δ 仍为正 →
  这套反事实抓的不是"哪个臂存活高"这个常数，而是"效应随状态变化"那一部分。
  与 772 的形状对比：那时只有区间与洗牌好看、符号 62/144 不支持；这次四项全中。
- 筛族机制按设计工作：后两个候选**没有跑**，顺序是预注册写死的。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（773"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
