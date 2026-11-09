# 524 注册新族 `sparse_short5`（半径 5.0）—— 兼零漂移证明

- 日期：2026-11-15 20:00
- 类型：**预注册 + 引擎改动记录**（零命）
- 判决词来源：`configs/policy_axisA_v7.json#verdict_vocabulary`
- **主 cell 声明**：`sparse_short5` 全种群，31 块配对 Δ（跑前写死，见 §4）

## 1 改了什么（一行）

`src/viability_agi/perturbations.py`：在 `transfer_world()` 的白名单与分支里各加一项

```python
elif kind == "sparse_short5":
    config = replace(config, sensor_radius=5.0, resources=tuple(
        Resource(r.entity_id, r.x, r.y, 100.0) for r in config.resources[::4]))
```

食物与布局与 `sparse_short`/`sparse_short4`/`sparse_short6` **完全相同**（6 × 100），只差 `sensor_radius`。

**为什么**：516 把半径画成阈值（4.0 ≈ 2.5 ≈ 0；6.0 跳到 +0.130），但**拐点在 5.0 还是 6.0 未知**。5.0 是唯一能分开"阈值"与"斜坡"的一档。

**怎么回退**：删掉这两处（白名单一项 + 分支一项），或 `git checkout backup/pre-decisions-20261115 -- src/viability_agi/perturbations.py`。

## 2 零漂移证明（既有族没动）

把**备份分支**的 `perturbations.py` 与当前版各建一遍配置，逐字段比：

| 量 | 值 |
|---|---|
| 既有族 | 18 个 |
| 每族种子 | 40 |
| 比较的配置数 | **720** |
| 漂移 | **0** |
| 新族在新版 / 备份 | True / False |

脚本：`scripts/_scratch_524_drift.py`；产物：`results/sparse_short5_drift_20261115.json`。

（相对导入在临时副本里不成立，改用绝对导入加载；`dataclasses` 需要模块先注册进 `sys.modules`——两处都已处理。）

## 3 这不能证明什么

- 只比了配置（世界定义），没跑 episode；"旧结果没漂移"由配置一致**推出**，不是逐命重跑。
- 40 个种子只是抽样。

## 4 测量设计（写死）

| 项 | 值 |
|---|---|
| 族 | `sparse_short5`（r5.0、6×100） |
| 臂 | `base`(full=0, min=1) / `p3`(full=1, min=1) |
| 块 | **31**（1051900–1054900，498 规则重跑，均未命中） |
| 合计 | 31 × 256 = **7,936 命**（3,968 对） |
| HORIZON / 并发 | 300 / 6 |

**G1 装置**：动作不同率 ≥0.10（**预期剂量** 0.15–0.50）。
**G2 基数**：`base` 存活率 ∈ [0.30, 0.70]。

**M1 主判据**：CI 下界 > 0 → 优于/显著优于；含 0 且 \|Δ\|<MDE → 低于可判门；上界 < 0 → 劣于/显著劣于。

**M2 拐点判据**（本文关键），与同食物两档比：

| 若本轮 Δ̄ | 结论 |
|---|---|
| ≈ −0.01（与 r4.0 同） | **阈值在 6.0**：5.0 还没起效 |
| ≈ +0.05（介于两档之间） | **斜坡**：效应随半径平滑增长 |
| ≈ +0.12（与 r6.0 同） | 阈值在 4.0–5.0 之间 |

**MDE**：按 SD 0.06、t(30)=2.042 → **0.022**。

## 5 预期

按 516 的"阈值"读法，我预期 **≈ 0 到 −0.02**（5.0 仍未到 6.0 的效果）。若落在 +0.05，则 516 的"阈值"说法要改成"斜坡"。

## 6 门禁：登记哈希链被触发，已按工具文档重冻

第一次跑 `run_all_gates.py` 时 **`registered artifacts` 门禁不过**：

```
CHANGED  src/viability_agi/perturbations.py
41641 registered files checked: 1 changed … DRIFT
```

因为 `perturbations.py` 在 `check_registered.py` 的 **FROZEN** 名单里。

处理（按该工具自己的说明"legitimate change → re-run --write and say so"）：

1. 先确认只有它变了（1 changed / 0 deleted / 0 new）；
2. `check_registered.py --write` 重冻 → `froze 41641 files`；
3. 重跑 verify → **0 changed / REGISTERED ARTIFACTS INTACT**；
4. 重跑全套门禁 → **ALL GATES GREEN (3 checks)**。

**代价与边界**：重冻把当前哈希写进信任根，这是**修改信任根**的操作。本次只有这一个文件变化，且已用 720 个配置逐字段证明既有 18 族零漂移（§2），所以重冻带来的“信任”是实的。但以后每次改 FROZEN 文件都得重复这套手续。
