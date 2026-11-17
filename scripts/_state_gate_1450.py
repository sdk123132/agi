"""One-shot: record the completed gate run (proc_38) for the D7 1447-1450 round."""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "auto-state-agi.md"
LOG = ROOT / ".workbuddy-ai" / "memory" / "2026-11-15.md"

GATE = (
    "**门禁 --strict 已跑完（proc_38，退出码 1）：6 绿 4 红，"
    "与已知待 owner 的 4 红完全一致，无新增红**。"
    "绿=tests／replay 400/400／doc numbers ALL CONSISTENT／block vectors violations 0／"
    "symbols／prereg criteria（docs>=1362=43，GREEN 3／AMBER 0／RED 0，drift no，自检 3/3 PASS）；"
    "红=registered artifacts（perturbations.py 行尾，docs/859 已诊断）／"
    "axis-A identity（anchor 词表缺口，docs/861）／avoidable gaps／strict digests（级联）。"
    "**本轮 4 份新文档均带 gaps_considered: none，未新增 gaps 违规**。"
    "按纪律：已知 4 红待 owner，不因门禁红停实验。"
)

RUNNING = (
    "running: 无（1447-1450 D7 专攻第三轮已收口：r-free 前沿判据 W2，"
    "非平凡 IN 821/误认证 0，零新带零新生命，未改 src／现行判据／世界装置／默认 flag）。"
    + GATE +
    "下一步＝W1 世界升级（前置障碍已解，须新预注册＋新带＋显式重冻）→ "
    "新判据接线为默认关 flag＋契约测试＋默认分支逐位 → E-H7-2 三臂两独立带（R3 优先）。"
)

LOG_ENTRY = """

### 门禁收口补记（D7 第三轮 docs/1447-1450）

上一轮发起的 `run_all_gates.py --strict`（proc_38）已跑完，退出码 1：
**6 绿 4 红，与已知待 owner 的 4 红完全一致，无新增红**。

- 绿：tests／replay **400/400**／doc numbers **ALL CONSISTENT**／
  block vectors violations **0**／symbols／prereg criteria
  （docs>=1362=**43**，GREEN 3／AMBER 0／RED 0，drift no，回归自检 **3/3 PASS**）
- 红：registered artifacts（`perturbations.py` 行尾，docs/859）／
  axis-A identity（anchor 词表缺口，docs/861）／avoidable gaps／strict digests（级联）

**本轮 4 份新文档均带 `gaps_considered: none`，未新增 gaps 违规**。
本轮未重复发起门禁（开工时核验 proc_38 仍在跑）。running 行已清为「无」。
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