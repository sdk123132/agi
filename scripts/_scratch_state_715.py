"""One-off: rewrite the header block of auto-state-agi.md for RSI round 714-715."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 17:35
docs_cursor: 715
band_cursor: RSI 714 用 1685000（W1）与 1695000（W2，各 48 块）；轴 A 下一空窗 1659800 起
running: 无
round_line: rsi（框架刚落地，owner 指定连续做；下一轮回 axisA）
next_axisA: 补 707 遗留：farthest|0.30|h1.5 对 cells，sparse_8 与 sparse_mid6 各 48 块（姿态是否随世界翻转）
next_rsi: 716 锚点扩到 20/60/120/180，让框架自找「哪一步开始分开」；新增 late_reserve 链与切换率代理
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799、1645000–1647399、1655000–1659799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000、1665000–1669799、1675000–1679799、1685000–1689799、1695000–1699799
running_axisA: 无
running_rsi: 无
last_axisA: docs/709（检索备忘）
last_rsi: docs/715（本轮，生物因果链框架 v1：0/6，五闸全具名断点）
blocking: ①框架已落地为包 `src/viability_agi/causal/`（schema/biology/gates/ledger/engine + 12 契约测试），哈希链账本可验证；②首跑 0/6，且 **reserve/risk 连 A 闸都不过 → 60 步时两臂生理状态未分开**，效应在 60 步之后；③information 被生理符号闸打掉（拟合负、先验正）；④首跑有 world 标签 bug（全零），已修出 `_b`
last_blocks: 48（两世界）
last_mde: 见 JSON（A 闸 reserve 1.53 / risk 0.084）
last_verdict_word: 零链（715：0/6，断点全部具名）
"""

SECTION = """## 本轮（714–715，RSI）要点

- **框架落地**（owner 要"真正的框架"）：`src/viability_agi/causal/` 五模块——`schema`（链/生活史，强制子节点先于结果窗口）、`biology`（生理符号先验库）、`gates`（A/B/C/D/E 五闸，纯函数）、`ledger`（哈希链追加式证据账本）、`engine`（表→判决+断点）；`tests/test_causal_framework.py` 12 个契约测试全绿。
- 714 预注册五闸 + 六条生理链；715 首跑（1,536 命 8.1 s）：
  - W1 `sparse_8` 0.5260 → 0.5469（+0.0208，区间跨 0）；W2 `sparse_short6` 0.8672 → 0.8385（−0.0286）。
  - **0/6 过闸**，断点全部具名：`reserve`/`stress`/`risk` 断在 A（60 步时状态未分开）、`intake`/`travel` 断在 D（路径符号与总效应相反）、`information` 断在 B+C（拟合符号与生理先验相反）。
  - 硬信息：**前 60 步两臂生理状态相同、结果不同 → 效应在 60 步之后**。
- 首跑 bug：world 标签写错导致全零，已出 `_b`（"全零"与"全过"同为装置故障外观）。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（712–713，RSI）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
