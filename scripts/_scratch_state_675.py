"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 674-675."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 03:55
docs_cursor: 675
band_cursor: 轴A 674 用 1522800（24 块，1522800–1525199）；下一空窗 1525200 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 676 余量存在性——用已有 seed_rows 算事后最优臂（oracle）与 cells 的差；差小=世界天花板，差大=策略类天花板→转 L2
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/675（本轮）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①**cells 已达当前引擎可及的天花板**（675：三旋钮零增量、两个有害）；②机制仍未识别；③乐观整类无增量（671/673）
last_blocks: 24
last_mde: 0.048–0.075（675 两族三旋钮）
last_verdict_word: 天花板（675：horizon −0.026/−0.026、rest_floor −0.302/−0.396、commit −0.068/−0.094；无一 2/2 过门）
"""

SECTION = """## 本轮（674–675，轴 A）要点

- 674 预注册：三个现成旋钮压在 cells 之上（horizon×2 / rest_floor / commit 3），2 族 24 块。
- 675：**天花板成立**。1,536 命 4.2 s。
  - horizon×2：−0.026 / −0.026（跨 0，拉长票期无用）
  - rest_floor：**−0.302 / −0.396**（两族显著更差）
  - commit 3：−0.068 / **−0.094**（一族显著更差）
- 串联：671/673（乐观两族旋钮零增量）+ 675（三结构旋钮零增量）→ **cells 吃满了当前引擎可及的余量**。
- 下一步用 oracle 判"世界天花板"还是"策略类天花板"。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（672–673，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
