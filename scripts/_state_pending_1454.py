"""One-shot: close out the round with the gate still running (honest pending).

The gate was launched this round (proc_63) and is still computing.  Process
diagnosis showed a child at 58s cumulative CPU / 21MB RSS -- it is progressing
through the slow full-hash item, not hung.  Rather than keep waiting, record the
pending state so the next round reads the result instead of relaunching.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "auto-state-agi.md"
LOG = ROOT / ".workbuddy-ai" / "memory" / "2026-11-15.md"

RUNNING = (
    "running: 1451-1454 D7 专攻第四轮研究动作已收口（世界升级 W1 判 V1："
    "120/120 资源边界随 r_i、默认分支 125 行逐位一致、契约 9 项全过、"
    "全套 pytest 退出码 0（819 通过 3 跳过）、零漂移一致、已显式重冻 environment.py 一项；"
    "另落 1454 三臂执行预注册并登记带 2301000/2302000，**本轮未跑三臂**）。"
    "**⚠ 门禁 --strict（proc_63）本轮发起后仍在运行，结果未取得，不记为已通过**。"
    "诊断：子进程累计 CPU 58 秒、RSS 21MB ⇒ 真在跑（慢项全量哈希重算），非卡死；"
    "**下一轮先读 proc_63 结果补记，不重复发起门禁**。"
    "上一轮 proc_38 结果为 6 绿 4 红（已知 4 红待 owner，无新增红），可作对照。"
    "下一步＝按 1454 跑 E-H7-2 三臂两独立带（R3 优先、分母门、按 r_i 符号分层）。"
)

LOG_ENTRY = """

### 本轮收口：门禁仍在跑，如实记为待补记（不记为已通过）

`run_all_gates.py --strict`（proc_63）本轮发起后**仍在运行，结果未取得**。
**诊断**：门禁子进程累计 CPU **58 秒**、RSS **21MB** ⇒ **真在计算**（慢项为全量哈希重算），
**不是卡死**；连续等待无增量输出，故停止等待、如实记待补记。
**下一轮先读 proc_63 结果补记，不重复发起门禁**。
上一轮 proc_38 的结果是 **6 绿 4 红**（已知 4 红待 owner，无新增红），可作对照。

**本轮已完成且已验证的部分**（不受门禁未结束影响）：
- W1 世界升级判 **V1_world_upgraded**：默认分支 **125 行逐位一致**、
  r_i 方差 0.0874（60 低/60 高于 1.0）、**边界随 r_i 120/120**
- **契约 9 项全过**、**全套 pytest 退出码 0（819 通过 3 跳过）**、**零漂移逐位一致**
- **显式重冻 environment.py 一项**（读回验证通过，清单已备份），
  范围外 `perturbations.py` CRLF 红**保持原状未动**
- docs/1454 三臂执行预注册落盘，带 **2301000/2302000** 已三查登记（**本轮未跑三臂**）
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
    print("running line updated at", idx + 1)
    before = LOG.stat().st_size
    with LOG.open("a", encoding="utf-8") as f:
        f.write(LOG_ENTRY)
    print("day log appended", before, "->", LOG.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())