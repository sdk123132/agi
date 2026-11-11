"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 769-770."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 09:40，二者不一致，记录备查）",
    "docs_cursor": "770",
    "round_line": "rsi（本轮做轴 A 769–770，下一轮回 RSI 771）",
    "next_axisA": "772 blocks 与 seed_rows 交叉校验：文件里声明的块数要等于实际跑过的块数，"
                  "把「取值可核」升级成「声明与执行一致」",
    "next_rsi": "771 换族：同样 L24 设计，族换 sparse_mid6，窗口 2290–2345k（拟合 2290000–2315000、"
                "测试 2320000–2345000）；Δ ≥ 该族 MDE 且下界 > 0 判 advantage_crosses_family，"
                "门内判 family_inside_gate",
    "last_axisA": "docs/769–770（anchor/blocks 取值可核；顺带发现 registry 的 30 条 entry 没有 anchor 字段）",
    "blocking": "①交互项的逐命 Brier 优势：三对带 L24 全为正（+0.0015 / +0.0097 / +0.0068），两对过门、"
                "旧带门内 → 符号一致、可分辨性不同；臂差不是解释；②两规格 Brier 在旧带 0.316–0.333 输给"
                "常数 0.2489；③旧均值运输闸是恒等式（748 §3），P5 改判 definitional（台账 4/4）；"
                "④族表覆盖 20/102（8/25 条带）；⑤IDENTITY 是第 5 道门，question_id 受控、anchor∈{5,10,20}、"
                "blocks 走整数范围，历史仍豁免；⑥门只保证声明在册且取值合法，不保证为真；"
                "⑦760 的单调判据已作废；⑧三对带仍未出族（769 跨族待跑）；"
                "⑨registry 的 30 条 entry 根本没有 anchor 字段（757 的四键里 anchor 是门发明的），"
                "blocks 也未与 seed_rows 交叉",
    "last_blocks": "0 命（规则层）；63 个 axisA 文件、447 个 delta 节点",
    "last_mde": "不适用（零命；判的是布尔型的非法取值拦不拦得住）",
    "last_verdict_word": "comparison_values_checked",
}

SECTION = """## 本轮（769–770，轴 A）要点

- 766 只校验了 `question_id`；`anchor` 写 30、`blocks` 写 "24" 都能过门。769 写死 W1–W6，770 落地。
- `configs/axisA_anchor_vocabulary.json`：anchors **脚本从 `causal_scm_v2_run.ANCHORS` 抄**（5/10/20）；
  `blocks` 走规则（整数、1–96），不做枚举。
- 检查器新增 `bad_value`：四键齐全 **且** 取值可核才算合格；任一不满足计入 violations。
- 实测：63 文件/447 节点仍 **0 违约、0 bad_value、exit 0**；`anchor=30` / `blocks=0` / `blocks="24"`
  各 **1 条违约**；合法值 0 条；device anchors 与词表**完全相等**；门禁 **5 checks 全绿**。
- **顺带发现**：`comparison_registry` 的 30 条 entry **没有 anchor 字段**——四键里 anchor 是门发明的，
  字段清单与旧表尚未对齐（记进 blocking 第⑨条，不假装解决）。
- 两个自坑都在写结论前修掉：`try` 缺 `except` 的语法错误；W6 首次因 `sys.path` 缺仓库根而报
  "No module named 'scripts'"（只影响自检，门一直绿）。带错的 `_c.json` 与修好的 `_d.json` 都在。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（767"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
