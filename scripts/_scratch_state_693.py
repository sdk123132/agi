"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 692-693."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 10:40
docs_cursor: 693
band_cursor: 轴A 692 用 1557000 与 1562000（各 24 块）；下一空窗 1564400 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 694 sparse_8 组合的相邻结构检验——同族不同资源数（6/8/12 档）判它是「稀疏档」还是「就这一族」
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/693（本轮，v17 确认）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①sparse_8 六带 6/6 为正（均值 +0.084），v17 = confirmed；但幅度带间波动大（+0.005~+0.141）；②机制仍未识别；③跨族仍 0/4（684）
last_blocks: 24
last_mde: 0.062–0.083（693 本轮两带）
last_verdict_word: 确认（693：六带 6/6 为正，均值 +0.084；四带区间不含 0）
"""

SECTION = """## 本轮（692–693，轴 A）要点

- 692 预注册：补两带凑六带，**先写比例规则**（≥5/6 确认 / 4/6 mixed / ≤3/6 撤键），不是"补到过为止"。
- 693：**6/6 为正 → confirmed**。768 命 2.8 s。
  - 六带：+0.1042 / +0.1042 / +0.1406 / +0.0052 / +0.0729 / +0.0781，均值 **+0.084**。
  - 四带区间不含 0（1526200/1528600/1538200/1562000）；1557000 跨 0；1554600 未存存活区间。
  - `policy_axisA_v17`：`sparse_8.combo_status` → confirmed（6/6），策略键不变。
- 首版 JSON 把 1554600 的距离中介区间误当存活区间打印，已出 `_b` 修正（文档引 `_b`）。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（690–691，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
