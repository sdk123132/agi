"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 793-794."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 14:20，二者不一致，记录备查）",
    "docs_cursor": "794",
    "round_line": "rsi（本轮做轴 A 793–794，下一轮回 RSI 795）",
    "next_axisA": "797 P7 判完后的台账重建：把 P7 与本次登记写进新台账文件，旧的 5 条不动（只增不改）",
    "next_rsi": "795 判 P7：**按位置预先指定**一对新带（不看臂差挑），先量 device.fit_gap，再按 793 §3 "
                "的对应条款判；灰色地带（0.045–0.060）只记录不判；判完 796 把状态从 pending 改为 "
                "holds/refuted（新文件名，不改旧账）",
    "last_axisA": "docs/793–794（P7_resolvability_scaling 登记为 pending，校验 R1–R5 全过）",
    "blocking": "①预测层面成立：sparse_8 三对带两对过门、sparse_short6 跨族过门；②决策层面已结案"
                "（791 一次性条款，+0.048 但 196/432 块为正）；③理论覆盖 0/11（790）→ **P7 已登记 pending**"
                "（793/794），下一次同类实验即可判；④**P7 的前提要小心**：阈值 0.060/0.045 来自三点，"
                "是经验规律不是机制推导；跨族点（772）在登记时就标 out，不得事后改口径；"
                "⑤均值运输闸是恒等式（748 §3，台账 4/4）；⑥族表覆盖 20/102；⑦IDENTITY 门含四键 + "
                "question 词表 + anchor/blocks/seeds 取值 + 两处账本交叉 + 账本必填；⑧门只保证声明在册"
                "且自洽；⑨760 单调判据作废；⑩registry 无 anchor 字段；⑪sparse_mid6@2290 两臂差 ≈1.3%；"
                "⑫均值过门、符号不过门四次（772/780/788/792）；⑬拟合带最优到留出带会反向（784）；"
                "⑭轴 A 账本全为 list 形；⑮P7 判完前不得计入「成立」的计数",
    "last_blocks": "0 命（登记轮）；3 个 in-scope 先验点 + 1 个 out-of-scope",
    "last_mde": "不适用（零命；判的是登记是否可判伪）",
    "last_verdict_word": "p7_registered_pending",
}

SECTION = """## 本轮（793–794，轴 A）要点

- 790 量出理论覆盖 0/11；本轮补上那一格：**在下一个预测类实验之前**写下
  `P7_resolvability_scaling`，状态 **pending**。
- P7 正文：`sparse_8` 新带对、24 块、只判 L24；拟合带臂差 `g ≥ 0.060` → Δ ∈ [+0.004, +0.015]
  且过 MDE；`g ≤ 0.045` → Δ < +0.004；`g ∈ (0.045, 0.060)` 不预测。
- 先验三点（760/764/768）在"臂差→Δ"上单调；772 的跨族点在**登记时就标 out-of-scope**
  （不同族、Brier 尺度不同）——先划范围，再谈拟合。
- 校验：R1 结构、R2 前件可测（`device.fit_gap`，判定前就测得到）、R3 四点数字与 JSON 逐位一致、
  R4 pending 不入台账计数。**台账脚本本轮没改**（只增不改）。
- 边界写清：阈值来自三点，是**经验规律**不是机制推导；判伪只说明规则不成立，不说明交互项无用。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（791"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
