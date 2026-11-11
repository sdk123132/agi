"""One-shot state-file updater for the 859-861 round (UTF-8, header only).

The brief says: rewrite the header with a script, never by hand, because hand edits corrupt
Chinese text.  This replaces every field line above the first "## 本轮" heading, inserts the
new round's summary section, and leaves the whole history below untouched.
"""
from __future__ import annotations

import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """# auto-state-agi.md — 自动化状态

last_run: 2026-11-21（项目日期；本机时钟 2026-11-12 02:36，二者不一致，记录备查）
docs_cursor: 861
band_cursor: 轴A 1850000–1850199 已用（1200 命）；下一空窗 1855000 起；RSI 下一空窗 2155000 起
running: 无
round_line: rsi（下一轮）
step_cursor: S1=装置已证明能测 do 层（861：Δ +0.100/+0.070/+0.335，锚点 36/36）；S2=未动（世界发生器未建、无泄漏检查）；S3=未动；S4=已结案（792 评估者与被评估者同源）；S5=未开始
last_external_gain: 不适用（本轮是 S1 装置标定，不是 RSI 轮；RSI 的外部/自评收益对照仍停在 792）
no_progress_streak: 0
hw: 本机 nvidia-smi 返回 255「Failed to initialize NVML: Unknown Error」；.venv 无 torch（results/hw_probe_5070.json）→ CUDA 侧一律不能跑，禁装依赖；本轮纯 CPU
next_axisA: 862 第二带 1855000 复现 cliff_is_search（判据原样抄 860，不临场改），并拆 short6 的剩余缺口：首餐中位 7→7 不变而死亡 21→7
next_rsi: 862 清单式复核：既往把 mortality@50 当「早死风险」的结论，须按 861 读成「首餐是否发生」；只列清单与影响面，不改历史文档
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799、1495400–1497799、1501100–1503499、1503600–1505999、1506000–1508399、1508400–1510799、1510800–1513199、1513200–1515599、1515600–1517999、1518000–1520399、1520400–1522799、1522800–1525199、1525200、1526200、1528600–1530999、1531000–1533399、1533400–1538199、1538200–1540599、1545000–1554599、1554600–1556999、1557000–1559399、1562000–1564399、1580000–1582399、1585000–1589799、1595000–1599799、1605000–1609799、1615000–1619799、1625000–1627399、1635000–1639799、1645000–1647399、1655000–1659799、1705000–1709799、1715000–1719799、1745000–1749799、1755000–1759799、1785000–1789799、1795000–1799799、1805000–1809799、1835000–1839799、1845000–1849799、1850000–1850199
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000、1665000–1669799、1675000–1679799、1685000–1689799、1695000–1699799、1725000–1729799、2150000（探针 600 命）；下一空窗 2155000 起
running_axisA: 无
running_rsi: 无
resources: **AC922 不得调用**（owner 明示：其它任务占用）。只在本机跑，workers ≤6（本轮用 6）。
last_axisA: docs/859（门禁红=CRLF 行尾，非内容漂移；A/B 两选项都错位）、docs/860–861（早死悬崖=零进餐，方位干预 Δ +0.100/+0.070/+0.335）
last_rsi: docs/856–857（切点剖面：@20 全 0、@50 = 11%/7%/0.5%、@100 = 14%/8.5%/1.5%；死亡悬崖在 23–30 步）
blocking: ①**需授权 CUDA torch**（nvidia-smi 255、.venv 无 torch；CUDA 侧一律不能跑，禁装依赖）；②**非平稳世界发生器未完成**且无泄漏检查 → S2/S3 这一步没有装置可跑；③**S4 外部探针未定义**（种子/状态/判据三条未落盘）→ 任何「自我改进」外部收益都不可判
last_blocks: 1200 命（3 族 × 200 seed × 2 臂，带 1850000，8.2 s）+ 锚点 200 命
last_mde: 0.05（预注册值；三族实测 CI 宽度 0.035–0.130，均不含 0）
last_verdict_word: cliff_is_search（G1 过、锚点 36/36 逐位、三族 P1 全过；第一轮 device_invalid 已作废并留档）

## 本轮（859–861，轴 A）要点

- **859 门禁红的真相是换行符**：清单里的 `63b9df86…` 是 **HEAD 的 blob**（LF，24098 字节），
  盘上是 checkout 写的 **CRLF**（24648 字节，550 个 `\\r\\n`），归一化后**逐字节相同**。
  所以 A（重新冻结）会把行尾写进信任根、B（查来源）答案是「就是 HEAD」。**两个选项都错位**，
  不改清单、不改 FROZEN、不改 checker，门禁该红就红。
- **860/861：早死悬崖 = 零进餐**。A 臂三族 `死亡@50 ≡ 从未进食`（24/24、21/21、70/70），
  六格全等 → 50 步内死的命**一顿都没吃过**；世界算术（E0=50、走 2.5/步 → 20 步走死线）解释了这个形状。
- **方位干预（前 15 步、仅视野为空时给真实最近资源方向）**：Δ(A−B) = **+0.1000 [+0.060,+0.145]**、
  **+0.0700 [+0.035,+0.110]**、**+0.3350 [+0.270,+0.400]**，三族 `cliff_is_search`；剂量 13%–30%。
- **自己抓到自己一次**：第一轮对照臂漏 `frontier_pick="cells"`，锚点读 83（应 36）→ `device_invalid`，
  结果文件留档；修装置（不是换参数）后锚点 **36/36 逐位**。
- **没量到的**：short6 首餐中位 7→7 不变而死亡 21→7 → 机制不是「吃得更早」，剩余缺口留给 862。
- **门禁**：symbol_scan 0、block_vector 0；`axisA_identity_check` exit 1 全是 `bad_value`，
  因为它要求 anchor ∈ {5,10,20}，而本轮切点是 50 —— **词表缺口**，没把 50 塞进去（塞了闸就废）。
"""


def main() -> int:
    text = io.open(PATH, encoding="utf-8").read()
    idx = text.find("\n## 本轮")
    if idx < 0:
        print("REFUSING: no '## 本轮' section found; refusing to guess")
        return 2
    tail = text[idx + 1:]
    new = HEADER + "\n" + tail
    io.open(PATH, "w", encoding="utf-8", newline="\n").write(new)
    print("rewrote header; kept %d chars of history" % len(tail))
    print("docs_cursor line:", re.search(r"docs_cursor: .*", new).group(0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
