"""One-off: rewrite the header block of auto-state-agi.md for RSI round 710-711."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 15:55
docs_cursor: 711
band_cursor: RSI 710 用 1466500（24 块）；轴 A 下一空窗 1659800 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（本轮做完 RSI，下一轮回到轴 A；RSI 的 712 排在 710 后面）
next_axisA: 710-followup：farthest|0.30|h1.5 对 cells，sparse_8 与 sparse_mid6 各 48 块，判姿态是否随世界翻转
next_rsi: 712 因果链智能体 v1——子节点改固定早窗口（第 200 步）+ 出生点距离协变量 + A 环/洗牌不变；仍只写 proposal
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799、1645000–1647399、1655000–1659799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（本轮用 1466500，未越界）
running_axisA: 无
running_rsi: 无
last_axisA: docs/709（检索备忘）
last_rsi: docs/711（本轮，因果链审计 v0 + 提案撤回）
blocking: ①因果链审计 v0 太松：三条链全过（含块固定效应后仍全过），因 coverage/dist 是累积量（反向因果）且出生点距离未控；②proposal 已撤回并写明"怎么改才能测"；③v1（712）需固定早窗口 + 出生点协变量，若仍全过则本装置分辨力到头，应换世界
last_blocks: 24（RSI）
last_mde: 见 JSON（A 环 paired；C1 最小 11.6 区间半宽）
last_verdict_word: 太松（711：三条链全过 → 提案撤回）
"""

SECTION = """## 本轮（710–711，RSI）要点

- 710 预注册：**因果链审计智能体 v0**——固定三条链（pick→coverage/dist/first_meal_step→存活），A 环配对+符号检验+1000 次块内标签随机化，B 环臂内块级回归，两环都过才写 proposal。
- 711：
  - 第一遍（1466500，384 命 1.7 s）：**三条链全过**，存活 0.4792 → 0.5677；C1 Δcoverage +23.40 [+11.59,+35.20]、C2 Δdist +6.08 [+2.78,+9.39]、C3 Δfirst_meal −33.07 [−52.13,−14.02]。
  - 第二遍（块固定效应，n=384）：**还是三条全活**（斜率 0.00344 / 0.00980 / −0.00261）。
  - 判决：**检验太松**。两个未控混淆——累积量（活得久→累积多，反向因果）、出生点距离（早吃且活久）。**proposal 当场撤回**，撤回文件写明 v1 需要的三项改法。
- 方法论：能打断自己产物的审计器才有用；v0 的产出被 v0 的下一层检验打掉两次。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（707–709，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
