"""One-shot state bookkeeping for docs/1507-1508 (active sense, design flaw)."""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "auto-state-agi.md"
LOG = ROOT / ".workbuddy-ai" / "memory" / "2026-11-16.md"

DOCS = (
    "docs_cursor: 1508（**D7 专攻第二十五轮：1507 预注册 + 1508 结果——owner 拒绝结题要求尽力：主动 SENSE 重复观测，判 F5_no_improvement，但根因是设计缺陷（轨迹混杂）非 σ/√n 失效**）。"
    "**授权**：owner 本会话直接消息「不接受，没有达到预期，需要尽力达到预期再说，我们是做科研...任何事情都有可能性」（2026-11-16）。"
    "**自我批评**：1506 多观测只被动用稀疏历史观测就提结题=没尽力；本轮主动 SENSE n 步取平均（σ_eff=σ/√n 错误指数衰减，探 T1 单观测前提之外空间）。"
    "**机制核实**：environment.py 每步含 SENSE 调 _observe() 噪声 Random(seed:eid:step) 每步独立；Action.sense() 已有只扣被动能量。蒙特卡洛验 σ/√n（n16 经验 sd0.0501 vs 理论 0.0500）。"
    "**判词 F5_no_improvement**：保留率≥80% 最优点仍是 n1k0 基线（率 0.02215），高 n 组保留率全掉 0.65–0.79。"
    "**⚠ 但根因是设计缺陷非机制失败**：**SENSE 消耗共享 300 步预算**（n8 吃 63%）⇒ 觅食骤减（5999→1343）⇒ lo_act 学不起来+轨迹发散 ⇒ **率非单调（n2/4 降 0.0085/0.0039、n8/16/32 反升 0.0127/0.0156/0.0220）是轨迹混杂非 σ/√n 失效**。"
    "**三重混杂**：lo_act 学习被抑制/轨迹发散认证机会集不同/n≥8 轨迹损失>σ/√n 收益。**预注册预警了能量墙(F4)但没预警步数预算混杂=设计疏忽**。"
    "**σ/√n 数学成立未被否证，本实验没干净检验它**。"
    "**质量门**：n1k0 对账基线认证 1941/误认证 43（=1501 S3）PASS；n/k 网格 18 组冻结；**10 变异全过**（V1-V7 判词树全分支含 F1 确认分支可达与 F4 能量墙守卫／V8 σ/√n／V9 蒙特卡洛方差收缩／V10 n1k0 退化）；真值只评分。"
    "**★ 修正方向（离线重评分，隔离单变量）**：固定完整觅食轨迹（n1 重放 lo_act 正常学习），每认证机会**主动重采样 n 个独立噪声**（Random(seed:eid:step+j)，不改变行动），均值判据 mean_d+k·σ/√n≤lo_act 评分；**轨迹恒同⇒唯一变量 n⇒σ/√n 干净可测**；"
    "**关键改进：离线重采样不耗行动步⇒轨迹不变⇒lo_act 正常⇒保留率不因 SENSE 掉⇒干净测高保留下降率**（1507 设计缺陷修正，1506 被动稀疏没做到）。"
    "**下一步（须新预注册 docs/1509，不结题）**：离线重评分多观测检验，n∈{1,2,4,8,16,32,64,128}×k∈{0,1,2,3}，目标工程近零率≤1e-4+保留≥80%（这次无步数预算混杂）。"
    "**门禁**：上轮 proc_265 已跑完 **6 绿 4 红 tests PASS GATE_EXIT=1**（4 红全已知待 owner 无新红；prereg criteria docs>=1362=79 含 1505；全程未在门禁期间写 docs/）；本轮写了 1507/1508，收口须再跑门禁且期间不写 docs/。"
    "产物 d7_active_sense_1507.json。前班游标 1506 摘要保留如下："
)

RUNNING = (
    "running: 1507-1508 D7 专攻第二十五轮已收口（**owner 拒绝结题要求尽力，主动 SENSE 重复观测**）。**判 F5_no_improvement，但根因是设计缺陷（轨迹混杂）非 σ/√n 失效**："
    "SENSE 耗共享 300 步预算（n8 吃 63%）⇒ 觅食 5999→1343、lo_act 学不起来、轨迹发散 ⇒ 率非单调（n2/4 降 n8/16/32 反升）是混杂。σ/√n 数学成立（蒙特卡洛验）未被否证。"
    "**n1k0 对账 1501 S3（1941/43）；10 变异全过**。预注册预警能量墙但漏步数预算混杂=设计疏忽，如实自我批评。"
    "**★ 修正方向＝离线重评分（docs/1509）：固定轨迹+主动重采样 n 独立噪声（不耗行动步）⇒ 单变量 n ⇒ σ/√n 干净可测，目标工程近零率≤1e-4+保留≥80%**。"
    "**不结题（owner 要求尽力，机制还没干净检验）**。"
    "**门禁 proc_265 已 6 绿 4 红 tests PASS（无新红）**；本轮写了 1507/1508，收口须再跑门禁且期间不写 docs/。定时任务已停，主会话推进。"
)

