"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 830-831."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 20:31，二者不一致，记录备查）",
    "docs_cursor": "831",
    "round_line": "rsi（本轮做轴 A 830–831，下一轮回 RSI 832）",
    "next_axisA": "833 符号表从告警转成「新文档必须带 symbols: 行」，并把 z 也登记进去（1.96 vs 2.571）",
    "next_rsi": "832 把「τ 定到 ±0.001 需要几条带」算出来：先声明问的是均值层面（可答）还是新带层面"
                "（按 A 不可答），这是 830 之后第一次实操新口径",
    "last_axisA": "docs/830–831（owner 选 A：power.py 保留 z·τ 守卫、措辞拆成「均值/新带」两问，"
                  "行为探针 72 行逐字节相同）",
    "last_blocks": "0 命（口径落地轮；探针 72 行、26 个 raise）",
    "last_mde": "不适用（判布尔量）",
    "last_verdict_word": "power_floor_wording_A（R1–R6 全过）",
}

SECTION = """## 本轮（830–831，轴 A）要点

- **owner 裁定 A 已执行**：`src/viability_agi/theory/power.py` **保留 `z·τ` 守卫**，
  模块文档拆成两个问题——①**k 条带的均值**（方差 `τ²/k+σ²/(k·m)`，随 k 趋 0）；
  ②**一个尚未采样的新带**（95% 半宽 `z·τ`，再多带也不变）。新增具名 `prediction_floor(tau,z)`，
  两个守卫改为调用它（表达式等价）。
- **行为零变化是可核的**：`scripts/power_behavior_probe.py` 探针 **72 行 / 26 个 raise**，
  改前改后 sha 同为 `AFA1F397…BC38C`；`tests/test_theory.py` **零改动**（6 例全过），B 路线未动。
- **口径落到数字**：用 811 的 Z=2.571，W2 `z·τ = 0.007075` > 0.004（新带层面加带无用）、
  W4 `0.003396` < 0.004（尚可）；于是"815 说 W2 要 10 条带"从此必须读成"**均值**层面的 10 条带"。
- **顺带登记一处差异（不改）**：`power.py` 默认 `Z95=1.96`，而 811/815/823 用 `Z=2.571`；
  同一个 τ 会给出两个地板。动它要再裁定一次，本轮只记录。
- 判决词 `power_floor_wording_A`；门禁 **7 checks 全绿**（avoidable gaps 受检 12 份、0 违约）。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（828"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
