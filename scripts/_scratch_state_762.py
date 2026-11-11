"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 761-762."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 08:10，二者不一致，记录备查）",
    "docs_cursor": "762",
    "round_line": "rsi（本轮做轴 A 761–762，下一轮回 RSI 763）",
    "next_axisA": "764 registry 与门对齐：把 5 个 question_id 写成受控词表（configs），防止新脚本自造命名"
                  "——否则字段有了、键对不上，等于没写",
    "next_rsi": "763 修阶梯判据：预注册「分辨率感知的阶梯」——只比较差值 > 该相邻级 MDE 的台阶，"
                "外加「上一级过门、下一级不过门」的跨门判据；若仍只有最小拟合集可分辨，交互项路线以"
                "「仅在数据最少时可分辨」结案",
    "last_axisA": "docs/761–762（身份门收紧为第 5 道门；历史 0 误伤、门不落盘）",
    "blocking": "①逐命 Brier 是唯一可违反的运输统计量，但四折只有 1 折过门 → direction_unstable；"
                "②两规格 Brier 0.316–0.333 都输给常数 0.2489；③旧均值运输闸是恒等式（748 §3），"
                "P5 改判 definitional（台账 4/4）；④族表覆盖 20/102（8/25 条带），272 条未登记 delta "
                "里带身份的 0 条；⑤IDENTITY 已从告警收紧为**第 5 道门**（762：63 文件/447 节点 0 违约、"
                "exit 0、--no-write 不落盘），历史仍豁免；⑥v2 引用规范已机读化；⑦760 的单调判据是坏的"
                "（L18 与 L24 点估计只差 0.001685 < 两级 MDE），结论只能是 non_monotone，762 号之后由 "
                "763 修判据重判；⑧question_id 尚未受控（新脚本可自造命名），764 处理",
    "last_blocks": "0 命（规则层）；63 个 axisA 文件、447 个 delta 节点",
    "last_mde": "不适用（零命；判据是布尔型的门装没装上、误不误伤）",
    "last_verdict_word": "identity_gate_strict_online",
}

SECTION = """## 本轮（761–762，轴 A）要点

- 757 的两轮告警期满（758 实测 0 违约），761 写死收紧判据 A1–A4，762 逐条兑现。
- `axisA_identity_check.py` 新增 `--no-write` / `--root`；`run_all_gates.py` 增加第 5 项
  `axis-A identity`（`--strict --no-write`）→ 门禁输出 **5 checks 全绿**。
- A1：63 文件（52 `grandfathered`、11 `no_deltas`）、447 节点、0 违约、`--strict` exit 0；
  A2：临时目录里无身份文件 → exit 1，带顶层 `comparison` → exit 0（CLI 两例）；
  A4：连跑两次 `--no-write` 都是 exit 0，无 "REFUSING to overwrite"。
- **门不落盘**：检查器的 JSON 是 append-only，门只要判定；否则每跑一次门禁就撞一次覆盖保护。
- 模板片段写进 762 §2（顶层一次比较 / 节点级多组比较两种写法，四键缺一即违约）。
- 边界照写：门拦"忘了写"，拦不住"写错了"；`question_id` 仍是自由文本，764 变受控词表。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（759"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
