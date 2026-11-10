"""One-off: rewrite the header block of auto-state-agi.md for RSI round 629-630."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 08:05
docs_cursor: 630
band_cursor: RSI 629 用 1236000 / 1238300（各 12 块）；轴A 下一空窗 1356800 起
running: 无
round_line: rsi（本轮为 RSI；下一轮做 axisA）
next_axisA: 631 封顶损失——用账本残差量每条命被 max_energy 截断的能量，检验「多吃的部分本来就被浪费」
next_rsi: 631+ 记忆收口——排序表（624）与疤痕（629）两块皆否，写成正式否证后转多值（能量/完整度/覆盖 lexicographic）
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199；下一 1356800
band_rsi: 1235600–1247599（629 用 1236000 / 1238300）+ 1339200–1340799（623 用 1339600）
running_axisA: 无
running_rsi: 无
last_axisA: docs/628（提交 4b65157）
last_rsi: docs/630（本轮）
blocking: **机制叙述需重写**（628，仍等人裁）：do(采集率) 让 m=0.9168，「多吃几餐」被否证；历史 docs 不改
last_blocks: 12
last_mde: 0.0393（629/630 的分辨力参考，12 块 × SD 0.0618）
last_verdict_word: 否证（630：疤痕否决命中 18/40 = 0.45 < 0.6，基准 0.375）
"""

SECTION = """## 本轮（629–630，RSI）要点

- 629 预注册：记忆第二块改成疤痕计数（A 带上掉坑 ≥0.10 的块数 ≥3 即否决），在 B 带判命中率。
- 630：**否证**。9,216 命，47.4 s。合并命中 **18/40 = 0.45**，基准 0.375，门槛 0.6。
- 诊断：否决集覆盖 6–7/8 条臂——0.10 边距配 0.02–0.09 的臂间差，几乎人人都「有疤」，记忆没有分辨力；未回改阈值（那是调参救结论）。
- 记忆两块至此皆否（624 排序表、629 疤痕）；下一步转多值。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（627–628，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
