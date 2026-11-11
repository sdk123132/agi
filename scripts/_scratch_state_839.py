"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 838-839."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 21:52，二者不一致，记录备查）",
    "docs_cursor": "839",
    "round_line": "rsi（本轮做轴 A 838–839，下一轮回 RSI 840）",
    "next_axisA": "841 把比较登记表接进引用链：文档若引用「某族合并后的 delta」，design_check 查该问题状态"
                  "是否为 poolable，不是就 FAIL",
    "next_rsi": "840 用 837 右列做真实验证：W4 最便宜（2 带 × 24 块 = 48 块），按 820 契约落 block_values，"
                "检验「最省设计」算的 48 块是否真达到 0.004 的 MDE",
    "last_axisA": "docs/838–839（比较登记表落地：5 问题 13 族，poolable 0 / comparable 4 / single_band 1；"
                  "首跑门禁红因缺 entries_detail，已修）",
    "last_blocks": "0 命（记账轮；读 740 族表）",
    "last_mde": "不适用（计数与分区）",
    "last_verdict_word": "comparison_registry_online（F1–F6 全过）",
}

SECTION = """## 本轮（838–839，轴 A）要点

- **比较登记表落地**：`scripts/comparison_registry.py` 读 740 的族表（`question_id` 规则），
  每个问题恰给一个状态：**`single_band 1 / poolable 0 / comparable 4`**（共 **13** 族、**5** 问题）。
  SD：Q2 0.025891、Q3 0.016546、Q4 0.046341、Q5 **0.110521**；**`poolable = 0`——没有一组可以相加**。
- **Q5 值得记**：只有 2 个族，族间 SD 却是全表最大的 0.1105（比 5 族的 Q2 大四倍）——
  "族"这一层本身就携带大变异，与 741（2400 签名只有 1200 不同）同一件事。
- **门禁红过一次，红在我自己**：首跑 `axisA_identity_check` 直接 `KeyError: entries_detail`——
  那个检查器（765 起就有）早给这张表订了契约，我第一版只写 `questions`。
  补扁平列表 `entries_detail` 后 **identity exit 0**（files 63 / deltas 447 / violations 0），7 项全绿。
- **预测被否证一条**：我猜 `single_band` 有 2–3 个，实测 **1**；`poolable=0` 命中。
- 判决词 `comparison_registry_online`。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（836"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
