"""One-off: rewrite the header block of auto-state-agi.md after round 856-858 (gate red)."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-21（项目日期；本机时钟 2026-11-12 00:40，二者不一致，记录备查）",
    "docs_cursor": "858",
    "round_line": "axisA（门禁红：等 owner 选 A 重新冻结 / B 查来源；选定前不开新实验）",
    "next_axisA": "859 门禁回绿：按 owner 的 A/B 决定处理 perturbations.py 漂移（A=重新冻结并写明理由，"
                  "B=先查 63b9df86 那版来源）",
    "next_rsi": "860 早死命的死因是否与策略相关（spawn/首餐时间/首个动作），须在门禁回绿后再跑",
    "last_rsi": "docs/856–857（切点剖面：@20 全 0、@50 = 11%/7%/0.5%、@100 = 14%/8.5%/1.5%；"
                "死亡悬崖在 23–30 步）",
    "last_axisA": "docs/858（审计：perturbations.py 与冻结清单不一致，工作区==HEAD，缓存掩盖了漂移）",
    "last_blocks": "600 命（3 族 × 200，带 2150000，10.6 s）",
    "last_mde": "不适用（切点剖面为描述性；门禁审计为哈希比对）",
    "last_verdict_word": "cutoff_profile_reported + gate_red_perturbations_drift（门禁 7 绿 1 红）",
}

SECTION = """## 本轮（856–858）要点

- **RSI 856–857 切点剖面**（600 命 / 10.6 s）：`@20` 三族全 **0**；`@50` = **11% / 7% / 0.5%**；
  `@100` = **14% / 8.5% / 1.5%**；最终 18% / 11% / 9.5%。
  **死亡是一道悬崖**：short5/short6 的 `death_step` p10=23/25、**p50=28/28**，p90=219/183。
  **20 步刚好在崖前一步**——这解释了 848/852 为什么测到 0。
- 零漂移对 852 成立（36/22/19、spawn 逐位相同）。
- **门禁红（P0）**：`registered artifacts` 报 `CHANGED src/viability_agi/perturbations.py`
  （清单 `63b9df86…` vs 当前 `9fe830e5…`）。核过：`git hash-object` **等于** `HEAD:…`，
  即**工作区内容与 HEAD 一致**，我这轮没碰它；缓存（`9bc092b1…` → `dd4841bb…`）失效后重算才暴露。
  **这是陈旧漂移被缓存掩盖**，不是本轮引入。
- **处置**：不改 `src/`、不重新冻结、不删缓存；写 858 审计，**等 owner 选 A（重新冻结）或 B（查来源）**。
  在决定前**不开新实验**。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（854"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
