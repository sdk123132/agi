"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 824-825."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 19:40，二者不一致，记录备查）",
    "docs_cursor": "825",
    "round_line": "rsi（本轮做轴 A 824–825，下一轮回 RSI 826）",
    "next_axisA": "828 把三份检查器（到期/关键词、块向量、不可复算清单）汇成一页「记账健康度」，"
                  "并把清单接进 design_check：引用 787/791/792 的文档若没写「不可复算」→ FAIL",
    "next_rsi": "826 用 811 的 576 块 digest 做分窗口 τ 的自举（不重跑），看 823 的 g 与上限在 τ 区间内怎么动",
    "last_axisA": "docs/824–825（中位数/分位数纳入块向量契约；不可复算清单 3 条落地）",
    "last_blocks": "0 命（规则轮；扫 15 份结果 JSON 的 36 个块级摘要）",
    "last_mde": "不适用（布尔量与清单条数）",
    "last_verdict_word": "median_branch_online（M1–M6 全过，契约测试 8 例）",
}

SECTION = """## 本轮（824–825，轴 A）要点

- **契约扩到中位数/分位数**：`block_vector_check.py` 的判定式加 `median|quantiles|p10|p90` 分支——
  这些量本来就只能从块向量算出来。现有仓库 `median+blocks` 候选 **0 个**，所以 M3 不可能是
  "打红后加白名单"；扩后仍 `files 15 | legacy 36 | violations 0`。
- **不可复算清单落地**：`results/unrecomputable_blocks_20261120.json`，3 条
  （787 → 144 块、791 → 432 块、792 → 432 块且与 791 **共用同一次运行**），每条带
  `missing_field`、`lost`（中位数/分位数/最差块/连续亏损/块间相关）、`cite_rule`。
  清单用 `block_count` 而非 `blocks`，**自己不会被自己判红**（M5）。
- **诚实的要害**：median 分支今天**一次都没在真数据上开火**，只有合成测试。它拦的是"以后真有"，
  拦不住换键名（`med`/`p50`）——契约靠字段名，不靠语义（821 已记，本轮再钉一次）。
- 判决词 `median_branch_online`；门禁 **7 checks 全绿**；契约测试 **8 例**。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（822"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
