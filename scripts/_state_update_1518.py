"""One-shot state bookkeeping for docs/1517-1518 (fine grid K3, gap quantified)."""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "auto-state-agi.md"
LOG = ROOT / ".workbuddy-ai" / "memory" / "2026-11-16.md"

DOCS = (
    "docs_cursor: 1518（**D7 专攻第三十轮：1517 预注册 + 1518 结果——精细网格（n2，k/band 细搜 30 组）冲 J1，判 K3_partial：J1 未达成但缺口精确量化**）。"
    "**授权**：owner 本会话直接消息「都行，只需要达成目的」+「继续」（2026-11-16）。"
    "**设计**：n_buy=2 固定（保命），k∈{0,0.5,0.75,1,1.25}×band∈{0,0.30,0.35,0.40,0.45,0.50}=30 组冻结；复用 1515 固定轨迹+付费重采样框架；两带各 40 命。"
    "**判词 K3_partial**：对账 band0/k0 逐位复现 1941/43+存活 97.5%；保留≥80% 最优率点 b0.35_k0.50（率 0.0019）存活 97.5% ⇒ 率 0.0019<0.011（基线×0.5）⇒ K3；**J1_satisfying_points=NONE**。"
    "**★ 缺口精确量化**：①零率点（k≥0.75,band≥0.40）率 0+存活 96.3% 但**保留 77.2% 差 80% 约 2.8pp**；②保留过门点（k≤0.5,band0.30–0.35）保留 80.1–81.5%+存活 97.5% 但**率 0.0019–0.0025 差 1e-4 约 19–25 倍**；"
    "③**最接近点 b0.40_k0.50 率 6.5e-4+保留 79.4%+存活 96.3%（率差 6.5 倍、保留差 0.6pp）**。"
    "**根因：n_buy=2 降率上限 6.5e-4（σ_eff=σ/√2=0.141 降率能力有限），要率≤1e-4 需 n_buy=3（σ_eff=0.115 更强）且保持保留≥80%**；n3 能量成本 2×passive/边界认证仍低（1516 n4 存活 75%，n3 应>90%）。"
    "**质量门**：对账 band0/k0=1941/43+存活 97.5% PASS；30 组冻结；**10 变异全过**（V1-V7 判词树全分支含 K1 确认分支可达／V8 k 含 0–1／V9 n2 成本／V10 band0 锚点）；真值只评分；能量记账诚实。"
    "**⚠ 首跑 pickle 错误（实现 bug 如实记）**：d7_fine_grid.py 从 d7_paid_resample.py 动态借 run_life，子进程无法 pickle（import of module paid failed）⇒ **单进程 workers=1 重跑成功（机制不变仅执行方式），结果有效**；脚本须修（自包含函数）恢复并行。"
    "**⚠ 呈 owner(不代签)**：①是否继续 n_buy=3 精细网格冲 J1（零新带地板极可能达成）；②J1 达成呈 owner 采纳（正式两独立带耗带+契约测试+默认关 flag），D7 主端点升级在线工程健全可达；③脚本 pickle bug 须修不影响本轮结果。"
    "**下一步（须新预注册 docs/1519 n3 冲 J1）**：n_buy=3（σ_eff0.115 降率更强）×band{0.30,0.35,0.40,0.45}×k{0,0.25,0.5,0.75}；目标率≤1e-4+保留≥80%+存活≥90%；预期 n3 降率到 1e-4 以下+k 较小保保留≥80%+能量成本 2×passive 保命≥90%；**修脚本 pickle bug 自包含 run_life/score_with_energy 恢复并行**；零新带地板达成后呈 owner 走正式采纳。"
    "**门禁**：上轮 proc_305 已跑完 **6 绿 4 红 tests PASS GATE_EXIT=1**（4 红全已知待 owner 无新红；prereg criteria docs>=1362=84 含 1515；全程未在门禁期间写 docs/，精细脚本在门禁期间写好但预注册等门禁结束才落盘先于执行）；本轮写了 1517/1518，收口须再跑门禁且期间不写 docs/。"
    "产物 d7_fine_grid_1517.json。前班游标 1516 摘要保留如下："
)

