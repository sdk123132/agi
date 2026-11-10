"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 753-754."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 02:00，二者不一致，记录备查）",
    "docs_cursor": "754",
    "round_line": "rsi（本轮做轴 A 753–754，下一轮回 RSI 755）",
    "next_axisA": "756 让 comparison{arm,control,anchor,question_id} 成为新结果写入时的字段（先只告警两轮，"
                  "照 749 的节奏再收紧）；并把 v2 族表的覆盖脚注写进引用规范",
    "next_rsi": "755 折数稳定性：块分 4 折做交叉的 Δ，写死「Δ 同号且 |Δ| ≥ 该折 MDE 的折数 ≥3」才算"
                "方向稳定；异号则交互项无样本外价值成为稳定否证，SCM 线改问带级问题",
    "last_axisA": "docs/753–754（族表覆盖 20/102；登记表 0 幽灵、v2 逐位可重建）",
    "blocking": "①逐命 Brier 是可违反的运输统计量（|Δ|=0.0023 ≫ MDE 0.000716、洗牌 p=0.000），但两方向"
                "异号（−0.0012 / +0.0058）→ undecidable_direction，交互项换到的是方差不是偏差；"
                "②两规格 Brier 0.316–0.333 都输给常数 0.2489 → 逐命反事实不如基率；③旧均值运输闸是"
                "恒等式（748 §3），P5 已改判 definitional，台账计数 4/4；④**族表覆盖 20/102（8/25 条带）**："
                "登记表 30 条 0 幽灵、v2 独立重建差 0.00e+00，但 272 条未登记 delta 里带 arm/control 的 0 条"
                " → 身份不可从数据恢复，引用 v2 任何一格必须同时写覆盖；⑤新结果必须写入 comparison{}，"
                "756 先告警两轮再收紧",
    "last_blocks": "0 命（审计轮）；扫 65 个源文件、278 条 delta",
    "last_mde": "不适用（零新测量；判据是覆盖与可复现，分辨力沿用源表自带值）",
    "last_verdict_word": "registry_complete_for_registered_questions（覆盖 0.1961 / 8-25 带）",
}

SECTION = """## 本轮（753–754，轴 A）要点

- 753 先写死 K1–K5 与预测区间（K3 预测覆盖落在 [0.10, 0.25]）；754 逐条兑现，无一条改口径。
- **K1 逐位复现 735**：102 / 69 / 65 / 11 / 11 / 13 / 3 / 3 / 1，九项全同 → 抽取没漂。
- 匹配器改了两次（Q1 的 12 条是从 `per_band_survival` 派生的；Q2–Q5 的 12 条带号在父节点），
  **判据一个字没动**；三次运行的 K1 与 K4 完全相同。
- **K2 = 30/30 可追溯**（exact 6 / derived_binomial 12 / in_source 12 / **phantom 0**）；
  **K4 独立重建与 v2 逐格差 0.00e+00** → 740 的数不是手抄。
- **K3 覆盖 20/102 = 0.1961**（8/25 条带 = 0.32），落在预写区间内。
- **K5 可补登记的同身份组 = 0** → `registry_complete_for_registered_questions`；但 272 条未登记
  delta 里带 arm/control 字段的是 **0 条** → 身份不可从数据恢复，补登记就是凭空标注。
- 结论转成引用规则：引用 v2 任何一格必须同时写覆盖（Q1 = 20/102、8/25 带；Q2–Q5 是单带观察，
  不得算"复现"）。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（751"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
