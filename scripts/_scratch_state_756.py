"""One-off: rewrite the header block of auto-state-agi.md for RSI round 755-756."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 02:15，二者不一致，记录备查）",
    "docs_cursor": "756",
    "round_line": "axisA（本轮做 RSI 755–756，下一轮回轴 A 757）",
    "next_axisA": "757 让 comparison{arm,control,anchor,question_id} 成为新结果写入时的字段（先只告警两轮，"
                  "照 749 的节奏再收紧）；并把 v2 族表的覆盖脚注写进引用规范",
    "next_rsi": "758 用满 24 块拟合（留出带评估）看交互项优势是否归零：752 的 12 块给 +0.0023、"
                "756 的 18 块给 +0.0011，若 24 块归零则交互项这条路线结案",
    "last_rsi": "docs/755–756（四折：方向不稳；优势随拟合集增大减半）",
    "blocking": "①逐命 Brier 是唯一可违反的运输统计量：12 块拟合 +0.0023、18 块 +0.0011（洗牌 p=0.010），"
                "但四折只有 1 折过门、F1 符号为负且低于门 → direction_unstable；交互项换到的是方差不是偏差；"
                "②两规格 Brier 0.316–0.333 都输给常数 0.2489 → 逐命反事实不如基率；③旧均值运输闸是恒等式"
                "（748 §3），P5 已改判 definitional，台账计数 4/4；④族表覆盖 20/102（8/25 条带），"
                "272 条未登记 delta 里带身份的 0 条 → 身份不可恢复，引用 v2 必须带覆盖；⑤新结果必须写 "
                "comparison{}，757 先告警两轮再收紧",
    "last_blocks": "4,608 命（复用，零新命）；四折评估 288/288 单元",
    "last_mde": "0.000760（合并）/ 折内 0.001357–0.002170，CR1 G=12，t≈1.96",
    "last_verdict_word": "direction_unstable（1/4 折过门；优势随拟合集减半）",
}

SECTION = """## 本轮（755–756，RSI）要点

- 755 先写死四折设计（块 0–5 / 6–11 / 12–17 / 18–23，拟合其余 18 块、评估单折 6 块，12 带、
  CR1 G=12）与判据（同号且过门 ≥3 折才算稳定），并**更正 752 的笔误**：实际 12 带、g=12、
  t≈1.96，不是 6 带/G=6；752 原文不动。
- 结果：F1 **−0.000142**（MDE 0.0016，低于门）、F2 +0.000690（0.0017，低于门）、
  F3 **+0.002142**（0.0014，过门）、F4 +0.001674（0.0022，低于门）；合并 **+0.001091**
  [+0.000331,+0.001851]，MDE 0.000760，洗牌 p=0.010。
- 判决 **`direction_unstable`**（同号且过门只有 1 折）；预写点预测成立（不稳 + 至少一折相反）。
- **优势随拟合集变大减半**（12 块 +0.0023 → 18 块 +0.0011）→ 独立支持 752 的判断：交互项
  换到的是方差不是偏差；但它没被否证到零，只能说"约 +0.001，谈不上稳定"。
- 注意读法：F1 的负号**低于门**，不是"反向"（708→717、725→729 的老坑）。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（753"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
