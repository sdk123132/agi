"""One-off: rewrite the header block of auto-state-agi.md for RSI round 787-788."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 13:05，二者不一致，记录备查）",
    "docs_cursor": "788",
    "round_line": "axisA（本轮做 RSI 787–788，下一轮回轴 A 789）",
    "next_axisA": "789 SCM 线收口 + 声明表更新：把 748–788 的结论逐条挂 theory_id 或标 empirical_only；"
                  "规则层不再加字段",
    "next_rsi": "790 一次性确认：三对带 × 24 块（432 块单元，MDE 预计 ~0.017）在新带上重跑同一 logistic "
                "选臂器，判据不变；Δ 仍正且块多数成立 → 决策价值成立；否则决策层面结案，RSI 回到预测层面。"
                "只做这一次确认，不做「加到显著为止」",
    "last_rsi": "docs/787–788（四变量 logistic：方向准确率 0.7139 可学，收益仍尾部驱动 → undecidable）",
    "blocking": "①交互项的逐命 Brier 优势：sparse_8 三对带两对过门；sparse_short6 跨族过门（Δ=+0.004621，"
                "91/144，符号 p=0.0019，臂序相反）；②决策层面三种形态都试过：SCM（退化/略亏 0.0043）、"
                "单阈值（−0.0816，反向）、四变量 logistic（+0.0365，MDE 0.0307，但 59/144、洗牌 p=1.000）"
                "→ 均未给出稳定增益；③**方向可学**：logistic 留出集符号准确率 **0.7139**（拟合 0.7087）——"
                "信息存在，但 0/1 存活的方差把它埋掉（多数命两臂同结果）；④oracle 天花板 0.208 vs 可达 ~0.074；"
                "⑤两规格 Brier 在旧带 0.316–0.333 输给常数 0.2489；⑥旧均值运输闸是恒等式（748 §3），"
                "P5 改判 definitional（台账 4/4）；⑦族表覆盖 20/102；⑧IDENTITY 门含四键 + question 词表 + "
                "anchor/blocks/seeds 取值 + 两处账本交叉 + 账本必填；⑨门只保证声明在册且自洽；"
                "⑩760 单调判据作废；⑪registry 无 anchor 字段；⑫sparse_mid6@2290 两臂差 ≈1.3%；"
                "⑬均值过门、符号不过门三次（772 的 62/144、780 的 77/144、788 的 59/144）；"
                "⑭拟合带最优到留出带会反向（784）；⑮轴 A 账本全为 list 形；"
                "⑯决策层只差一次确认（790），不做迭代加到显著",
    "last_blocks": "4,608 命（sparse_8 2160/2190 那对带）；评估 144 块",
    "last_mde": "0.030730（logistic 对常数，CR1 G=6，t=2.571）",
    "last_verdict_word": "logistic_undecidable（方向 0.7139 可学，收益 59/144 不普遍）",
}

SECTION = """## 本轮（787–788，RSI）要点

- 787 试决策层面的最后一种简单形态：四变量（`E20`/`M20`/`C20`/`spawn`）logistic 直接学
  "这一条命换臂会不会提高存活"（标签是实测 `y1 > y0`，同块同种子两臂都跑过）。
- **硬结果**：留出集**符号准确率 0.7139**（拟合 0.7087）——**信息是存在的**，且没有过拟合迹象；
  系数方向讲得通（`E20` −1.51、`spawn` −0.74：能量高、距离远都不该换臂）。
- **但收益仍站不住**：Δ = **+0.036458** [+0.005728,+0.067189]，MDE 0.030730，**59/144** 块为正
  （41%），符号 p=0.0369（显著少于一半），洗牌 p=1.000 → **`logistic_undecidable`**。
- 解释：多数命两臂结果相同，"哪一臂更好"只在少数命上有内容；0.71 的准确率乘上去，期望增益很小，
  被 0/1 存活的方差埋掉。**方向可学 ≠ 收益可测。**
- 决策三种形态（SCM / 单阈值 / logistic）都试过，均未给出稳定增益；790 只做**一次**精度更高的确认。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（785"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
