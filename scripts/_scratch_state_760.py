"""One-off: rewrite the header block of auto-state-agi.md for RSI round 759-760."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 07:55，二者不一致，记录备查）",
    "docs_cursor": "760",
    "round_line": "axisA（本轮做 RSI 759–760，下一轮回轴 A 761）",
    "next_axisA": "761 两轮告警期满：把 axisA_identity_check.py --strict 接进 run_all_gates.py，并把 "
                  "comparison 四键的模板片段写进文档",
    "next_rsi": "762 修阶梯判据：预注册「分辨率感知的阶梯」——只比较差值 > 该相邻级 MDE 的台阶，"
                "外加「上一级过门、下一级不过门」的跨门判据；若仍只有最小拟合集可分辨，交互项路线以"
                "「仅在数据最少时可分辨」结案",
    "last_rsi": "docs/759–760（阶梯不单调：点预测被否证；判据缺陷；三级只有 L12 过门）",
    "blocking": "①逐命 Brier 是唯一可违反的运输统计量（12 块 +0.0023、18 块 +0.0011），但四折只有 "
                "1 折过门 → direction_unstable；②两规格 Brier 0.316–0.333 都输给常数 0.2489；③旧均值"
                "运输闸是恒等式（748 §3），P5 改判 definitional（台账 4/4）；④族表覆盖 20/102"
                "（8/25 条带），272 条未登记 delta 里带身份的 0 条；⑤IDENTITY 规则上线但只告警"
                "（历史 52 文件/447 节点全豁免、0 违约），761 收紧；⑥v2 引用规范已机读化；"
                "⑦**760 的单调判据是坏的**：要求点估计严格排序，而 L18 与 L24 的点估计只差 0.001685，"
                "小于两级 MDE（0.00188/0.00194）→ 结论只能是 non_monotone，不得引用任何单调性；"
                "762 修判据后重判",
    "last_blocks": "4,608 命（复用，零新命）；评估集固定 144 单元（6 带 × 24 块）",
    "last_mde": "L12 0.000990 / L18 0.001880 / L24 0.001939，CR1 G=6，t=2.571",
    "last_verdict_word": "non_monotone（点预测被否证；判据缺陷待 762 修）",
}

SECTION = """## 本轮（759–760，RSI）要点

- 759 换了一个自洽的阶梯：**评估集固定**（6 条测试带 × 24 块），只让拟合数据涨
  （L12/L18/L24 块，均在 6 条拟合带内）；并写明它与 752/756 的块留一阶梯不可拼。
- 装置两项逐位通过：拟合带臂差 **0.042535**、锚点 **0/0/2304**、评估带臂差 **0.059028**。
- 结果：L12 **+0.005691**（MDE 0.000990，**过门**）、L18 **−0.000196**（0.001880，门内）、
  L24 **+0.001489**（0.001939，门内）→ 点估计不单调 → 判决 **`non_monotone`**，
  点预测被否证；按预注册**不写**"交互项路线结案"。
- **自我更正**：单调判据本身是坏的——L18 与 L24 只差 0.001685，小于两级 MDE，我却要求
  点估计严格排序。这与 747 的 A1 同类：把装置分辨不出的量写进了判据。762 另开预注册修。
- 描述性事实（不进判决）：三级只有 L12 过门；与 756"四折只有一折过门"形状一致 →
  "交互项的可分辨优势只在数据最少时成立"。
- 顺带零漂移：L24 的 +0.001489 与 752 跨带描述格逐位相同（同一设计，跨脚本）。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（757"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
