"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 846-847."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

UPDATES = {
    "last_run": "2026-11-20（项目日期；本机时钟 2026-11-11 23:02，二者不一致，记录备查）",
    "docs_cursor": "847",
    "round_line": "rsi（本轮做轴 A 846–847，下一轮回 RSI 848）",
    "next_axisA": "849 给 symbol_scan 加「写法变体」告警（k≈6、k 取 6 这类不进正则的写法），仍先告警一轮",
    "next_rsi": "848 换问题：功效五问已答完，回到 746 的 IPW 探针——对 sparse_short*/sense_long 各 200 命"
                "统计 20 步前死亡率，选最高且 ≥5% 的族（那里「去条件化」才可能真起作用）",
    "last_axisA": "docs/846–847（符号扫描转门禁：≥846 用符号如变量必须带 symbols: 行且 z 须注明 1.96/2.571；"
                  "门禁 7→8 项）",
    "last_blocks": "0 命（规则轮；扫 700–899 的文档、6 类符号）",
    "last_mde": "不适用（行在不在、键在不在册、z 有没有取值）",
    "last_verdict_word": "symbol_gate_online（S1–S7 全过；首跑两次红都在我身上）",
}

SECTION = """## 本轮（846–847，轴 A）要点

- **符号扫描转门禁**：`scripts/symbol_scan.py` 加 `--strict`（编号 ≥846 生效）与 `z` 专项
  （`symbols:` 里声明 `z=` 必须写明 **1.96** 或 **2.571**，本仓两套并存）；接成 `run_all_gates.py`
  的**第 8 项** → **ALL GATES GREEN (8 checks)**。
- **上线第一跑两次红都在我自己身上**：① `846` 预注册的 `symbols:` 行括号里带逗号 →
  `malformed`（同一类错误第三次：836/840/846）；② 改完再红，是**检查器的 bug**——
  它用 `split("symbols:",1)` 取第一处，而正文前面已提过「`symbols:` 行」那句话，
  改成 `^symbols:` 行首匹配才对。
- **现状**：`violations 0`；`conflicts 2`（`g` 方差比/MDE 比、`z` 1.96/2.571 都仍在）；
  `k` 59 份文档用、15 份声明；`z` 24 份用、12 份声明。
- 契约测试 `tests/test_symbol_scan.py` **6 例**（缺行/合法/历史豁免/`z` 无取值/`z` 有取值/行格式坏）。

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
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（844"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d rewritten; section inserted at line %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
