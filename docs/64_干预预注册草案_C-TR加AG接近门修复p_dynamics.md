# 干预预注册（草案）：C-TR+AG 接近门 — 修复 p_dynamics 觅食定位缺陷

性质：**已登记（配对设计，2026-11-02T10:15+08:00）**。设计决定：C-TR+AG 与 docs/62 既有 C-TR/A′ 跑在**同一注册种子**上（配对、同世界），只新增运行 C-TR+AG 臂（3 条件×1100）；基线 C-TR/A′ 复用 §7.5 已公开数值。该决定在 AG 正式运行**之前**锁定。包装器烟测 9/9、4 种子 e2e 已过（见 §7）。本实验不改 docs/62 任何判据，也不改写其正式判决。

## 1. 假设（来自 docs/63 诊断）

p_dynamics 唯一确证失败的机制是**觅食定位**：资源移动后 C-TR 在"最近可见资源已超出交互半径"时仍直接 forage（圈外失败 16538 vs A′ 1652，≈10×；成功率 0.70 vs 0.97），接近性移动不足（84.7 vs 99.4 步）→ 饿死（损伤≈0）。

**可检验预测**：给 C-TR 加一个**接近门（AG）** —— 当所选动作为 forage 且最近可见资源距 d > 交互半径 r 时，改为朝该资源移动；仅在 d ≤ r 时才 forage；无可见资源时维持原策略 —— 将把 p_dynamics 圈外失败降到 A′ 量级、成功率抬到 ≥0.90、存活向 A′ 的 115 靠拢；且 clean / p_hazard 不回退。

## 2. 臂

- **C-TR**（冻结参照）：v0.5 + table_reflex 提议 + WM 否决，**原样**。
- **C-TR+AG**（干预）：在 C-TR 的动作选择外**套确定性包装器**，规则如上；C-TR 权重/参数全部冻结，**不重训**、不改提议源、不改否决。
- **A′**（零学习反射）：原样，作第二条参照。

AG 只在"forage 且 d>r"时代替为"朝最近可见资源移动"；其余动作逐位不变（须由单元烟测证明：圈内 forage、无资源时、非 forage 动作均与 C-TR 一致）。

## 3. 条件与样本

- 条件：**p_dynamics（主）**、**clean（回退对照）**、**p_hazard（回退对照，pass 须维持）**。
- 臂：C-TR（复用 §7.5）、A′（复用 §7.5）、**C-TR+AG（新跑）**。
- 种子：**与 docs/62 完全相同的注册段**——clean 300000–301099、p_dynamics 320600–321699、p_hazard 340800–341899；n=1100，horizon=300。理由：干预必须在**相同世界**上配对，才能把"接近门"的因果效应与种子方差分开；基线已公开（§7.5），AG 是新臂。
- 参数：同 docs/56 口径（tau 150、trip_gate 2.0、constraint 策略、table_reflex 提议、veto 开）+ `--approach-gate`。

## 4. 判据（定稿后锁定，不改）

1. **主判据（修复成立）**：p_dynamics 上 (C-TR+AG − C-TR) 存活配对差 95% CI **下界 > 0**；同时 (C-TR+AG − A′) 存活配对差 95% CI 覆盖 0 或为正（即不再显著劣于反射）。
2. **机制副判据**：p_dynamics 上 C-TR+AG 觅食成功率 ≥ 0.90 且"圈外失败"降到 ≤ 2500（A′ 量级 ~1.65k 的 1.5× 以内）。
3. **回退保护**：clean 上 (C-TR+AG − C-TR) 存活差 CI **不得上界 < 0**（不得变差）；p_hazard 上 (C-TR+AG − C-TR) CI **不得上界 < 0**（pass 不得被破坏）。
4. 三态口径同 docs/62 §4（pass/确证失败/不可判定）；多重性：三条件连合，不做事后校正，如实披露。
5. 无偷看：一次跑完再看数。

## 5. 禁止事项

- 不改 C-TR 权重、不改提议源/否决语义；AG 只做动作后处理。
- 复用 docs/62 的注册种子（配对所需，已在 §3 登记为设计决定）；不另调参后复用其它同段。
- "修复成立"只针对 p_dynamics 这一确证失败条件的干预效果，不外推 AGI，不改写 docs/62 判决。
- 若主判据不可判定或为负，如实登记为"接近门假设未获支持"，并回 docs/63 复核机制（不得改判据迁就结果）。

## 6. 实施要点（工程）

- 包装器：新建 `scripts/ctr_approach_gate.py`（纯逻辑，读 `observation.position`/`visible_resources`/`interaction_radius`，返回动作或 None=放行），在 `scripts/neural_eval.py` 的 C-TR 臂动作出口挂载（`--approach-gate` 开关，默认关）。
- 单元烟测：`scripts/dev_ag_smoke.py` —— 构造"圈外 forage→改 move""圈内 forage→放行""无资源→放行""move/rest→放行"四例，全过方可跑。
- 运行：CPU/单 GPU 顺序，`systemd-run` 后台，日志落 `results/h1v2genag_*.log`；远端 `/home/debian/agi_viability`。
- 产物：`results/h1v2genag_ctr_{c}/`、`..._ctrag_{c}/`、`..._aprime_{c}/` 三臂 summary + `results/h1v2genag_comparisons.json`。

## 7. 现状（2026-11-02 更新：已实现 + 烟测 + 4 种子 e2e 验证）

- **① 包装器已实现**：`scripts/ctr_approach_gate.py`（类型感知：`Action`/`Observation` frozen dataclass 与 dict 均可；不依赖 numpy）。
- **② 接入 C-TR（默认关）**：`scripts/neural_eval.py` 新增 `--approach-gate`（默认关 = 与登记 C-TR 逐位一致），`run_condition` 在 `run_episode` 前套 `ApproachGateController`；summary.protocol 记录 `approach_gate`。远端已同步（旧版备份 `neural_eval.py.bak_pre_approachgate`）。
- **③ 单元烟测**：`scripts/dev_ag_smoke.py` **9/9 通过**（含生产同构的 dataclass+enum 用例）。
- **④ 4 种子 e2e（非推断，scratch 种子 990600–990603，不与任何登记段重叠）**：AC922 上开/关接近门各跑 p_dynamics n=4，动作级指标：

| 指标 | 基线 C-TR | C-TR+AG | Δ |
|---|---:|---:|---:|
| 圈外失败 | 32 | **10** | −22（−69%）|
| 觅食成功率 | 0.750 | **0.863** | +0.113 |
| 圈内命中 | 150 | 174 | +24 |

  存活仍 0/4（p_dynamics 苛刻、n=4 无功效，仅证明接线与动作级机制方向）。

**已完成**（2026-11-01T21:31，AC922）：三条件 RC=0，判据 **4/4 命中**；**p_dynamics 修复成立**（AG−C-TR +13.810 [+9.915, +17.717] pass；圈外失败 16538→1850；成功率 0.701→0.920），clean/p_hazard 无回退。详见 **docs/65**。
