"""One-shot: archive the D7 line and mark it PAUSED at the owner's request.

Owner (direct message, 2026-11-16): stop after this round and archive; the PC has
been running for three days and needs rest.  Verified uptime 30 hours.

This writes a pause marker + handover into auto-state-agi.md and the day log.
It does NOT kill any process: the gate launched this round (proc_143) is still
computing and is left alone; its result is recorded as pending.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "auto-state-agi.md"
LOG = ROOT / ".workbuddy-ai" / "memory" / "2026-11-16.md"

RUNNING = (
    "running: **⏸ D7 线已按 owner 直接指示暂停存档（2026-11-16 00:5x，owner 原话「跑完这轮就停下了，存档，"
    "我pc需要休息，它已经连轴转了3天」；实测本机连续运行 30 小时）**。"
    "**本轮（1474-1476）研究动作已全部收口，无未完成的实验、无待填章节**。"
    "**⚠ 唯一在跑的是本轮发起的门禁 proc_143（0:43:06 启动，正推进到 prereg_criterion_gate 子项）——"
    "未结束它（硬边界：不结束/修改其他进程），其结果未取得，不记为已通过；恢复后先读它或重跑一次门禁补记**。"
    "**已核实 0:50:55 那批进程是同一门禁的子步骤（父进程链 152804→158028→148392→142384→154600→72336），"
    "不是另一个循环，无双写风险**。"
    "**⚠ 恢复前须注意：本会话由 cron 触发，若 cron 仍在排程会继续唤醒代理；"
    "owner 要真正让机器休息，需自行暂停该定时任务（代理不擅自改排程）**。"
    "**★ 本轮最重要的正面结果（已两带确证，可安全存档）**：拆开 lo 双重角色后"
    "**知识宽度与存活逐位不变（0.6299／1.0826；55／50），误认证 193→6／118→9（率降 95.0%／88.9%）**。"
    "**未完项（恢复后按序）**：①S2 两带判词分裂待解（带1 unsafe 倍数 4.76／带2 all_three_met 倍数 1.39，"
    "根因 N 臂基线两带差 5.5 倍、相对门槛敏感）②S2 知识收窄效率待提（2.07／2.14 vs S1 0.63）"
    "③校准倍数 2.3–2.7 未过 2.0 门 ④per-resource 括号未做。"
    "**下一步须新预注册，不得事后改门槛；不得再排列 r̂ 估计量（1471 已穷举证上限）**。"
)

LOG_ENTRY = """

---

## ⏸ 存档停工（2026-11-16 00:5x，owner 直接指示）

**owner 原话**：「跑完这轮就停下了，存档，我pc需要休息，它已经连轴转了3天」。
**实测本机连续运行 30 小时**（LastBootUpTime 核）。**本轮研究动作已全部收口，现停工存档。**

### 存档时的真实状态

- **无未完成实验、无待填章节**；docs_cursor **1476**；两带 seed 2301000/2302000 已登记消耗。
- **唯一在跑**：本轮发起的门禁 `proc_143`（0:43:06 启动，正推进 prereg_criterion_gate 子项）。
  **未结束它**（硬边界：不结束/修改其他进程）；**结果未取得，不记为已通过**。
  恢复后先读它或重跑一次门禁补记。
- **已核实无双写**：0:50:55 那批进程是**同一门禁的子步骤**
  （父链 152804→158028→148392→142384→154600→72336），不是另一个循环。

### ⚠ 恢复前须注意（写给 owner 与下一个代理）

**本会话由 cron 触发**。**若 cron 仍在排程，会继续唤醒代理跑新轮次** ——
**owner 要真正让机器休息，需自行暂停该定时任务**；**代理不擅自改排程**。

### 本轮可安全存档的结论（已两带确证）

**★ 拆开 lo 的双重角色有效**：lo_act 只由自然命中更新、lo_know 含探边命中、脱靶同时压低两者。
**S1 vs P（探边策略相同，唯一差别是拆角色）**：
**知识宽度逐位相同 0.6299／1.0826、存活相同 55／50、命中相同**，
而**误认证 193→6／118→9，率降 95.0%／88.9%**；校准相对倍数从 9–11 降到 2.3–2.7。
⇒ **「知识改善」与「行动风险」成功解耦**。

**S2（拆角色＋省能量）修预算 bug 后**：存活 **32→77／23→74**、命中回到 6355／6202、
能量 **0→97.5／96.25**；**代价：知识宽度变差到 2.07／2.14**（事前声明的权衡）。

### 未完项（恢复后按序，均须新预注册）

1. **S2 两带判词分裂待解**：带1 `S1_unsafe`（倍数 4.76）／带2 `S6_all_three_met`（倍数 1.39）；
   根因 **N 臂自身两带误认证率差 5.5 倍**，相对门槛 ≤2×N 对基线波动固有敏感
   ⇒ 可考虑绝对+相对双轨或增带，**不得事后改门槛**。
2. **提高 S2 知识收窄效率**（2.07／2.14 vs S1 0.63）。
3. **校准倍数 2.3–2.7 未过 2.0 门**，须换信息源（1471 已证估计量排列无空间）。
4. **per-resource 括号**未做。

### D7 十轮累计的诚实结论（供恢复后快速接续）

- **世界侧**：W1 已实施并重冻（r 逐资源可变，120/120 边界随 r_i）。
- **端点侧**：r-free 前沿判据可测（非平凡 IN 821/误认证 0，静态世界）。
- **三臂**：两带均 **R3_unsound**，但 **17 例误认证逐事件确证全属传感噪声、半径错配零例**。
- **理论边界**：**T1 无界高斯噪声下绝对健全不可达**（构造性反例已验）
  ⇒ 北极星只能是「有界置信度的自我理解」。
- **信息瓶颈**：事实前沿上限 0.54、hi 钉死 6.0 ⇒ 区间太宽；探边能突破但代价大。
- **本轮突破**：拆角色解耦知识与行动，误认证降 95%／89%。

### 硬边界

未删用户文件、未外发、未不可逆破坏、未超出本仓库；未调用 AC922；未装依赖；
**未结束或修改任何进程（含仍在跑的门禁）**。
"""


def main():
    text = STATE.read_text(encoding="utf-8")
    lines = text.split("\n")
    idx = None
    for i, ln in enumerate(lines):
        if ln.startswith("running:"):
            idx = i
            break
    if idx is None:
        print("RUNNING_LINE_NOT_FOUND")
        return 1
    lines[idx] = RUNNING
    STATE.write_text("\n".join(lines), encoding="utf-8")
    print("running -> PAUSED marker at line", idx + 1)
    before = LOG.stat().st_size if LOG.exists() else 0
    with LOG.open("a", encoding="utf-8") as f:
        f.write(LOG_ENTRY)
    print("day log appended", before, "->", LOG.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())