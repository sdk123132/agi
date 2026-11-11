"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 789-790."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 13:30，二者不一致，记录备查）",
    "docs_cursor": "790",
    "round_line": "rsi（本轮做轴 A 789–790，下一轮回 RSI 791）",
    "next_axisA": "792 在下一个预测类实验之前写下 P7：把「交互项在什么条件下可分辨」写成可判伪预测，"
                  "而不是再补一次事后标签",
    "next_rsi": "791 一次性确认：三对带 × 24 块（432 块单元，MDE 预计 ~0.017）在新带上重跑同一 logistic "
                "选臂器，判据不变；仍正且块多数成立 → 决策价值成立，否则决策层面结案。只做这一次",
    "last_axisA": "docs/789–790（SCM 线收口：11 条结论，按 id 1/11、按可判伪预测 0/11）",
    "blocking": "①预测层面成立：sparse_8 三对带两对过门、sparse_short6 跨族过门（Δ=+0.004621，91/144，"
                "臂序相反）；②决策层面三种形态全败（SCM 退化/略亏、单阈值 −0.0816、logistic 方向 0.7139 "
                "但 59/144）→ 只差 791 一次确认；③**理论覆盖 0/11**：748–788 十一个结论里唯一挂得上的是 P5，"
                "而 P5 是恒等式 → 全部 empirical_only，不得引作「已验证的预测」；④均值运输闸是恒等式"
                "（748 §3，台账 4/4）；⑤族表覆盖 20/102（8/25 条带）；⑥IDENTITY 门已含四键 + question 词表 "
                "+ anchor/blocks/seeds 取值 + 两处账本交叉 + 账本必填；⑦门只保证声明在册且自洽；"
                "⑧760 单调判据作废；⑨registry 无 anchor 字段；⑩sparse_mid6@2290 两臂差 ≈1.3%；"
                "⑪均值过门、符号不过门三次（772/780/788）；⑫拟合带最优到留出带会反向（784）；"
                "⑬轴 A 账本全为 list 形；⑭重尾收益是这套装置的性质，不是偶发",
    "last_blocks": "0 命（审计轮）；11 条结论、11 个文档引用",
    "last_mde": "不适用（零命；判的是「编号能否事前挂上」的布尔型问题）",
    "last_verdict_word": "forward_coverage_measured（by id 1/11，可判伪 0/11）",
}

SECTION = """## 本轮（789–790，轴 A）要点

- 746 量的是旧账（知道结局后贴的）；本轮**往前挂**：748–788 的 11 条结论逐条对账
  "有没有哪条 P* 在它之前写过这个预测"。
- 结果：**按 id 覆盖 1/11（0.0909）、按可判伪预测覆盖 0/11（0.0000）**。唯一挂上的是 P5
  （运输偏差=带差），而 P5 已被 748 证明是**恒等式**，标 `definitional`，不算验证。
- 原因不是结论差：P1–P4 讲精度/比特/熵/存活率，748–788 讲逐命评分/跨族/决策价值，**两套问题
  没有交点**。这 10 条只能以 `empirical_only` 引用。
- 收口三句：**预测层面成立**（两族、含臂序相反）；**决策层面未建立**（三种形态全败）；
  **装置层面有两条硬结论**（均值闸是恒等式、块级收益重尾）。
- 教训直接变成下一轮动作：792 要在**下一个预测类实验之前**写 P7，不是再补事后标签。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（787"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
