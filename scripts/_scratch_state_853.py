"""One-off: rewrite the header block of auto-state-agi.md for RSI round 852-853."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-21（项目日期；本机时钟 2026-11-11 23:58，二者不一致，记录备查）",
    "docs_cursor": "853",
    "round_line": "axisA（本轮做 RSI 852–853，下一轮回轴 A 854）",
    "next_axisA": "854 把两份生命循环副本合并成一份（851 §8 的欠账）：先预注册 + 200 命零漂移验证，"
                  "否则 schema 继续分叉",
    "next_rsi": "855 把「切点」变成可判问题：同时报 20 / 50 / 100 三个切点的死亡率（三个都报、不许挑）",
    "last_rsi": "docs/852–853（真死亡率探针：三族 20 步前死亡全 0，最早死亡 23/23/45 步；"
                "IPW 在该带无落点）",
    "last_blocks": "600 命（3 族 × 200 命，带 2150000，9.9 s）",
    "last_mde": "不适用（选址，不估效应）",
    "last_verdict_word": "ipw_no_landing_spot（Q1–Q3 全过、Q4 触发：无一族 ≥5%）",
}

SECTION = """## 本轮（852–853，RSI）要点

- **用真字段重跑三族探针**（600 命 / 9.9 s，带 2150000，seed 0–199 与 848 完全相同）：
  `mortality_20` = **0 / 0 / 0**；`death_step` 范围 **23–271 / 23–284 / 45–265**。
- **零漂移对 848 成立**：`deaths_final` **36 / 22 / 19** 逐个相同、`spawn` 逐位相同 →
  证明 850 只加了字段、没动统计量。
- **判决 `ipw_no_landing_spot`**：三族 20 步前死亡都不到 5%（实际为 0），
  所以 746 那条"把 IPW 拉到早期死亡率高的族"**在这条带上没有落点**。
- **预测命中**：852 §3 就写了"预计 `ipw_no_landing_spot`、short6 也为 0"。
- 下一问不是"再换一族"，而是"**20 步这个切点是否有依据**"——`HORIZON` 远大于 20，死亡最晚到 284 步。
- 门禁 **8 checks 全绿**；`avoidable gaps` 20 份 0 违约。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（850"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