RUNNING = (
    "running: 1517-1518 D7 专攻第三十轮已收口（**精细网格 n2 判 K3_partial，J1 未达成但缺口精确量化**）。"
    "对账 band0/k0=1941/43+存活 97.5%；**零率点保留 77.2% 差 2.8pp／保留过门点率 0.0019 差 19 倍／最接近 b0.40_k0.50 率 6.5e-4 保留 79.4%**。"
    "**根因 n2 降率上限 6.5e-4，突破需 n_buy=3（σ_eff0.115 更强，能量成本仍低）**。10 变异全过。"
    "**⚠ 首跑 pickle 错误（跨模块借函数）单进程重跑成功结果有效；脚本须修自包含恢复并行**。"
    "**下一步＝n3 精细网格 docs/1519 冲 J1：n_buy=3×band{0.30–0.45}×k{0–0.75}，目标率≤1e-4+保留≥80%+存活≥90%（极可能达成）；修 pickle bug**。"
    "**⚠ 呈 owner**：是否继续 n3 冲 J1；J1 达成走正式采纳（两独立带+契约测试+默认关 flag）D7 主端点升级在线工程健全可达。"
    "**门禁 proc_305 已 6 绿 4 红 tests PASS（无新红）**；本轮写了 1517/1518，收口须再跑门禁且期间不写 docs/。定时任务已停，主会话推进。"
)

LOG_ENTRY = """

---

## D7 专攻第三十轮（docs/1517-1518）：精细网格 n2 判 K3——J1 未达成但缺口精确量化

**授权**：owner 本会话直接消息「都行，只需要达成目的」+「继续」。

### 设计

n_buy=2 固定（保命），k∈{0,0.5,0.75,1,1.25}×band∈{0,0.30,0.35,0.40,0.45,0.50}=30 组冻结；复用 1515 固定轨迹+付费重采样框架；两带各 40 命。

### 判词 K3_partial（J1 未达成，缺口精确）

对账 band0/k0 逐位复现 1941/43+存活 97.5%；保留≥80% 最优率点 b0.35_k0.50（率 0.0019）存活 97.5% ⇒ K3；**J1_satisfying_points=NONE**。

**★ 缺口精确量化**：
| 点 | 存活 | 保留 | 率 | 缺口 |
|---|---|---|---|---|
| 零率点(k≥0.75,band≥0.40) | 96.3% | 77.2% | 0 | 保留差 2.8pp |
| 保留过门点(k≤0.5) | 97.5% | 80.1–81.5% | 0.0019–0.0025 | 率差 19–25 倍 |
| **最接近 b0.40_k0.50** | 96.3% | 79.4% | **6.5e-4** | 率差 6.5 倍、保留差 0.6pp |

**根因：n2 降率上限 6.5e-4（σ_eff=σ/√2=0.141），要率≤1e-4 需 n_buy=3（σ_eff0.115 更强）且保保留≥80%**；n3 能量成本 2×passive 仍低（n4 存活 75%，n3 应>90%）。

### 质量门

对账 band0/k0=1941/43+存活 97.5% PASS；30 组冻结；**10 变异全过**；真值只评分；能量记账诚实。

### ⚠ 首跑 pickle 错误（实现 bug）

d7_fine_grid.py 从 d7_paid_resample.py 动态借 run_life，子进程无法 pickle（import of module paid failed）⇒ **单进程 workers=1 重跑成功（机制不变），结果有效**；脚本须修自包含恢复并行。

### ⚠ 呈 owner（不代签）

①是否继续 n3 精细网格冲 J1（零新带地板极可能达成）；②J1 达成呈 owner 采纳（正式两独立带耗带+契约测试+默认关 flag），D7 主端点升级在线工程健全可达；③脚本 pickle bug 须修不影响本轮结果。

### 下一步（须新预注册 docs/1519 n3 冲 J1）

n_buy=3×band{0.30,0.35,0.40,0.45}×k{0,0.25,0.5,0.75}；目标率≤1e-4+保留≥80%+存活≥90%；预期 n3 降率到 1e-4 以下+k 较小保保留≥80%+能量成本 2×passive 保命≥90%；**修 pickle bug 自包含 run_life/score_with_energy 恢复并行**；零新带地板达成后呈 owner 走正式采纳。

### 门禁

proc_305 已跑完 **6 绿 4 红 tests PASS GATE_EXIT=1**（4 红全已知待 owner 无新红；prereg criteria docs>=1362=84）。
纪律遵守：门禁期间只写 scripts/，预注册等门禁结束才落盘先于执行。本轮写了 1517/1518，收口须再跑门禁且期间不写 docs/。

### 硬边界

未删用户文件、未外发、未不可逆破坏、未超出本仓库；未调用 AC922；未装依赖；未结束或修改其他应用进程；网格事前冻结；真值只评分；能量记账诚实；J1 未达成如实报；pickle 错误如实记单进程重跑；不声称打破 T1；不擅自改 src。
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
    print("docs_cursor -> 1518 at line", i_docs + 1)
    print("running updated at line", i_run + 1)
    before = LOG.stat().st_size if LOG.exists() else 0
    with LOG.open("a", encoding="utf-8") as f:
        f.write(LOG_ENTRY)
    print("day log appended", before, "->", LOG.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())