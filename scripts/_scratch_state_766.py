"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 765-766."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 08:55，二者不一致，记录备查）",
    "docs_cursor": "766",
    "round_line": "rsi（本轮做轴 A 765–766，下一轮回 RSI 767）",
    "next_axisA": "768 给 comparison 加 blocks 与 anchor 的取值校验（anchor 现在也是自由数字，写 30 也能过），"
                  "把「四键齐全」升级成「四键可核」",
    "next_rsi": "767 第三对带（拟合 2225000–2245000、测试 2250000–2270000），只报 L24 的 Δ 与区间；"
                "下界 > 0 判 third_pair_clears，门内判 third_pair_inside_gate，同时记录每对带臂差（N=3 不做回归）",
    "last_axisA": "docs/765–766（question_id 受控词表：5 个 id，自造命名计违约）",
    "blocking": "①交互项的样本外优势是带条件的：旧带只有 L12 过门、判 non_monotone；新带三级全过门、"
                "L24 = +0.0097 且下界 +0.0047 → advantage_persists；两带 L24 相差 0.0139，只有两对带；"
                "②两规格 Brier 在旧带 0.316–0.333 输给常数 0.2489；③旧均值运输闸是恒等式（748 §3），"
                "P5 改判 definitional（台账 4/4）；④族表覆盖 20/102（8/25 条带），272 条未登记 delta "
                "里带身份的 0 条；⑤IDENTITY 是第 5 道门，question_id 已是受控词表（5 个 id，自造命名计违约），"
                "历史仍豁免；⑥门只保证「声明在册」，不保证「声明为真」；⑦760 的单调判据已作废",
    "last_blocks": "0 命（规则层）；63 个 axisA 文件、447 个 delta 节点",
    "last_mde": "不适用（零命；判的是布尔型的词表拦不拦得住自造命名）",
    "last_verdict_word": "question_vocabulary_enforced",
}

SECTION = """## 本轮（765–766，轴 A）要点

- 762 的门只查四键在不在，`question_id` 写什么都过门 → "字段有了、键对不上"，等于没写。
- 765 写死 V1–V5；766 落地：`configs/axisA_question_vocabulary.json`（5 个 id，**脚本从
  registry 抄的，不是手写**）、检查器加取值校验（不在册 = 违约，词表缺失 = exit 2）。
- 实测：63 文件/447 节点仍 **0 违约、exit 0**（历史全豁免）；自造 `Q9_invented` → **1 条违约**
  且计入 `unknown_question`；`Q1_adopted_rule_s8` → 0；词表与 registry 的 id 集合**完全相等**。
- 门禁 **5 checks 全绿**（未跳 replay）；契约测试 11 例。
- 边界：门保证"名字在册"，不保证"名字对"——把 Q3 的结果写成 Q1 的 id 照样过门。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（763"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
