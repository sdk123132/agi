"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 666-667."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 00:25
docs_cursor: 667
band_cursor: 轴A 666 用 1513200（24 块，1513200–1515599）；下一空窗 1515600 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 668 把 0.5× 成本先验补到 sparse_short6 与 sparse_short（同设计 24 块），过门则并入 v11
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/667（本轮，采纳）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①机制叙述按 ②c 逐族分别判（历史 docs 未动）；②**机制未识别**但已采纳乐观旋钮（v11 provisional）；③钳制类干预三次失败，不再用
last_blocks: 24
last_mde: 0.077–0.102（667 三族）
last_verdict_word: 显著优于（667：0.5× 对 1.0× 三族全过门 +0.213/+0.213/+0.198；已写 v11）
"""

SECTION = """## 本轮（666–667，轴 A）要点

- 666 预注册：0.5× 成本先验的采纳前确认跑（新带、两臂、24 块、三族）。
- 667：**3/3 过门 → 采纳**。1,152 命 5.9 s。
  - mid6 0.656→0.870（+0.213 [0.137,0.291]）；sparse_8 0.328→0.542（+0.213）；sparse_mid 0.453→0.651（+0.198 [0.096,0.300]）。
  - 块为正 18/21/18，MDE 0.077–0.102。
- **写入 `configs/policy_axisA_v11.json`**：三族各加 4 键（scale 0.5 / ledger true / evidence / status provisional），其余键未动（已校验），supersedes v10。
- 回退：删该族 `cost_prior_scale` 即回 v10 行为。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（664–665，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
