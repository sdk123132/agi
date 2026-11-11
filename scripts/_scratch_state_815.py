"""One-off: rewrite the header block of auto-state-agi.md for RSI round 814-815."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 18:45，二者不一致，记录备查）",
    "docs_cursor": "815",
    "round_line": "axisA（本轮做 RSI 814–815，下一轮回轴 A 816）",
    "next_axisA": "816 把 Cxx 关键词表反向用一次：扫 748–788 的结果文档，看哪些缺口当年其实"
                  "提到过（区分「没意识到」与「意识到但没写成预测」），纯读不改文件",
    "next_rsi": "817 决策线风险画像单写一页（791 已结案 decision_value_undecidable，但"
                "「期望正、中位块负」这个形状还没单独写清）；备选：785 种子数交叉扩容",
    "last_rsi": "docs/814–815（功效收口：0.004 的价目表 + 6 条带下的各窗口 MDE；预期被否证）",
    "last_blocks": "0 命（收口轮，只重算已落盘的 576 块 digest）",
    "last_mde": "6 条带下各窗口 MDE：W1 0.001990 / W2 0.004954 / W3 0.002519 / W4 0.001946",
    "last_verdict_word": "power_closeout_partial（C1/C2 过；C3 报出一个 below_mde：W1）",
}

SECTION = """## 本轮（814–815，RSI）要点

- **功效线收口**：`scripts/power_closeout.py` 只读 811 的 JSON，用同一个 `bands_for`（Z=2.571、m=24）
  重算 0.004 的价目表，**逐窗口 k 与 811 存的 `formula_k` 完全相同**（C1 过）；digest sha
  `71e0e04165a2d689`、576 块、`digest_reproduces`/`zero_drift` 均真（C2 过）。**零新命**。
- **价目表**：分辨 0.004 需要 W1/W4 **2 条带**（48 块）、W3 **3 条**（72 块）、W2 **10 条**（240 块）；
  k 展布 (2, 10)，最贵与最便宜差**五倍**。
- **补上一个此前没答案的数**：在真跑过的 6 条带 × 24 块上，各窗口 MDE 为 0.001990 / 0.004954 /
  0.002519 / 0.001946；实测 Δ/MDE 为 0.75 / 1.96 / 2.72 / 1.92。
- **我的预期被否证**：814 写的是"W2 是唯一 below_mde"，实测是 **W1**（Δ=+0.001489 < MDE 0.001990）。
  原因：可判性取决于 Δ/σ，不是 σ；W2 的 σ 最大但 Δ 也最大（+0.009696）。上一轮把
  "σ 大 = 最贵"与"σ 大 = 最不可判"混成一句，**本轮更正**。（760 当时已自报 `|0.001489| < 0.001939`，
  我这轮参数式 0.001990 差 2.6%，判决同侧，但**不称一致**。）
- 判决词 `power_closeout_partial`；门禁 **6 checks 全绿**（`avoidable gaps` 现在查 4 份、0 违约）。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（812"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
