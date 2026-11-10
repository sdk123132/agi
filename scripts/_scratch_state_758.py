"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 757-758."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 07:39，二者不一致，记录备查）",
    "docs_cursor": "758",
    "round_line": "rsi（本轮做轴 A 757–758，下一轮回 RSI 759）",
    "next_axisA": "760 两轮告警期满后把 axisA_identity_check.py --strict 接进 run_all_gates.py，"
                  "并把 comparison 四键的模板片段写进文档",
    "next_rsi": "759 用满 24 块拟合（留出带评估）看交互项优势是否归零：752 的 12 块给 +0.0023、"
                "756 的 18 块给 +0.0011，24 块若归零则交互项这条路线结案",
    "last_axisA": "docs/757–758（身份字段上线 warn-only；历史 63 文件 0 误伤）",
    "blocking": "①逐命 Brier 是唯一可违反的运输统计量（12 块 +0.0023、18 块 +0.0011，洗牌 p=0.010），"
                "但四折只有 1 折过门 → direction_unstable；②两规格 Brier 0.316–0.333 都输给常数 0.2489；"
                "③旧均值运输闸是恒等式（748 §3），P5 已改判 definitional（台账 4/4）；④族表覆盖 "
                "20/102（8/25 条带），272 条未登记 delta 里带身份的 0 条；⑤IDENTITY 规则已上线但**只告警**"
                "（cutoff 1794353879.038，历史 52 文件/447 节点全豁免、0 违约），两轮后才收紧；"
                "⑥v2 族表引用规范已机读化（configs/axisA_citation_rules.json），引格必带覆盖",
    "last_blocks": "0 命（规则层）；扫 63 个 axisA 文件、447 个 delta 节点",
    "last_mde": "不适用（零命；判据是布尔型的字段在不在、告警拦不拦）",
    "last_verdict_word": "identity_field_online_warn_only",
}

SECTION = """## 本轮（757–758，轴 A）要点

- 757 先写死规则与 I1–I4：`results/axisA_*.json` 在截止时刻之后写的每个 delta 节点，必须带
  `comparison{arm,control,anchor,question_id}`（节点级或文件级）；**先只告警两轮**。
- 落地：`scripts/axisA_identity_check.py` + 7 例契约测试；`configs/axisA_identity_cutoff.json`
  （epoch 1794353879.038 / 2026-11-11T07:37:59）；`configs/axisA_citation_rules.json`。
- 实测：63 个文件（52 带 delta 全部 `grandfathered`、11 无 delta）、447 个原始节点、
  **带身份的 0、违约 0**、`--warn` exit 0 → 历史零误伤。
- 测试钉住四种形态：新文件无身份 → 恰 2 条违约；顶层 `comparison` → 0；节点级 → 0；
  **四键缺一**（只有 arm/control）→ 1 条违约。
- 口径提醒：447 是**原始节点**，754 的 278 是**去重后的族内 delta**，两个数不要混用。
- 引用规范：引 v2 任何一格必须带覆盖（Q1 = 20/102、8/25 条带；Q2–Q5 是 single_band，
  不得写成复现）。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（755"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
