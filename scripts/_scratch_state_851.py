"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 850-851."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 23:44，二者不一致，记录备查）",
    "docs_cursor": "851",
    "round_line": "rsi（本轮做轴 A 850–851，下一轮回 RSI 852）",
    "next_axisA": "853 把两份生命循环副本合并成一份（先预注册 + 200 命零漂移验证），否则 schema 会持续分叉",
    "next_rsi": "852 用真字段重跑 848 的三族探针（600 命、同带同 seed），量真 mortality_20 并按 ≥5% 选族；"
                "都不合格就如实判「没有落点」",
    "last_axisA": "docs/850–851（death_step 上线：两处 return 加 steps/death_step；200 命零漂移 36/200；"
                  "sparse_short5 的 20 步前死亡真为 0，最早死亡在第 23 步）",
    "last_blocks": "200 命（sparse_short5 @ 2150000，复跑核零漂移）",
    "last_mde": "不适用（零命级比较；验字段与零漂移）",
    "last_verdict_word": "death_step_online（D1–D5 全过）",
}

SECTION = """## 本轮（850–851，轴 A）要点

- **`steps` 还回来了**：生命循环一直在数 `steps`，只是 `return` 时丢掉了（只留 `alive`）。
  两处副本（`scripts/causal_scm_ablate_run.py`、`scripts/causal_scm_v2_run.py`）的 return 现在都带
  `steps` 与 `death_step`（活了 = null）。
- **零漂移**：重跑 `sparse_short5 @ 2150000` 的 200 命 → 死亡 **36/200**、`spawn` **7.2441**，
  与 849 逐位相同；`invalid 0`、`death_step is None ⇔ alive` 全成立。
- **真答案**：`mortality_20 = 0.0000`，`death_step` 范围 **23–271** —— 这一族在这个带**真的**没有
  20 步前死亡。849 那个 0 是坏代理给的，**现在这个 0 是量出来的**。
- **踩到一个结构坑**：第一版把字段加到 `causal_scm_v2_run.py`，而 `run_jobs` 用的是
  `causal_scm_ablate_run.py` 里的**另一份同名循环** → `KeyError`。两处都补、并在注释里互相指认。
- 契约：`scripts/death_step_contract.py` + `tests/test_death_step_contract.py`（6 例）；门禁 **8 checks 全绿**。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（848"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
