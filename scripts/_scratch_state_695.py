"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 694-695."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 11:05
docs_cursor: 695
band_cursor: 轴A 694 用 1580000（24 块）；下一空窗 1582400 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 696 收口「穷举→六带→跨族 0/4→邻域 0/5」并把「资源数是关键轴」写成待检验假设（需引擎加档位，走 L2 提案）
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/695（本轮，邻域 0/5）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①sparse_8 组合是族内特例：六带 6/6 为正（均值 +0.084）但跨族 0/4、邻域 0/5（五族全负，short6 显著更差）；②机制未识别；③「资源数是关键轴」需引擎加档位才能验
last_blocks: 24
last_mde: 0.050–0.062（695 五族，24 块）
last_verdict_word: 族内特例（695：邻域 0/5，方向为负）
"""

SECTION = """## 本轮（694–695，轴 A）要点

- 694 预注册：拿五个**无配置条目**的稀疏族（mid4/mid6/short4/short5/short6）跑同一条组合，基线 `cells`，`1580000` 带 24 块 × 8 种子。
- 695：**0/5 过门，全部为负** → `sparse8_specific`。
  - −0.005 / −0.031 / −0.057 / −0.047 / **−0.073**（`sparse_short6` 区间 [−0.133,−0.013]，显著更差）。
  - 1,920 命 12.2 s。
- 合起来：`sparse_8` 的组合**不外推**，是族内特例；`confirmed` 只表示"复现过六带"，不表示机制已知。
- 事后假说（未检验）：8 资源是密度居中的唯一一档，6 太多散、12 太富裕。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（692–693，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
