"""One-shot: replace the pending-gate note with the actual proc_63 result."""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "auto-state-agi.md"
LOG = ROOT / ".workbuddy-ai" / "memory" / "2026-11-15.md"

RUNNING = (
    "running: 无（1451-1454 D7 专攻第四轮已收口）。"
    "**世界升级 W1 判 V1_world_upgraded**：默认分支 125 行逐位一致、"
    "r_i 方差 0.0874（60 低/60 高于 1.0）、**边界随 r_i 120/120 资源**、"
    "契约 9 项全过、全套 pytest 退出码 0（819 通过 3 跳过）、零漂移逐位一致；"
    "**已显式重冻 environment.py 一项**（读回验证通过，清单备份 registered_artifacts.pre_1451.json）。"
    "**门禁 --strict 已跑完（proc_63，退出码 1）：6 绿 4 红，与已知待 owner 的 4 红一致，无新增红**。"
    "绿=tests／replay 400/400／doc numbers ALL CONSISTENT／block vectors violations 0／symbols／"
    "prereg criteria（docs>=1362=49，GREEN 3／AMBER 0／RED 0，drift no，自检 3/3 PASS）；"
    "红=registered artifacts／axis-A identity（docs/861）／avoidable gaps／strict digests（级联）。"
    "**⚠ 重冻生效的独立证据：registered artifacts 漂移项由上一轮 2 项降为本轮 1 项，"
    "environment.py 已不再漂移，仅剩 perturbations.py 的 CRLF 行尾红（docs/859 待 owner，本轮刻意未动）**。"
    "**另落 1454 三臂执行预注册并登记带 2301000/2302000，本轮未跑三臂**。"
    "下一步＝按 1454 跑 E-H7-2 三臂两独立带（主端点非平凡 IN 误认证率、分母门、"
    "R3 优先、R6 方向分裂优先于 R1/R2、按 r_i 符号分层、两带同向）。"
)

LOG_ENTRY = """

### 门禁收口补记（proc_63 已结束，本轮完整收口）

`run_all_gates.py --strict` 已跑完，退出码 1：**6 绿 4 红，与已知待 owner 的 4 红一致，无新增红**。

- 绿：tests／replay **400/400**／doc numbers **ALL CONSISTENT**／
  block vectors violations **0**／symbols／prereg criteria
  （docs>=1362=**49**，GREEN 3／AMBER 0／RED 0，drift no，回归自检 **3/3 PASS**）
- 红：registered artifacts／axis-A identity（docs/861）／avoidable gaps／strict digests（级联）

**⚠ 重冻生效的独立证据**：registered artifacts 的漂移项
**由上一轮 2 项（environment.py + perturbations.py）降为本轮 1 项（仅 perturbations.py）**
⇒ **environment.py 已不再漂移，重冻确实生效**；
剩余那项是 docs/859 的 CRLF 行尾红，**本轮刻意未动、仍待 owner**。

本轮 4 份新文档（1451/1452/1453/1454）均带 `gaps_considered: none`，未新增 gaps 违规。
running 行已清为「无」。**本轮未跑三臂**，1454 预注册与带 2301000/2302000 已就绪。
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