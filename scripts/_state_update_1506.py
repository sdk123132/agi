"""One-shot state bookkeeping for docs/1505-1506 (cert sweep, owner option 2)."""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "auto-state-agi.md"
LOG = ROOT / ".workbuddy-ai" / "memory" / "2026-11-16.md"

DOCS = (
    "docs_cursor: 1506（**D7 专攻第二十四轮：1505 预注册 + 1506 结果——owner option 2「穷举硬破解否则找更好替代」：18 判据穷举+多观测平均，判 E1_hard_break_INVESTIGATE（调查确证假警报）+ 实质成果 Krel_0.25 更优替代**）。"
    "**授权**：owner 本会话直接消息「2，去穷举，给我硬破解了。要不然找个更好的给替代了」（2026-11-16）。"
    "**诚实前提**：T1 定理单观测零误认证+非零保留不可达 ⇒ 硬破解诚实定义=找 Pareto 最优+检验多观测平均 σ/√n 替代，非刷到零。"
    "**设计**：option A 支撑先验装置(=1501 S3)，18 判据网格事前冻结(K0/Krel×5/K_upper×8/Kmean×3/Kmin)，认证不反馈行动⇒轨迹恒同重放一次给所有判据评分(1460 框架)；两带各 40 命；K0 对账 1501 S3。"
    "**判词 E1_hard_break_INVESTIGATE**（T1 守卫触发：9 判据零率+非零保留）⇒ **强制调查确证：9 个零率判据保留率全<0.30(最高 0.267 最低 0.054)=1461 低保留弃权刷分陷阱，非硬破解，T1 未破**。"
    "**★ 真正成果（80% 保留工作点）**：**Krel_0.25(d_obs×1.25≤lo) 率 0.00901 vs K0 0.02215 相对降 59.3%，保留率 80.0% ⇒ 实质达 E2_better_found(降幅≥20%)，是 owner 要的「更好的替代」**；"
    "K0.5_upper 降 49.7%(保留 83.2%)、Krel_0.10 降 35.5%(保留 90.2%)；Pareto 前沿 K0→Krel_0.10→Krel_0.25→Krel_0.50→Krel_0.75→Krel_1.00→K0.5_upper→K1.0_upper→K1.5_upper→K2.0_upper。"
    "**跨装置一致**：1461 旧装置 Krel 降率 77% 保留 82%，本装置支撑先验降 59.3% 保留 80%（lo_act 更高收益略小但仍显著）⇒ Krel 稳健更优替代。"
    "**⚠ 多观测平均诚实负结果**：Kmean_k2.0 保留率仅 0.2365 ⇒ σ/√n 替代在本装置历史观测密度下不足以高保留零率（历史命中稀疏 n 小）；方向正确但数据密度不够，若增观测密度有潜力须另预注册。"
    "**⚠ 判词为何仍 E1 非 E2**：判词树序 E1 优先于 E2(T1 守卫必须先调查)，调查确证假警报但判词树冻结不改 ⇒ 如实记 E1+调查结论，实质成果(E2 级 Krel)另呈；**不擅自改判词迁就结果(改判词即 p-hacking)**。"
    "**质量门**：**K0 对账 1501 S3 逐位复现(认证 1941=1941/误认证 43=43)PASS**；18 判据网格冻结 Pareto 全披露；T1 守卫 E1 触发并调查；**11 变异全过**(V1-V6 判词树全分支含 E1 守卫与 E2 确认分支可达／V7 K0 信念／V8 Krel 更严／V9 三角归一化／V10 Pareto 支配／V11 网格规模)；轨迹恒同 apples-to-apples；分母 1941 非零。"
    "**⚠ 呈 owner 最终决策(不代签)**：①**采纳 Krel_0.25 作 D7 认证判据**？须走采纳流程(更多独立带+默认关 flag+契约测试+默认分支逐位)，代理不擅自采纳；"
    "②**D7 主端点按 T1 重审**：硬破解不存在+误认证全噪声(1504) ⇒ 建议主端点=「学习健全性(R=0)+噪声归因明确+Krel 相对保守界(保留 80% 降率 59%)」=可证明地理解自身的可达目标；"
    "③**D7 可结题**：穷举已尽(18 判据+多观测)，答案完整(R3+T1+归因+Krel 替代)，证据链闭合。"
    "**下一步(须 owner 决策，代理不启动新机制实验)**：owner 三选一——采纳 Krel_0.25+结题 D7／增观测密度重测多观测平均(新预注册)／直接结题(接受硬破解不存在 Krel 是最优替代作终局答案)。"
    "**门禁**：上轮 proc_257 已跑完 **6 绿 4 红 tests PASS GATE_EXIT=1**(4 红全已知待 owner 无新红；prereg criteria docs>=1362=78 含 1503；全程未在门禁期间写 docs/，穷举脚本在门禁期间写好但预注册等门禁结束才落盘先于执行)；本轮写了 1505/1506，收口须再跑门禁且期间不写 docs/。"
    "产物 d7_cert_sweep_1505.json。前班游标 1504 摘要保留如下："
)

