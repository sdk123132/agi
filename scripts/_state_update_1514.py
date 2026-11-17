"""One-shot state bookkeeping for docs/1513-1514 (online adaptive v2 I4)."""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "auto-state-agi.md"
LOG = ROOT / ".workbuddy-ai" / "memory" / "2026-11-16.md"

DOCS = (
    "docs_cursor: 1514（**D7 专攻第二十八轮：1513 预注册 + 1514 结果——修正版在线自适应多观测（k 网格含 0+对账锚点修正），判 I4_energy_wall：进展真实但在线工程近零未达成**）。"
    "**授权**：owner 本会话直接消息「继续」（2026-11-16）。"
    "**修正 1512 两处**：①对账锚点 band0/k_cons=0 复现 K0；②k_cons 网格{0,1,2}（k0 安全认证单观测保保留、边界认证多观测降率）；trig_band{0,0.2,0.4,0.6}×max_extra{2,4,8,16}×k{0,1,2}=48 组冻结；两带各 40 命。"
    "**判词 I4_energy_wall**：**对账修正成功（band0/k0 逐位复现 1941/43）**；**k0 保留率提到 89%（b0.2_m4_k0=0.8908，1511 k2 只 0.25–0.50）**；**率从 0.0222 降到 0.0058（降 74%）**；存活 86–90%；"
    "**但在线无臂同时达率≤1e-4+保留≥80%+存活≥90%**——高保留臂（k0 保留 84–89%）率不够低（0.0058–0.0147）且存活 86.25% 略低于 90% 门；零率臂（k2）保留全<0.72 ⇒ 保留≥80% 最优率点 b0.2_m4_k0 存活 0.8625<0.90 ⇒ I4。"
    "**★ 根因两发现（诚实）**：①**在线 k0 率没像离线降到零**（离线 1510 n16 率 0，在线 k0 率 0.0058–0.0147）——在线 SENSE 仍改变轨迹（meals 5058→4268 随 trig_band 升）+风险触发只 SENSE 边界认证（安全认证单观测仍受噪声）+在线不能理想重采样 n 次 ⇒ **离线 G1 是理想上界在线有真实损耗**；"
    "②**k0 率随 max_extra 非单调**（b0.2 m2=0.0058→m16=0.011）——max_extra 大 SENSE 步多轨迹改变更多 ⇒ **轨迹混杂残余未消除**（同 1507/1508 诊断，风险触发减 SENSE 总量不撞墙但没消除 SENSE 改变轨迹根本混杂）。"
    "**质量门**：对账 band0/k0=1941/43 PASS（修正成功）；48 组冻结；**10 变异全过**（V1-V7 判词树全分支含 I1 确认分支可达与 I4 能量墙守卫／V8 k0band0=K0／V9 k0 安全单观测／V10 序贯停）；真值只评分；I1 达成 NONE。"
    "**⚠ 呈 owner 决策(不代签)**：①是否继续追在线工程近零（下一步消除 SENSE 轨迹混杂+精准触发）；②或接受当前在线最优工作点 b0.2_m4_k0（率 0.0058 降 74%+保留 89%+存活 86%）作「在线相对保守界」（非工程近零但实质改进）；③不擅自结题（owner 要求尽力在线工程近零未达）。"
    "**下一步（须新预注册 docs/1515，不结题）**：消除在线 SENSE 轨迹混杂+精准触发——方向①SENSE 不占觅食步（须改 src 世界装置须 owner 授权）／方向②离线评分在线轨迹（不改 src 但「离线评分」是否算在线须 owner 界定）／方向③精准触发（只对 d_obs 接近 lo_act 且 lo_act 接近真值上界的真正高风险认证）；目标在线率≤1e-4+保留≥80%+存活≥90%。"
    "**⚠ 关键决策点**：方向①须改 src（SENSE 步数预算）属世界装置变更须 owner 明确授权；方向②不改 src 但在线界定须 owner 定；**代理不擅自改 src 呈 owner 定方向**。"
    "**门禁**：上轮 proc_290 已跑完 **6 绿 4 红 tests PASS GATE_EXIT=1**（4 红全已知待 owner 无新红；prereg criteria docs>=1362=82 含 1511；全程未在门禁期间写 docs/，修正脚本在门禁期间写好但预注册等门禁结束才落盘先于执行）；本轮写了 1513/1514，收口须再跑门禁且期间不写 docs/。"
    "产物 d7_online_adaptive_v2_1513.json。前班游标 1512 摘要保留如下："
)

