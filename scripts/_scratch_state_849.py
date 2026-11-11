"""One-off: rewrite the header block of auto-state-agi.md for RSI round 848-849."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 23:22，二者不一致，记录备查）",
    "docs_cursor": "849",
    "round_line": "axisA（本轮做 RSI 848–849，下一轮回轴 A 850）",
    "next_axisA": "850 给 runner 加 death_step 的预注册 + 契约（不改既有结果；新结果须同时带 "
                  "block_values 与 death_step，并用 pytest 钉住），本轮只出提案与测试、不动引擎",
    "next_rsi": "851 等 850 落地后重跑 848 的探针（600 命），这次才真量「20 步前死亡率」；"
                "期间不换族/不换带/不换 seed",
    "last_rsi": "docs/848–849（IPW 探针：20 步前死亡率不可测——装置不记死亡时刻；600 命探针作废）",
    "last_blocks": "600 命（3 族 × 200 命，带 2150000，9.9 s）",
    "last_mde": "不适用（选址，不估效应）",
    "last_verdict_word": "ipw_probe_broken（测量无效：死命仍带 anchor=20，无死亡时刻字段）",
}

BAND_RSI = ("1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、"
            "1444000–1474000、1665000–1669799、1675000–1679799、1685000–1689799、"
            "1695000–1699799、1725000–1729799、2150000（探针 600 命）；下一空窗 2155000 起")

SECTION = """## 本轮（848–849，RSI）要点

- **IPW 选址探针**：`sparse_short5` / `sparse_short6` / `sense_long` 各 **200 命**，带 2150000，
  600 命 / 9.9 s。
- **第一版代理是坏的**：用 `arms["cells"]["last"] is None` 当"20 步前死亡"，三族全出 **0.0000**——
  正是本仓最该警觉的**「全零」外观**。按规矩先查装置：**死掉的命同样带 `last`，`anchor` 就是 20**
  （40 命里 7 个死的，anchor 全是 20）。`last` 是"第 20 步快照"，不是死亡标记。
- **结论：这台装置量不了"20 步前死亡率"**——没有任何字段记录死亡步数。判 `ipw_probe_broken`，
  并把 746 那条附带建议记为"**当前没有可执行的落点**"（不是没有这样的族，是量不出来）。
- **能报的真数字**：最终死亡率 short5 **0.1800**（36/200）、short6 **0.1100**（22/200）、
  sense_long **0.0950**（19/200）；spawn 均值 7.244 / 7.244 / 5.050。
- 门禁 **8 checks 全绿**；`avoidable gaps` 20 份 0 违约。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    band_i = next(i for i, l in enumerate(lines) if l.startswith("band_rsi:"))
    head = []
    for i, line in enumerate(lines[start:end + 1], start):
        key = line.split(":", 1)[0] if ":" in line else ""
        if i == band_i:
            head.append(f"band_rsi: {BAND_RSI}")
        elif key in UPDATES:
            head.append(f"{key}: {UPDATES[key]}")
        else:
            head.append(line)
    new = lines[:start] + head + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（846"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
