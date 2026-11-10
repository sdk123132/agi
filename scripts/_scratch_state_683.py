"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 680-683."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 06:40
docs_cursor: 683
band_cursor: 轴A 683 用 1528600（24 块，1528600–1530999）；挖掘用 1525200 / 1526200（各 12 块）；下一空窗 1531000 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 684 跨族检验——nearest:0.2|h1.5 对三族（mid6 / sparse_short / sparse_mid）各自已采纳规则，24 块新带；≥3/4 过门才写 v14
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200（12 块）、1526200（12 块）、1528600–1530999
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/683（本轮，正向候选确认）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①**正向候选待跨族**：nearest:0.2|h1.5 在 sparse_8 两带复现 +0.104，未过其它族，未写 config；②机制未识别；③「逐旋钮扫描漏交互」——675 的负结果需按交互重读
last_blocks: 24
last_mde: 0.094（683）
last_verdict_word: 确认成立（683：nearest:0.2|h1.5 − cells = +0.104 [0.010,0.198]，MDE 0.094，14/24）
"""

SECTION = """## 本轮（680–683，轴 A）要点

- 680 预注册：穷举 80 条变体（pick×margin×horizon×rest×commit），A 带排序、B 带确认、前二阶段止损。
- 681：**挖到一条压线**。nearest:0.2|h1.5 = 0.573（cells 0.521）；B 带 +0.104 [+0.004,+0.205]，MDE 0.101（压线，80 选 1 疑为假阳性）。
- 682 预注册：第三带单次确认（24 块，只测这一条）。
- 683：**确认成立**。0.563 vs 0.458，Δ **+0.104 [0.010, 0.198]**，MDE 0.094，14/24。
  - 两带点估计一字不差、分辨率翻倍后区间更紧 → 不是多重比较的假货。
- 关键发现：**horizon 单独用无效（675 的 −0.026），与宽带 nearest 组合才生效**——逐旋钮扫描漏了交互。
- 未写 config：按约定需先过三族组合检验（684）。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（678–679，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
