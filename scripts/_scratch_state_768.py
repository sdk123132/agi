"""One-off: rewrite the header block of auto-state-agi.md for RSI round 767-768."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 09:15，二者不一致，记录备查）",
    "docs_cursor": "768",
    "round_line": "axisA（本轮做 RSI 767–768，下一轮回轴 A 770）",
    "next_axisA": "770 给 comparison 的 anchor 与 blocks 加取值校验（现在 anchor 写 30 也能过门）",
    "next_rsi": "769 换族：同样 L24 设计，族换 sparse_mid6，窗口 2290–2345k（拟合 2290000–2315000、"
                "测试 2320000–2345000）；Δ ≥ 该族 MDE 且下界 > 0 判 advantage_crosses_family，"
                "门内判 family_inside_gate",
    "last_rsi": "docs/767–768（第三对带过门；三对带 L24 全为正，差别在可分辨；臂差解释不成立）",
    "blocking": "①交互项的逐命 Brier 优势：三对带 L24 全为正（+0.0015 / +0.0097 / +0.0068），"
                "两对过门、一对（旧带）门内且点估计低于其 MDE → 764 的「带条件」收窄为「符号一致、"
                "可分辨性不同」；臂差不是解释（第三对带测试带臂差最小却 Δ 最大）；②两规格 Brier 在旧带 "
                "0.316–0.333 输给常数 0.2489；③旧均值运输闸是恒等式（748 §3），P5 改判 definitional"
                "（台账 4/4）；④族表覆盖 20/102（8/25 条带）；⑤IDENTITY 是第 5 道门、question_id 受控"
                "（5 个 id），历史仍豁免；⑥门只保证声明在册、不保证为真；⑦760 的单调判据已作废；"
                "⑧三对带仍未出族（全部 sparse_8），769 跨族检验",
    "last_blocks": "4,608 命（第三对带 2225–2280k）；评估 144 单元（6 带 × 24 块）",
    "last_mde": "0.001206（L24，CR1 G=6，t=2.571）",
    "last_verdict_word": "third_pair_clears",
}

SECTION = """## 本轮（767–768，RSI）要点

- 767 只跑 L24（764 §5 的约定），第三对带 2225–2280k，判据 C1 挂在区间上。
- 结果：Δ = **+0.006848** [+0.005642, +0.008055]，MDE **0.001206**，103/144 块为正，洗牌 p=0.000
  → **`third_pair_clears`**；点预测（+0.004…+0.020）**成立**。
- **三对带并排**：L24 = +0.0015（旧带，MDE 0.0019，门内）/+0.0097（2160 带，MDE 0.0050，过门）
  /+0.0068（本轮，MDE 0.0012，过门）。**符号全为正**，差别在"能不能分辨"——旧带是"定不下来"，
  不是"没有"（跨 0 误读的老坑，不能再踩）。
- **臂差解释被否**：本轮测试带臂差 0.0347 是三对里最小，Δ 却比旧带大 4 倍；764 当时写死
  "N=3 不做回归"，所以没有把"随臂差走"升级成结论，这轮直接作废它。
- 仍是同一族（`sparse_8`）三对窗口：结论边界是"族内跨带"，769 换族才能说跨族。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（765"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
