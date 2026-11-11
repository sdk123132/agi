"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 777-778."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 11:05，二者不一致，记录备查）",
    "docs_cursor": "778",
    "round_line": "rsi（本轮做轴 A 777–778，下一轮回 RSI 779）",
    "next_axisA": "780 若 779 那轮仍 0 命中，就把 missing_seed_rows 并入 violations，门开始真正要求执行账本",
    "next_rsi": "779 从「预测更准」到「选择更好」：用拟合好的 SCM 给每条命选预测存活更高的臂，"
                "在留出带上比实测存活（块级配对 + CR1），判据要求差异 ≥ MDE 且符号检验通过；"
                "否则结论是「预测增益换不到决策增益」",
    "last_axisA": "docs/777–778（缺账本只告警：46/63 带账本、44 可推块数）",
    "blocking": "①交互项的逐命 Brier 优势：sparse_8 三对带两对过门；sparse_short6 跨族过门"
                "（Δ=+0.004621，91/144，符号 p=0.0019），且该族臂序是反的；②两规格 Brier 在旧带 "
                "0.316–0.333 输给常数 0.2489；③旧均值运输闸是恒等式（748 §3），P5 改判 definitional"
                "（台账 4/4）；④族表覆盖 20/102（8/25 条带）；⑤IDENTITY 是第 5 道门（四键 + question "
                "词表 + anchor/blocks 取值 + blocks×seed_rows 交叉），历史仍豁免；⑥门只保证声明在册"
                "且自洽，不保证为真；⑦760 的单调判据已作废；⑧registry 的 30 条 entry 没有 anchor 字段；"
                "⑨sparse_mid6@2290 两臂差 ≈1.3% 不可用；⑩跨族目前只做成 1 族（sparse_short6）；"
                "⑪缺账本只报警（missing_seed_rows 不入 violations），780 收紧；"
                "⑫46 带账本 vs 44 可推块数，两个口径分开报",
    "last_blocks": "0 命（规则层）；63 个受检文件、447 个 delta 节点",
    "last_mde": "不适用（零命；判的是布尔型的缺账本会不会被记下来）",
    "last_verdict_word": "seed_rows_reported_not_required",
}

SECTION = """## 本轮（777–778，轴 A）要点

- 774 的规则依赖 `seed_rows`，但"没有账本"只记 unverifiable、不拦——等于允许新文件不带账本。
  777 写死 Y1–Y5，778 落地：新增 `missing_seed_rows`（**只计数、不入 violations**）与
  `files_with_seed_rows`。
- 实测：63 文件/447 节点、violations 0、missing 0、exit 0；带账本 **46/63**，其中能推出块数
  **44**（与 774 同口径）；新文件无账本 → missing 1 且 violations 0；加账本 → 0；历史豁免。
- 契约测试 **23 例**；门禁 **5 checks 全绿**（未跳 replay）。
- 口径提醒：`files_with_seed_rows`（46）≠ `files_with_seed_blocks`（44），差在"有账本"与
  "账本形状能推出块数"，两个数分开报，避免重演 774 那次混淆。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（775"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
