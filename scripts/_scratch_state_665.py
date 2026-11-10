"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 664-665."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 23:40
docs_cursor: 665
band_cursor: 轴A 664 用 1510800（24 块，1510800–1513199）；下一空窗 1513200 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 666 放弃钳制，改匹配比较——在已有 seed_rows 里找「距离相近、存活不同」的块对，判距离是否可识别
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/665（本轮）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①机制叙述按 ②c 逐族分别判（历史 docs 未动）；②乐观入库待定（中介不可识别）；③**钳制类干预已三次失败**，不再用钳制分离中介
last_blocks: 24
last_mde: 0.084–0.105（665 B−C）
last_verdict_word: 装置不成立（665：钳制同时掐断进食路径，B 存活反而低于 C；sparse_8 探针 capfrac 偏高一倍未触发）
"""

SECTION = """## 本轮（664–665，轴 A）要点

- 664 预注册：钳移动频率（不是速度），把 0.5× 的移动步占比压到 1.0× 水平。
- 665：**装置不成立（第三次）**，但这次给出原因：
  - mid6：强制 48.1 步，B 存活 0.667 < C 0.719（钳死）；sparse_mid：52.8 步，B 0.250 < C 0.516（钳死）。
  - sparse_8：探针 capfrac 0.783 高于实际 0.473 → 一次没咬。
  - **结论**：钳制同时掐断"走过去吃饭"，掐中介=掐策略，不是手术刀。
- 另一教训：3 条命的探针不足以定上限（capfrac 偏高一倍）。
- **装置教训登记**：spawn 子进程不继承父进程全局——已第四次踩（647/652/664），凡 CLI 参数必须放进任务元组。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（662–663，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
