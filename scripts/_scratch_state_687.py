"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 686-687."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 08:20
docs_cursor: 687
band_cursor: 轴A 686 用 1533400（48 块，1533400–1538199）；下一空窗 1538200 起（严格 |s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 短期停**；恢复时先按 ④ 改 L0 采纳门、按 ③a 上固定布局族）
next_axisA: 688 复现 v14 条目——sparse_8 与 sparse_short 各 24 块新带；sparse_mid 用 96 块判（唯一卡中段的族）
next_rsi: **停**（owner 确认短期不搞）；已批未做：④ L0 采纳门换族内对照；③a 固定布局族底座
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停）
running_axisA: 无
running_rsi: 无
last_axisA: docs/687（本轮，采纳 v14）
last_rsi: docs/649（提交 230c9a3，线暂停）
blocking: ①v14 两条目均为单带（sparse_8 两带），待 688 复现；②机制未识别（combo_status provisional）；③「基线越低越有效」是次序不是剂量
last_blocks: 48
last_mde: 0.055–0.067（687 两族）
last_verdict_word: 显著优于（687：sparse_short +0.073 [0.018,0.128] 过门并采纳；sparse_mid +0.055 跨 0 未过）
"""

SECTION = """## 本轮（686–687，轴 A）要点

- 686 预注册：`sparse_mid` 与 `sparse_short` 放大到 48 块；过门则按族写 v14（`sparse_8` 依 683 直接并入）。
- 687：**sparse_short 过门**（0.401→0.474，+0.073 [0.018,0.128]，MDE 0.055，26/48）；`sparse_mid` 未过（+0.055，跨 0）。
- **写 `policy_axisA_v14`**：`sparse_8` + `sparse_short` 两族各加 `frontier_pick=nearest / pick_margin=0.20 / frontier_horizon_mult=1.5`，其余键逐字未动（已校验）。
- 图景：基线 0.40→+0.073（采纳）、0.46→+0.104（采纳）、0.63→+0.055（跨 0）、0.88→−0.021、0.90→−0.026。
- 组合效应确认：horizon 单用无效（675 −0.026），与宽带 nearest 组合才有效——逐旋钮扫描漏了交互。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（684–685，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
