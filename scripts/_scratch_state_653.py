"""One-off: rewrite the header block of auto-state-agi.md for axis-A round 652-653."""
from __future__ import annotations

import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "auto-state-agi.md")

HEADER = """last_run: 2026-11-18 18:05
docs_cursor: 653
band_cursor: 轴A 652 重跑用 1492400（24 块，1492400–1494799）；下一空窗 1494800 起需严格查（|s-u| ≥ 2400）
running: 无
round_line: axisA（**RSI 线按 owner 指示暂停**，不再轮换到 RSI）
next_axisA: 654 用 agent.ents 里记下的资源位置做低能量导航（不依赖当下视野），检验「提前吃」是否可行
next_rsi: **停**（owner 指示）——无任务；649 的底座三选一未裁
band_axisA: 1327800–1339199、1343200–1347999、1351800–1354199、1356800–1359199、1360100–1362499、1364700–1367099、1401400–1403799、1442800、1486200–1488599、1492400–1494799
band_rsi: 1235600–1247599、1339200–1340799、1367800–1387500、1404400–1440000、1444000–1474000（暂停中）
running_axisA: 无
running_rsi: 无
last_axisA: docs/653（本轮，更正+重跑）
last_rsi: docs/649（提交 230c9a3，线已停）
blocking: ①跨世界无共享空间结构（649）——记忆落地须改底座，等人裁；②机制叙述待重写（628 起）；③已修参数传递缺陷（653，spawn 不继承全局）
last_blocks: 24
last_mde: 0.104–0.140（647 重跑探针）；652 判比例为不可判口径
last_verdict_word: 不可表达成立（652 重跑：value P0 0.705 / 0.846 / 0.839，三族全 ≥0.6）
"""

SECTION = """## 本轮（652–653，轴 A）要点

- 652 预注册：按臂重判视野，value 三族 P0 全 ≥0.6 即判「低能量时不可表达」。
- **发现装置缺陷**：`--band/--thresh` 在 spawn 子进程里失效（改了父进程全局，子进程重导入拿默认值）。
  - 证据：652 第一次跑的数与 651 逐位相同。
  - 影响：647 探针（标 35 实跑 20）、652 第一次（标 1492400 实跑 1486200）。643/651 无 CLI 覆盖，未受影响。
  - 修法：band/thresh 放进任务元组显式传递。
- 重跑：**value P0 0.705 / 0.846 / 0.839**（三族全 ≥0.6）→ **不可表达成立**；阈值 35 真剂量 1.3–2.8 步/命（20 时 ~1.0），仍远低 30。
- 历史 docs 不改，更正只写 653。

"""


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("last_run:"))
    end = next(i for i, l in enumerate(lines) if l.startswith("last_verdict_word:"))
    new = lines[:start] + HEADER.rstrip("\n").split("\n") + lines[end + 1:]
    anchor = next(i for i, l in enumerate(new) if l.startswith("## 本轮（650–651，轴 A）"))
    new = new[:anchor] + SECTION.rstrip("\n").split("\n") + [""] + new[anchor:]
    io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(new))
    print("header %d-%d replaced; section inserted at %d" % (start + 1, end + 1, anchor + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
