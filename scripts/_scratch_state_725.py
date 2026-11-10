"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 724-725."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-19 21:20
docs_cursor: 725
band_cursor: 轴A 724 用 1785000/1795000/1805000（各 48 块）；探针占用 1900000–1900095（仅计时，不出结果）；下一空窗 1810000 起
running: 无
round_line: rsi（本轮做轴 A，下一轮回 RSI 724）
next_axisA: 726 两姿态×两族 2×2 交互——sparse_8 与 sparse_mid4，0.20|h1.5 与 0.10|h1.0 + cells，各 48 块，判据用交互项区间而非逐格显著性
next_rsi: 724 E 闸升级——把「是否也过」改成「过得多好」：记录 Δ_specificity，要求 W1 幅度显著大于 W2 或方向相反
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799、1645000–1647399、1655000–1659799、1705000–1709799、1715000–1719799、1745000–1749799、1755000–1759799、1785000–1789799、1795000–1799799、1805000–1809799（探针 1900000–1900095 不计入）
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000、1665000–1669799、1675000–1679799、1685000–1689799、1695000–1699799、1725000–1729799、1735000–1739799、1765000–1769799、1775000–1779799
running_axisA: 无
running_rsi: 无
last_axisA: docs/725（本轮，温和姿态 0/3）
last_rsi: docs/723（v3：0/11，early_reserve 非特异）
blocking: ①温和姿态 0.10|h1.0 在三族全不过门（+0.0130 / +0.0443 / −0.0469，MDE 0.042–0.058）→ 724 的二选一「姿态特有 / 档位普遍」两格都没判成；②**预注册判据有缺陷**：用「是否过门」当分类分界，等于要求先显著才能分类，726 改用交互项区间；③资源数 vs 间距仍不正交（8 资源×4× 族不存在）
last_blocks: 48（三族）
last_mde: 0.0418（mid4）/ 0.0577（short4）/ 0.0558（sparse_8）
last_verdict_word: 档位普遍（725：4× 档 0/2 过门；但方向排布只在描述层）
"""

SECTION = """## 本轮（724–725，轴 A）要点

- 724 预注册：温和姿态 `nearest|0.10|h1.0` 对 `cells`，三族各 48 块（`sparse_mid4` 1785000 / `sparse_short4` 1795000 / `sparse_8` 1805000），2,304 命 11.9 s。
- 725 判决 **`harm_is_tier_general`（4× 档 0/2）**：
  - `sparse_mid4` +0.0130 [−0.0288,+0.0549]（MDE 0.0418）；
  - `sparse_short4` +0.0443 [−0.0135,+0.1020]（MDE 0.0577）；
  - `sparse_8` 参照臂 −0.0469 [−0.1027,+0.0089]（MDE 0.0558）。
- 方向排布与激进姿态**交换**（激进：8 资源 +0.084 / 4× 负；温和：8 资源 −0.047 / 4× 正），但**三个数都没过门** → 只作描述，不作结论（708→717 已经因此吃过一次亏）。
- 判据缺陷已记：用「过门」当二选一分界，导致 H1/H2 两格都判不成；726 改用**交互项区间**。
- 顺带做了并发探针（不计入 results）：1/6/12/24 工作进程 → 61.6 / 132.1 / 140.9 / 101.9 命/秒。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（722–723，RSI）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
