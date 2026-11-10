"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 684-685."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 07:30
docs_cursor: 685
band_cursor: 轴A 684 用 1531000（24 块，1531000–1533399）；下一空窗 1533400 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 686 补分辨率——sparse_mid（+0.094，差 0.005）与 sparse_short（+0.052）各用 48 块新带复判；两者过则按族写 v14，否则记 sparse_8 专有
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200（12 块）、1526200（12 块）、1528600–1530999、1531000–1533399
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/685（本轮）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①候选 nearest:0.2|h1.5 跨族 0/4，未写 config；但五族按基线呈单调（0.46→+0.104、0.90→−0.026）；②机制未识别；③675 的「天花板」应改写为「强族封顶、弱族有量」
last_blocks: 24
last_mde: 0.049–0.124（685 四族）
last_verdict_word: sparse8_only（685：0/4 过门；sparse_mid +0.094 差 0.005）
"""

SECTION = """## 本轮（684–685，轴 A）要点

- 684 预注册：`nearest:0.2|h1.5` 对四族已采纳规则各比 24 块；≥3/4 才写 v14。
- 685：**0/4 过门 → 不写 config**。
  - mid6（0.880）−0.021、short6（0.896）−0.026 → **基线高的族反而更差**
  - sparse_short（0.484）+0.052、sparse_mid（0.609）+0.094（差 0.005 未过门）
- **关键结构**：按基线排开呈单调——0.46→+0.104、0.48→+0.052、0.61→+0.094、0.88→−0.021、0.90→−0.026。
- 675 的"天花板"改写：**强族封顶、弱族仍有余量**，填余量的工具是「更激进的目标选择」。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（680–683，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
