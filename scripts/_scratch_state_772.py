"""One-off: rewrite the header block of auto-state-agi.md for RSI round 771-772."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 10:05，二者不一致，记录备查）",
    "docs_cursor": "772",
    "round_line": "axisA（本轮做 RSI 771–772，下一轮回轴 A 773）",
    "next_axisA": "773 blocks 与 seed_rows 交叉校验：文件里声明的块数要等于实际跑过的块数，"
                  "把「取值可核」升级成「声明与执行一致」",
    "next_rsi": "774 先筛族再检验：固定清单 sparse_short6 @2350–2405k / sparse_mid6 @2410–2465k / "
                "sense_long @2470–2525k，只用**拟合侧**臂差筛（|臂差| > 0.02），选中后跑 L24；"
                "判据要求区间 + 符号 p<0.05 + 块多数为正；清单无人过筛判 no_family_with_effect",
    "last_rsi": "docs/771–772（跨族未测成：sparse_mid6 两带臂差 +0.013 / −0.014，装置闸 degenerate）",
    "blocking": "①交互项的逐命 Brier 优势：三对带（全 sparse_8）L24 全为正（+0.0015/+0.0097/+0.0068），"
                "两对过门、旧带门内；臂差不是解释；②**跨族还没测成**：sparse_mid6 这对带没有臂差"
                "（+0.013/−0.014 → degenerate），且其 Δ=+0.0029 的符号检验 62/144（p=0.113）不支持，"
                "均值是少数大块拉起来的；③两规格 Brier 在旧带 0.316–0.333 输给常数 0.2489；④旧均值运输闸"
                "是恒等式（748 §3），P5 改判 definitional（台账 4/4）；⑤族表覆盖 20/102（8/25 条带）；"
                "⑥IDENTITY 是第 5 道门（四键 + question 词表 + anchor/blocks 取值），历史仍豁免；"
                "⑦门只保证声明在册且合法，不保证为真；⑧760 的单调判据已作废；"
                "⑨registry 的 30 条 entry 没有 anchor 字段；⑩sparse_mid6 两臂存活差 ≈1.3% → 该族不适合"
                "做效应传输类检验，774 改为拟合侧先筛族",
    "last_blocks": "4,608 命（sparse_mid6，2290–2345k）；评估 144 单元",
    "last_mde": "0.001826（L24，CR1 G=6，t=2.571）",
    "last_verdict_word": "ladder_degenerate（跨族未测成；Δ=+0.0029 符号检验不支持）",
}

SECTION = """## 本轮（771–772，RSI）要点

- 771 把三对带之后的下一步定为**跨族**：`sparse_mid6`、窗口 2290–2345k、只跑 L24，
  并写明"C0 不要求 0/0/2304，那是 sparse_8 的事实"。
- 结果撞上装置闸：拟合带臂差 **+0.013021**、测试带 **−0.013889**，两侧都在 ±0.02 内且测试侧反号
  → **`ladder_degenerate`**，按预注册**不判**；点预测（crosses_family）被否证，但这是"没测成"，
  不是"跨族不成立"。
- 描述性数字：Δ = **+0.002917** [+0.001091,+0.004743]，MDE 0.001826，Brier 0.1339/0.1309；
  但**块 62/144、符号 p=0.113** —— 均值是少数大块拉起来的，符号检验不支持。
  这条与 763 的教训互为镜像：只看区间与洗牌会说"有"，加符号才看见"不普遍"。
- 装置事实：`sparse_mid6` 两臂存活差只有 ≈1.3%，本来就不该拿它做效应传输类检验；
  774 改成**先用拟合侧臂差筛族**（固定清单、不按结果挑），避免"看过答案再选题"。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（769"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
