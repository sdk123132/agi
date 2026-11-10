"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 690-691."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 09:55
docs_cursor: 691
band_cursor: 轴A 690 用 1554600（24 块，1554600–1556999）；下一空窗 1557000 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 692 补两带把 sparse_8 的组合比例判死——≥5/6 带正→confirmed；4/6→mixed 结案；≤3/6→撤键回 v13
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/691（本轮，状态更正）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①**sparse_8 组合四带 3 正 1 零**（+0.104/+0.104/+0.141/+0.005），v16 状态降为 mixed；②中介份额在 T≈0 时不可读，机制仍未识别；③685 的基线阶梯已推翻（689）
last_blocks: 24
last_mde: 5.06–18.76（中介单位，691）
last_verdict_word: 不成立（691：第四带 T=+0.005；四带 3/4 正改判 mixed）
"""

SECTION = """## 本轮（690–691，轴 A）要点

- 690 预注册：`sparse_8` 组合的中介（覆盖/距离/最低能量/餐数），判方向 + 份额 ≥0.5。
- 691：**第四带打空**。384 命 1.8 s。
  - 存活 0.557 vs 0.563，**T = +0.005**——这一带没效应。
  - 四带：+0.104（12bk）/ +0.104（24）/ +0.141（24）/ **+0.005（24）** → 3 正 1 零。
  - 中介：只有**距离** +5.09 [+0.03,+10.15]（MDE 5.06）勉强动；份额 2.3–3.8 全失真（T≈0，除法无意义）。
- **v16**：只改 `sparse_8.combo_status` → mixed，列出四带；**未增删任何策略键**（已校验与 v15 一致）。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（688–689，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
