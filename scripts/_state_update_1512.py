"""One-shot state bookkeeping for docs/1511-1512 (online adaptive H6 recon bug)."""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "auto-state-agi.md"
LOG = ROOT / ".workbuddy-ai" / "memory" / "2026-11-16.md"

DOCS = (
    "docs_cursor: 1512（**D7 专攻第二十七轮：1511 预注册 + 1512 结果——在线自适应多观测（风险触发序贯 SENSE）部署 G1，判 H6_replay_fail（对账基线设计错误非机制失败）**）。"
    "**授权**：owner 本会话直接消息「继续」（2026-11-16，部署 G1 在线落地）。"
    "**设计**：风险触发序贯 SENSE——单观测先判，仅 |d_obs−lo_act|≤trig_band 的高风险边界认证追加 SENSE（序贯停 mean±k·σ/√n 置信即停或达 max_extra）；大部分认证 1 观测⇒SENSE 步少⇒不撞 1507 步数墙；"
    "trig_band∈{0,0.2,0.4,0.6}×max_extra∈{2,4,8,16}×k_cons=2.0 冻结；REST 回能无效已排除（rest_gain=0.0 world_families.py:123）；两带各 40 命。"
    "**判词 H6_replay_fail**：band0 基线复现认证 518/误认证 0（×4 臂=2072）而非预期 1941/43。"
    "**⚠ 根因=对账基线设计错误非机制失败**：band0 用 k_cons=2.0 判据 d_obs+0.4≤lo_act 复现的是 **K2.0_upper（518/0，=1505 穷举 n1_k2）**而非 K0（1941/43）；对账锚点须 k_cons=0 才匹配 K0；预注册疏忽（对账条件须与被对账对象一致，1493 同类教训）。"
    "**★ 但数据示在线多观测有效（独立于对账错误）**：多臂零误认证（b0.4_m4=1043 认证 0 误认证存活 74=92.5%／b0.2_m8／b0.6_m8 等）；**存活 66–76（82.5%–95%）风险触发 SENSE 不撞能量墙**；SENSE 步/命 62–140（远低于 1507 盲目 SENSE 189 步/命吃 63% 预算）；"
    "**⚠ 但 k_cons=2 太严⇒保留率偏低 0.25–0.50（把太多真可达弃权）**。"
    "**质量门**：对账 FAIL⇒H6；网格 16 组冻结；**10 变异全过**（V1-V7 判词树全分支含 H1 确认分支可达与 H4 能量墙守卫／V8 band0 不触发／V9 序贯停／V10 REST=0）；真值只评分。"
    "**下一步（须新预注册 docs/1513 修正版，不结题）**：①修正对账锚点 band0/k_cons=0 复现 K0（1941/43）；②降 k_cons 网格∈{0,1,2} 提保留率；③保留 trig_band/max_extra 网格；④目标在线零误认证(或≤1e-4)+保留≥80%+存活≥90%；"
    "**关键预期：k_cons=0 时安全认证（d_obs 远低于 lo_act）单观测判 IN 保保留，只边界认证触发多观测降率⇒保留与健全兼得（1511 k2 一刀切太严的修正）**。"
    "**门禁**：上轮 proc_283 已跑完 **6 绿 4 红 tests PASS GATE_EXIT=1**（4 红全已知待 owner 无新红；prereg criteria docs>=1362=81 含 1509；全程未在门禁期间写 docs/，在线脚本在门禁期间写好但预注册等门禁结束才落盘先于执行）；本轮写了 1511/1512，收口须再跑门禁且期间不写 docs/。"
    "产物 d7_online_adaptive_1511.json。前班游标 1510 摘要保留如下："
)

RUNNING = (
    "running: 1511-1512 D7 专攻第二十七轮已收口（**owner「继续」部署 G1 在线落地——在线自适应多观测判 H6 对账基线设计错误非机制失败**）。"
    "band0 用 k_cons=2 复现 K2.0_upper（518/0）而非 K0（1941/43）⇒对账锚点设错（须 k0）。"
    "**★ 但数据示在线多观测有效**：多臂零误认证（b0.4_m4=1043/0 存活 92.5%）、存活 82–95%（风险触发 SENSE 不撞能量墙）、SENSE 62–140 步/命（不撞 1507 步数墙）；但 k2 太严保留率 0.25–0.50。"
    "**10 变异全过**；REST 回能无效已排除（rest_gain=0）。"
    "**下一步＝修正版 docs/1513：对账锚点 band0/k0 复现 K0 + k_cons 网格{0,1,2} 提保留 + trig_band/max_extra 网格；目标在线零误认证+保留≥80%+存活≥90%（k0 安全认证单观测保保留、边界认证多观测降率）**。"
    "**门禁 proc_283 已 6 绿 4 红 tests PASS（无新红）**；本轮写了 1511/1512，收口须再跑门禁且期间不写 docs/。定时任务已停，主会话推进。"
)

