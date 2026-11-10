"""One-off: rewrite auto-state-agi.md for RSI round 623-624.

Repairs the duplicate 621-622 section that a re-run of the 622 state script created,
replaces the header block and inserts the new round section.
"""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 05:40
docs_cursor: 624
band_cursor: RSI 623 用 1240400 / 1241600 / 1339600（三带各 12 块）；下一批 RSI 空窗 1242800 起需再查，轴 A 用 1339600 之后的段
running: 无
round_line: rsi（本轮为 RSI；下一轮做 axisA）
next_axisA: 625 指纹→规则表（第 20 步世界指纹建表，留一族测试，加洗牌控制）
next_rsi: 625 记忆第二块——只存「每族头名」+ 该族采集率计数，在新带 12 块上判它是否不更差
band_axisA: 1327800–1339199（619 用 1327900–1330299；621 用 1330900–1333299、1336300–1338699）
band_rsi: 1235600–1247599 + 1339200–1340799（617 用 1235600–1240399；623 用 1240400 / 1241600 / 1339600）
running_axisA: 无
running_rsi: 无
last_axisA: docs/622（提交 77b2bf9）
last_rsi: docs/624（本轮）
blocking: 无
last_blocks: 12
last_mde: 0.0393（623/624：12 块 × SD 0.0618 的分辨力下限；判的是排序一致性，不是效应量）
last_verdict_word: 否证（624：跨带臂序 1/6 族通过，门槛 4/6；记忆「排序表」不成立）
"""

SECTION = """## 本轮（623–624，RSI）要点

- 623 预注册：记忆第一块先证「有没有值得记的东西」——同族 8 臂在三条独立带上的排序是否一致（τ、前三重叠、头名）。
- 624：**否证**。13,824 命，106.3 s。τ 均值 0.238–0.667 全为正但仅 1/6 族过门（sparse_short +0.619、前三重叠 2.0）。
- 细节：`sparse_mid` 头名 3/3 都是 nearest:0.1，但前三重叠 1.7 → 合取判据不过（描述：记「一条头名」可能比记「一张表」耐操，未测）。
- 含义：自动落库至今没触发，不是判据太严，是**待记的东西本身不稳**。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]

    # drop duplicate 621-622 blocks, keep the first
    heads = [i for i, l in enumerate(new) if l.startswith("## 本轮（621–622")]
    for h in reversed(heads[1:]):
        nxt = next((j for j in range(h + 1, len(new)) if new[j].startswith("## ")), len(new))
        del new[h:nxt]

    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（621–622"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header replaced; duplicates dropped: %d; section inserted at %d"
          % (len(heads) - 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
