"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 631-632."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 09:00
docs_cursor: 632
band_cursor: 轴A 631 用 1356800（24 块，段内空窗 1356800–1359199）；下一空窗 1360100 起；RSI 下一批 1242800 起
running: 无
round_line: axisA（本轮为轴 A；下一轮做 rsi）
next_axisA: 633 能效——逐命记行走距离/每步支出/每餐收益/空跑率，判 cells 是否「每单位能量走得更远」（唯一未被否掉的通道）
next_rsi: 631+ 记忆收口（排序表 624 + 疤痕 629 两块皆否）→ 转多值
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199
band_rsi: 1235600–1247599（629 用 1236000 / 1238300）+ 1339200–1340799
running_axisA: 无
running_rsi: 无
last_axisA: docs/632（本轮）
last_rsi: docs/630（提交 2f2d106）
blocking: 机制叙述需重写（628 起）：采集率已否证（m=0.9168）；632 又否掉「危险暴露」（2,304 命零完整度死亡）；历史 docs 不改
last_blocks: 24
last_mde: 0.033–0.070（632 三族接触率差）
last_verdict_word: 不可判（632：接触率全跨 0、餐数相关与 628 干预冲突；两条通道皆不成立）
"""

SECTION = """## 本轮（631–632，轴 A）要点

- 631 预注册：死因分解（饿死/撞死）+ 危险接触率，判 cells 的通道是「吃得多」还是「少撞」。
- 632：**两条通道都不成立 → 不可判**。2,304 命 11.4 s。
  - **完整度死亡 = 0**：三族四臂全是饿死，没人撞满五次 → 628 后我猜的「危险暴露」被否掉。
  - cells − value 接触率：+0.033 / −0.009 / −0.031，全在 MDE 内；餐数 +7.11 / +4.50 / +2.61（相关），但 628 已用干预否掉其因果性。
  - 唯一未被否掉的通道：**能效**（走多远 / 每步支出 / 空跑率），下一轮测。
- 首版 JSON 标反了正负号，已出 `_b`（数字一致，方向标签修正）。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（629–630，RSI）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