RUNNING = (
    "running: 1513-1514 D7 专攻第二十八轮已收口（**修正版在线自适应多观测判 I4_energy_wall：进展真实但在线工程近零未达成**）。"
    "**对账修正成功（band0/k0=1941/43）；k0 保留率提到 89%（1511 k2 只 0.25–0.50）；率从 0.0222 降到 0.0058（降 74%）；存活 86–90%**。"
    "**但在线无臂同时达率≤1e-4+保留≥80%+存活≥90%**（高保留臂率不够低、零率臂保留<0.72）⇒ I4。"
    "**★ 根因**：在线 SENSE 仍改变轨迹（残余混杂）+风险触发只覆盖边界认证 ⇒ 在线率非零（离线 G1 n16 是 0，在线有真实损耗）；k0 率随 max_extra 非单调=轨迹混杂残余未消除。"
    "**10 变异全过**；48 组冻结。"
    "**⚠ 呈 owner 决策**：①继续追在线工程近零（消除 SENSE 轨迹混杂+精准触发）；②或接受在线最优工作点 b0.2_m4_k0（率 0.0058+保留 89%+存活 86%）作在线相对保守界；③不擅自结题。"
    "**下一步＝docs/1515 消除 SENSE 轨迹混杂：方向①SENSE 不占觅食步（须改 src 须 owner 授权）／②离线评分在线轨迹（不改 src 但在线界定须 owner 定）／③精准触发；代理不擅自改 src 呈 owner 定方向**。"
    "**门禁 proc_290 已 6 绿 4 红 tests PASS（无新红）**；本轮写了 1513/1514，收口须再跑门禁且期间不写 docs/。定时任务已停，主会话推进。"
)

LOG_ENTRY = """

---

## D7 专攻第二十八轮（docs/1513-1514）：修正版在线自适应判 I4——进展真实但在线工程近零未达成

**授权**：owner 本会话直接消息「继续」。

### 修正 1512 两处

①对账锚点 band0/k_cons=0 复现 K0；②k_cons 网格{0,1,2}（k0 安全认证单观测保保留、边界认证多观测降率）。trig_band×max_extra×k=48 组冻结；两带各 40 命。

### 判词 I4_energy_wall（进展真实，差距明确）

**对账修正成功（band0/k0 逐位复现 1941/43）；k0 保留率提到 89%（b0.2_m4_k0=0.8908）；率从 0.0222 降到 0.0058（降 74%）；存活 86–90%。**
**但在线无臂同时达率≤1e-4+保留≥80%+存活≥90%**：高保留臂（k0）率 0.0058–0.0147 不够低且存活 86.25%<90%；零率臂（k2）保留全<0.72 ⇒ I4。

### ★ 根因两发现（诚实）

1. **在线 k0 率没像离线降到零**（离线 1510 n16 率 0，在线 k0 率 0.0058–0.0147）：在线 SENSE 仍改变轨迹（meals 5058→4268）+风险触发只 SENSE 边界认证（安全认证单观测仍受噪声）+在线不能理想重采样 n 次 ⇒ **离线 G1 是理想上界在线有真实损耗**。
2. **k0 率随 max_extra 非单调**（b0.2 m2=0.0058→m16=0.011）：max_extra 大 SENSE 步多轨迹改变更多 ⇒ **轨迹混杂残余未消除**（风险触发减 SENSE 总量不撞墙但没消除 SENSE 改变轨迹根本混杂）。

### 质量门

对账 band0/k0=1941/43 PASS；48 组冻结；**10 变异全过**；真值只评分；I1 达成 NONE。

### ⚠ 呈 owner 决策（不代签）

①继续追在线工程近零（消除 SENSE 轨迹混杂+精准触发）；②或接受在线最优工作点 b0.2_m4_k0（率 0.0058 降 74%+保留 89%+存活 86%）作「在线相对保守界」（非工程近零但实质改进）；③不擅自结题（owner 要求尽力）。

### 下一步（须新预注册 docs/1515，不结题）

消除在线 SENSE 轨迹混杂+精准触发：
- 方向①SENSE 不占觅食步（**须改 src 世界装置须 owner 授权**）；
- 方向②离线评分在线轨迹（不改 src 但「离线评分」是否算在线须 owner 界定）；
- 方向③精准触发（只对 d_obs 接近 lo_act 且 lo_act 接近真值上界的真正高风险认证）。
目标在线率≤1e-4+保留≥80%+存活≥90%。**代理不擅自改 src，呈 owner 定方向。**

### 门禁

proc_290 已跑完 **6 绿 4 红 tests PASS GATE_EXIT=1**（4 红全已知待 owner 无新红；prereg criteria docs>=1362=82）。
纪律遵守：门禁期间只写 scripts/，预注册等门禁结束才落盘先于执行。本轮写了 1513/1514，收口须再跑门禁且期间不写 docs/。

### 硬边界

未删用户文件、未外发、未不可逆破坏、未超出本仓库；未调用 AC922；未装依赖；未结束或修改其他应用进程；网格事前冻结；真值只评分；在线工程近零未达成如实报；轨迹混杂残余如实标注；不擅自改 src；不结题。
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
    print("docs_cursor -> 1514 at line", i_docs + 1)
    print("running updated at line", i_run + 1)
    before = LOG.stat().st_size if LOG.exists() else 0
    with LOG.open("a", encoding="utf-8") as f:
        f.write(LOG_ENTRY)
    print("day log appended", before, "->", LOG.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())