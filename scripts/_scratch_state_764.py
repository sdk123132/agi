"""One-off: rewrite the header block of auto-state-agi.md for RSI round 763-764."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 08:35，二者不一致，记录备查）",
    "docs_cursor": "764",
    "round_line": "axisA（本轮做 RSI 763–764，下一轮回轴 A 766）",
    "next_axisA": "766 把 5 个 question_id 写成受控词表（configs），否则字段有了、键对不上，等于没写",
    "next_rsi": "765 第三对带（拟合 2225000–2245000、测试 2250000–2270000），只报 L24 的 Δ 与区间；"
                "下界 > 0 判 third_pair_clears，门内判 third_pair_inside_gate，同时记录每对带臂差（N=3 不做回归）",
    "last_rsi": "docs/763–764（新带三级全过门；advantage_persists；我的预测被否证；两对带判词相反 → 带条件）",
    "blocking": "①**交互项的样本外优势是带条件的**：旧带（2090–2145k）只有 L12 过门、判 non_monotone；"
                "新带（2160–2215k）三级全过门、L24 = +0.0097 且下界 +0.0047 → advantage_persists；"
                "两对带的 L24 相差 0.0139，远大于区间宽 → 带间异质是真的，但只有两对；"
                "②两规格 Brier 在旧带上 0.316–0.333 输给常数 0.2489，新带上 inter 0.3046–0.3069（常数基線未在新带算）；"
                "③旧均值运输闸是恒等式（748 §3），P5 改判 definitional（台账 4/4）；④族表覆盖 20/102（8/25 条带）；"
                "⑤IDENTITY 已是第 5 道门（762），历史仍豁免；⑥question_id 尚未受控，766 处理；"
                "⑦760 的单调判据已作废（点估计排序），763 换成「差值 > 自身 MDE」的判据",
    "last_blocks": "4,608 命（新带 2160–2215k）；评估集固定 144 单元（6 带 × 24 块）",
    "last_mde": "L12 0.006493 / L18 0.006914 / L24 0.004953；L12−L24 差值 MDE 0.002076",
    "last_verdict_word": "advantage_persists（新带，三级全过门；旧带仍 non_monotone）",
}

SECTION = """## 本轮（763–764，RSI）要点

- 760 的判据是坏的（拿低于 MDE 的点估计差排序）。763 **不在旧数上改判据**，而是换一批新带
  （拟合 2160000–2185000、测试 2190000–2215000）重做阶梯，并把判据换成"只比差值 > 自身 MDE"。
- 结果与 760 相反：L12 **+0.017587**（MDE 0.006493）、L18 **+0.016510**（0.006914）、
  L24 **+0.009696**（0.004953）——**三级全部过门**；L12−L24 = **+0.007891**，差值 MDE 0.002076
  → 落差本身可分辨。判词 **`advantage_persists`**，我的点预测**被否证**。
- 于是得到一条更硬也更有限制的话：**交互项的可分辨样本外优势是带条件的**。同样代码、同样判据，
  旧带只有 L12 过门，新带三级全过门；两对带的 L24 相差 0.0139，远大于区间宽。
- 机制细节：随拟合数据增加，plain 的 Brier 0.3245→0.3143，inter 0.3069→0.3046 —— 差距收窄
  主要因为 plain 追上来了，不是 inter 变差。
- 边界：只有两对带，N=2 不能说"随臂差单调"，也不能说哪对更典型；765 用第三对带定夺。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（761"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
