"""One-off: rewrite the header block of auto-state-agi.md for RSI round 810-811."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 18:15，二者不一致，记录备查）",
    "docs_cursor": "811",
    "round_line": "axisA（本轮做 RSI 810–811，下一轮回轴 A 812）",
    "next_axisA": "812 把 avoidable_gap_check.py --strict 接进 run_all_gates.py（第 6 项），并加校验："
                  "引用的 Cxx 必须在正文出现对应关键词（防仪式性填空）",
    "next_rsi": "813 功效线收口：不跑任何东西，用已落盘的 block_digest 写一页「这台装置上分辨 0.004 需要"
                "多大样本」的最终答案（分窗口 2–10 条带），并明确不可外推到跨窗口/跨族",
    "last_rsi": "docs/810–811（分窗口功效：σ 0.0064–0.0188、0.004 需 2–10 条带；576 块 digest 落盘）",
    "blocking": "①**待 owner 一句话**：`power.py` 的 `z·τ` 地板与自身公式矛盾（801）；803/807/811 已量化"
                "（同一批数：2–10 条带 vs 全部 floor）；②**σ 跨窗口差三倍**（0.0064–0.0188）→ 池化 σ/τ "
                "都是混合物，功效必须分窗口；③**效应最大 ≠ 好分辨**：W2 的 Δ 最大却最贵（0.004 需 10 条带），"
                "W4 只需 2 条；④125 块 digest 已落盘（sha 71e0e041…），功效分析不再重跑；"
                "⑤到期检查只到「说明」（809），812 收紧；⑥声明表 12 行、可判伪仍 0/12；"
                "⑦预测层面成立：sparse_8 三对带两对过门、sparse_short6 跨族过门；⑧决策层面已结案（791）；"
                "⑨P7 判 holds_threshold_only；⑩W1 的复现是代数恒等；⑪台账语义已分开（failed 只查 P1–P4）；"
                "⑫均值运输闸是恒等式（748 §3）；⑬族表覆盖 20/102；⑭IDENTITY 门含四键 + question 词表 + "
                "anchor/blocks/seeds 取值 + 两处账本交叉 + 账本必填；⑮760 单调判据作废；"
                "⑯registry 无 anchor 字段；⑰sparse_mid6@2290 两臂差 ≈1.3%；"
                "⑱均值过门、符号不过门四次（772/780/788/792）；⑲拟合带最优到留出带会反向（784）",
    "last_blocks": "18,432 命（四窗口同种子复核）；576 个块值落盘（digest sha 71e0e04165a2d689）",
    "last_mde": "0.001946（k=6, m=24, z=2.571 锚点）；四窗口 0.004 的目标条数 2 / 10 / 3 / 2",
    "last_verdict_word": "per_window_power_reported（σ 0.0064–0.0188；0.004 需 2–10 条带；digest 可复算）",
}

SECTION = """## 本轮（810–811，RSI）要点

- 807 之后功效必须**分窗口**算：四个窗口各自 σ/τ，不共用。
- 结果：σ = **0.009287 / 0.018783 / 0.011756 / 0.006373**（差三倍）；τ_w = 0 / 0.002752 / 0 / 0.001321。
  目标 0.004 的所需条数 = **2 / 10 / 3 / 2**。
- **效应最大 ≠ 好分辨**：W2 的 Δ 最大（+0.0097），但 σ 也最大、τ_w 唯一非零，所以它要 **10 条带**；
  W4 只要 **2 条**。我的预测（每个窗口 k ≤ 3）因此被否证——我下意识把"效应大"当成了"好分辨"。
- **576 个块值已落盘**（`block_digest`，sha `71e0e04165a2d689`），由它重算的四个 Δ 与本次一致
  （≤1e-9）。800/802/806/810 四次重跑同一批种子的循环**到此为止**。
- 门禁 **5 checks 全绿**；`design_check` 两文 0 issue（811 首稿缺 MDE 锚点，已补）。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（808"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