LOG_ENTRY = """

---

## D7 专攻第二十五轮（docs/1507-1508）：owner 拒绝结题要求尽力——主动 SENSE 判 F5，但根因是设计缺陷

**授权**：owner 本会话直接消息「不接受，没有达到预期，需要尽力达到预期再说，我们是做科研...任何事情都有可能性」。
**自我批评**：1506 多观测只被动用稀疏历史观测就提结题=没尽力。本轮主动 SENSE n 步取平均（σ/√n 错误指数衰减，探 T1 单观测前提之外空间）。

### 机制核实

environment.py 每步含 SENSE 调 _observe()，噪声 Random(seed:eid:step) 每步独立；Action.sense() 已有只扣被动能量。蒙特卡洛验 σ/√n（n16 经验 sd 0.0501 vs 理论 0.0500）。

### 判词 F5_no_improvement（但根因是设计缺陷）

保留率≥80% 最优点仍是 n1k0 基线（率 0.02215），高 n 组保留率全掉 0.65–0.79。

**k_cons=0 率 vs n**：n1=0.02215／n2=0.00846／n4=0.00388／**n8=0.01270／n16=0.01563／n32=0.02201（反升！）**

### ⚠ 根因调查：SENSE 耗步数预算致轨迹混杂

| n | SENSE 占预算 | 觅食数 |
|---|---|---|
| 1 | 0% | 5999 |
| 2 | 38% | 3263 |
| 4 | 58% | 1598 |
| 8 | **63%** | 1343 |

**三重混杂**：①lo_act 学不起来（觅食少）；②轨迹发散（认证机会集不同）；③n≥8 轨迹损失>σ/√n 收益 ⇒ 率非单调是混杂非 σ/√n 失效。
**预注册预警能量墙(F4)但漏步数预算混杂=设计疏忽。σ/√n 数学成立未被否证，本实验没干净检验它。**

### 质量门

n1k0 对账基线 1941/43（=1501 S3）PASS；n/k 网格 18 组冻结；**10 变异全过**；真值只评分。

### ★ 修正方向（离线重评分，隔离单变量，不结题）

固定完整觅食轨迹（n1 重放 lo_act 正常学习），每认证机会**主动重采样 n 个独立噪声**（Random(seed:eid:step+j)，不改变行动），均值判据 mean_d+k·σ/√n≤lo_act 评分。
**轨迹恒同⇒唯一变量 n⇒σ/√n 干净可测。关键改进：离线重采样不耗行动步⇒轨迹不变⇒lo_act 正常⇒保留率不因 SENSE 掉⇒干净测高保留下降率**（1507 缺陷修正，1506 被动稀疏没做到）。

### 下一步（须新预注册 docs/1509，不结题）

离线重评分多观测检验，n∈{1,2,4,8,16,32,64,128}×k∈{0,1,2,3}，目标工程近零率≤1e-4+保留≥80%（这次无步数预算混杂）。

### 门禁

proc_265 已跑完 **6 绿 4 红 tests PASS GATE_EXIT=1**（4 红全已知待 owner 无新红；prereg criteria docs>=1362=79）。全程未在门禁期间写 docs/。
本轮写了 1507/1508，收口须再跑门禁且期间不写 docs/。

### 硬边界

未删用户文件、未外发、未不可逆破坏、未超出本仓库；未调用 AC922；未装依赖；未结束或修改其他应用进程；n/k 网格事前冻结；真值只评分；设计缺陷如实自我批评；不结题（owner 要求尽力）。
"""


def main():
    text = STATE.read_text(encoding="utf-8")
    lines = text.split("\n")
    i_docs = i_run = None
    for i, ln in enumerate(lines):
        if ln.startswith("docs_cursor:") and i_docs is None:
            i_docs = i
        if ln.startswith("running:") and i_run is None:
            i_run = i
    if i_docs is None or i_run is None:
        print("STATE_LINES_NOT_FOUND")
        return 1
    old = lines[i_docs]
    lines[i_docs] = DOCS + old[len("docs_cursor: "):]
    lines[i_run] = RUNNING
    STATE.write_text("\n".join(lines), encoding="utf-8")
    print("docs_cursor -> 1508 at line", i_docs + 1)
    print("running updated at line", i_run + 1)
    before = LOG.stat().st_size if LOG.exists() else 0
    with LOG.open("a", encoding="utf-8") as f:
        f.write(LOG_ENTRY)
    print("day log appended", before, "->", LOG.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())