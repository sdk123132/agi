"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 658-659."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 21:00
docs_cursor: 659
band_cursor: 轴A 658 用 1503600（24 块，1503600–1505999）；下一空窗 1506000 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**，owner 已确认；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 660 分离中介——0.5× 偏置下加「每百步行走上限」，判距离是否是被识别的那条
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门改为族内已采纳规则为对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停中）
running_axisA: 无
running_rsi: 无
last_axisA: docs/659（本轮）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①机制叙述重写按 owner 裁决走「逐族分别判」（②c），未动历史 docs；②乐观入库仍待定（①b 已选：先做中介，本轮已做，机制未完全识别）
last_blocks: 24
last_mde: 0.058–0.213（659 各差）
last_verdict_word: 中介成立（659：3/3 族有 ≥0.5 份额的中介；距离 +12.2/+12.4/+12.8，但三中介共线，归因未识别）
"""

SECTION = """## 本轮（658–659，轴 A）要点

- 658 预注册：乐观中介分解（距离/覆盖/餐数），块级回归取份额；判据「存在 ≥0.5 的中介」。
- 659：**中介成立 3/3**，但归因不可分辨。
  - 距离 Δ(0.5−1.0)：**+12.2 / +12.4 / +12.8**（区间不含 0）；覆盖 +38.3 / +39.4 / +39.3。
  - 份额 0.30–1.33（mid6 覆盖 >1，截距为负）→ 三中介共线，分不出主次。
  - 过的中介：mid6/8 记「餐数」、sparse_mid 记「距离」——这是规则机械选出的，不是识别结果。
- 接 628：吃得更多不是原因（干预否证），走得更多是伴随量 → **多动是收益的最近邻**。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（656–657，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
