"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 854-855."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-21（项目日期；本机时钟 2026-11-12 00:14，二者不一致，记录备查）",
    "docs_cursor": "855",
    "round_line": "rsi（本轮做轴 A 854–855，下一轮回 RSI 856）",
    "next_axisA": "857 claims_registry 覆盖率复核（804–805 的账停在 2/12）：重扫这 50 轮新增结论里"
                  "有无可挂 P1–P7 的（不新造编号）",
    "next_rsi": "856 把「切点」变成可判问题：同时报 20 / 50 / 100 三个切点的死亡率（三个都报、不许挑）",
    "last_axisA": "docs/854–855（生命循环合一：v2 的 run_life 改委托给 ablate 的实现；"
                  "3 个 seed 逐键相同、200 命零漂移 36 死/spawn 7.2441）",
    "last_blocks": "200 命（sparse_short5 @ 2150000，复跑核零漂移）",
    "last_mde": "不适用（零命级比较）",
    "last_verdict_word": "life_loop_single_source（M1–M5 全过）",
}

SECTION = """## 本轮（854–855，轴 A）要点

- **生命循环合一**：v2 的 `run_life(seed, kw)` 改成**委托**给
  `scripts/causal_scm_ablate_run.run_life_in(FAMILY, seed, kw)`，实现只剩一份。
  **延迟导入是必须的**：ablate 在模块级 `from …causal_scm_v2_run import ANCHORS, ARMS`，顶层反向会成环。
- **零漂移**：seed 0/7/42 两条路径**逐键相同**（含 `steps`/`death_step`）；200 命复跑仍
  **36 死**、`spawn` **7.2441**、`death_step` 23–271 —— 与 849/852 逐位一致。
- **没变的**：`FAMILY = "sparse_8"` 常量仍留在 v2（那是入口默认值，不是重复实现），`HORIZON`/`ANCHORS` 零改动。
- 契约 `tests/test_life_runner_single.py`（2 例）；门禁 **8 checks 全绿**。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（852"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
