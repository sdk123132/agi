"""One-off: rewrite the header block of auto-state-agi.md for RSI round 840-841."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 22:10，二者不一致，记录备查）",
    "docs_cursor": "841",
    "round_line": "axisA（本轮做 RSI 840–841，下一轮回轴 A 842）",
    "next_axisA": "842 把比较登记表接进引用链：文档引用「某族合并后的 delta」时 design_check 查该问题状态"
                  "是否为 poolable，不是就 FAIL（现在 poolable=0，这条立刻有用）",
    "next_rsi": "843 把「1 条带够不够」变成可判问题：同对带跑 k=1 × 24 块，只报它自己的 MDE，"
                "不写「够用」（τ 在 1–2 条带下不可估）",
    "last_rsi": "docs/840–841（最省设计验收：48 块实测 MDE 0.002318，比承诺宽 42%；V1 零漂移逐位相同）",
    "last_blocks": "48 块（2 带 × 24 块）；1,536 个任务 / 10.4 s；测试侧 768 条命",
    "last_mde": "0.002318（实测）/ 0.002323（设计式），target 0.004",
    "last_verdict_word": "cheapest_design_holds（V1–V5 全过；预期方向被说紧了 42%）",
}

SECTION = """## 本轮（840–841，RSI）要点

- **最省设计真跑一次**：`sparse_8`，拟合 6 带 + **测试 2 带**（2740000、2745000）× 24 块 × 8 种子 =
  1,536 个任务 / 10.4 s；测试侧 768 条命。按 820 契约落 **48 个 `block_values`**。
- **结果**：块差均值 **+0.003771**，区间 [+0.001453, +0.006089]，**实测 MDE 0.002318**
  （设计式 0.002323，差 0.2%），target 0.004 → **余量 +0.001682（42%）**。判决 `cheapest_design_holds`。
- **V1 零漂移是逐位相同**（最大差 `0.000e+00`）：48 个块值与 811 digest 同带同块完全一致——
  同时证明引擎/种子一致、digest 可复算、以后功效问题读文件即可。
- **预期被否证（方向相反）**：我猜 MDE 0.0034–0.0038、余量 5–15%，实测 0.0023、余量 42%。
- **一个不能写成的结论**：按这批 σ̂（0.006261），若 τ=0 则 1 条带就够（MDE 0.003286）。
  但 2 条带下 `τ̂` 被截断成 0，而 827/833 已证明 6 条带都定不住 τ —— 所以**只报"1 条带的 MDE 是多少"，
  不写"1 条带够用"**。
- 门禁 **7 checks 全绿**；`block vectors` 首次出现 **ok=1**（files 16 / legacy 36 / violations 0）。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（838"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