LOG_ENTRY = """

---

## D7 专攻第二十七轮（docs/1511-1512）：在线自适应多观测判 H6（对账基线设计错误），但数据示机制有效

**授权**：owner 本会话直接消息「继续」（部署 G1 在线落地）。

### 设计

风险触发序贯 SENSE：单观测先判，仅 |d_obs−lo_act|≤trig_band 的高风险边界认证追加 SENSE（序贯停 mean±k·σ/√n 置信即停或达 max_extra）；大部分认证 1 观测⇒SENSE 步少⇒不撞 1507 步数墙。
trig_band∈{0,0.2,0.4,0.6}×max_extra∈{2,4,8,16}×k_cons=2.0 冻结；REST 回能无效已排除（rest_gain=0.0）；两带各 40 命。

### 判词 H6_replay_fail（对账基线设计错误非机制失败）

band0 基线复现认证 518/误认证 0（×4 臂=2072）而非预期 1941/43。
**根因**：band0 用 k_cons=2.0 判据 d_obs+0.4≤lo_act 复现 **K2.0_upper（518/0，=1505 n1_k2）**而非 K0；对账锚点须 k_cons=0 才匹配 K0。**预注册疏忽（对账条件须与被对账对象一致，1493 同类教训），如实自我批评。**

### ★ 但数据示在线多观测有效（独立于对账错误）

| 臂 | 存活 | 认证 | 误认证 | 保留率 | SENSE步/命 |
|---|---|---|---|---|---|
| b0.4_m4 | 74(92.5%) | 1043 | **0** | 0.5034 | 115.7 |
| b0.2_m8 | 72 | 670 | 0 | 0.3234 | 100.8 |
| b0.6_m8 | 68 | 872 | 0 | 0.4208 | 136.6 |

- **多臂零误认证**⇒在线多观测压住噪声；
- **存活 82–95%**⇒风险触发 SENSE 不撞能量墙（对比 1507 盲目 SENSE 致死）；
- **SENSE 62–140 步/命**⇒远低于 1507 步数墙（189 步/命吃 63%）；
- **⚠ k_cons=2 太严⇒保留率 0.25–0.50（太多真可达被弃权）**。

### 质量门

对账 FAIL⇒H6；网格 16 组冻结；**10 变异全过**；真值只评分。

### 下一步（须新预注册 docs/1513 修正版，不结题）

①修正对账锚点 band0/k_cons=0 复现 K0（1941/43）；②降 k_cons 网格∈{0,1,2} 提保留率；③保留 trig_band/max_extra 网格；④目标在线零误认证(或≤1e-4)+保留≥80%+存活≥90%。
**关键预期：k_cons=0 时安全认证（d_obs 远低于 lo_act）单观测判 IN 保保留，只边界认证触发多观测降率⇒保留与健全兼得（1511 k2 一刀切太严的修正）。**

### 门禁

proc_283 已跑完 **6 绿 4 红 tests PASS GATE_EXIT=1**（4 红全已知待 owner 无新红；prereg criteria docs>=1362=81）。
纪律遵守：门禁期间只写 scripts/，预注册等门禁结束才落盘先于执行。本轮写了 1511/1512，收口须再跑门禁且期间不写 docs/。

### 硬边界

未删用户文件、未外发、未不可逆破坏、未超出本仓库；未调用 AC922；未装依赖；未结束或修改其他应用进程；网格事前冻结；真值只评分；对账设计疏忽如实自我批评；REST 回能无效已排除；不结题。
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
    print("docs_cursor -> 1512 at line", i_docs + 1)
    print("running updated at line", i_run + 1)
    before = LOG.stat().st_size if LOG.exists() else 0
    with LOG.open("a", encoding="utf-8") as f:
        f.write(LOG_ENTRY)
    print("day log appended", before, "->", LOG.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())