RUNNING = (
    "running: 1505-1506 D7 专攻第二十四轮已收口（**owner option 2 穷举/替代授权兑现**）。**判 E1_hard_break_INVESTIGATE（调查确证假警报）**："
    "18 判据穷举，9 个零率判据保留率全<0.30(0.054–0.267)=1461 低保留弃权刷分陷阱，**非硬破解 T1 未破**。"
    "**★ 真正成果：80% 保留工作点 Krel_0.25 率 0.00901 vs K0 0.02215 降 59.3%（实质 E2 级更优替代，跨装置与 1461 一致）**；多观测平均 Kmean 高保留下未零率（历史观测稀疏，诚实负结果）。"
    "**K0 对账 1501 S3 逐位复现(1941/43)；11 变异全过**；判词树冻结 E1 优先未擅自改 E2。"
    "**⚠ 呈 owner 三选一(不代签)**：采纳 Krel_0.25+结题 D7（须走采纳流程）／增观测密度重测多观测平均（新预注册）／直接结题（硬破解不存在 Krel 是最优替代作终局答案）。"
    "**D7 主端点建议按 T1 重审=学习健全性(R=0)+噪声归因+Krel 相对保守界**。"
    "**下一步＝须 owner 决策，代理不启动新机制实验（穷举已尽）**。"
    "**门禁 proc_257 已 6 绿 4 红 tests PASS(无新红)**；本轮写了 1505/1506，收口须再跑门禁且期间不写 docs/。定时任务已停，主会话推进。"
)

LOG_ENTRY = """

---

## D7 专攻第二十四轮（docs/1505-1506）：owner option 2 穷举/替代——硬破解不存在，Krel_0.25 是真正更优替代

**授权**：owner 本会话直接消息「2，去穷举，给我硬破解了。要不然找个更好的给替代了」。
**诚实前提**：T1 定理单观测零误认证+非零保留不可达 ⇒ 硬破解=找 Pareto 最优+检验多观测平均 σ/√n，非刷到零。

### 设计

option A 支撑先验装置(=1501 S3)，**18 判据网格事前冻结**（K0/Krel×5/K_upper×8/Kmean×3/Kmin），认证不反馈行动⇒轨迹恒同重放一次给所有判据评分（1460 框架）；两带各 40 命；K0 对账 1501 S3。

### 判词 E1_hard_break_INVESTIGATE（T1 守卫触发→调查确证假警报）

9 个判据零率+非零保留 ⇒ E1 强制调查。**调查确证：9 个零率判据保留率全<0.30（最高 0.267 最低 0.054）= 1461 低保留弃权刷分陷阱，非硬破解，T1 未破。**

### ★ 真正成果（80% 保留工作点）

| 判据 | 率 | 保留率 | 相对 K0 降幅 |
|---|---|---|---|
| **Krel_0.25** | **0.00901** | **0.8001** | **59.3%** |
| K0.5_upper | 0.01115 | 0.8315 | 49.7% |
| Krel_0.10 | 0.01428 | 0.9021 | 35.5% |
| K0_point | 0.02215 | 1.0000 | 0% |

**Krel_0.25 保留 80% 认证能力降率 59.3%（远超 E2 的 20% 阈值）⇒ 实质 E2_better_found，是 owner 要的「更好的替代」。**
跨装置一致：1461 旧装置 Krel 降 77% 保留 82%，本装置降 59.3% 保留 80%（lo_act 更高收益略小仍显著）。

### ⚠ 多观测平均诚实负结果

Kmean_k2.0 保留率仅 0.2365 ⇒ σ/√n 替代在本装置历史观测密度下不足以高保留零率（历史命中稀疏 n 小）。方向正确但数据密度不够，增观测密度有潜力须另预注册。

### ⚠ 判词为何仍 E1 非 E2

判词树序 E1 优先于 E2（T1 守卫必须先调查），调查确证假警报但判词树冻结不改 ⇒ 如实记 E1+调查结论，实质成果（E2 级 Krel）另呈。**不擅自改判词迁就结果（改判词即 p-hacking）。**

### 质量门

K0 对账 1501 S3 逐位复现（1941/43）PASS；18 判据网格冻结 Pareto 全披露；T1 守卫 E1 触发并调查；**11 变异全过**；轨迹恒同 apples-to-apples；分母 1941 非零。

### ⚠ 呈 owner 最终决策（不代签）

1. **采纳 Krel_0.25 作 D7 认证判据**？须走采纳流程（更多独立带+默认关 flag+契约测试+默认分支逐位），代理不擅自采纳；
2. **D7 主端点按 T1 重审**：硬破解不存在+误认证全噪声（1504）⇒ 建议主端点=「学习健全性(R=0)+噪声归因明确+Krel 相对保守界(保留 80% 降率 59%)」=可证明地理解自身的可达目标；
3. **D7 可结题**：穷举已尽（18 判据+多观测），答案完整（R3+T1+归因+Krel 替代），证据链闭合。

### 下一步（须 owner 决策，代理不启动新机制实验）

owner 三选一：**采纳 Krel_0.25+结题 D7**／**增观测密度重测多观测平均**（新预注册）／**直接结题**（硬破解不存在 Krel 是最优替代作终局答案）。

### 门禁

proc_257 已跑完 **6 绿 4 红 tests PASS GATE_EXIT=1**（4 红全已知待 owner 无新红；prereg criteria docs>=1362=78）。
纪律遵守：门禁期间只写 scripts/，预注册等门禁结束才落盘先于执行。本轮写了 1505/1506，收口须再跑门禁且期间不写 docs/。

### 硬边界

未删用户文件、未外发、未不可逆破坏、未超出本仓库；未调用 AC922；未装依赖；未结束或修改其他应用进程；判据网格事前冻结；T1 守卫强制调查未跳过；判词树冻结未擅自改；门槛未动；未擅自采纳 Krel；owner 决策前不启动新机制实验。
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
    print("docs_cursor -> 1506 at line", i_docs + 1)
    print("running updated at line", i_run + 1)
    before = LOG.stat().st_size if LOG.exists() else 0
    with LOG.open("a", encoding="utf-8") as f:
        f.write(LOG_ENTRY)
    print("day log appended", before, "->", LOG.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())