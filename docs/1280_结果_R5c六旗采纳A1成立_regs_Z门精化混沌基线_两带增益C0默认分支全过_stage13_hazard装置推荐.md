# docs/1280 — 结果：R5c 六旗采纳 A1 成立（regs_Z 门精化混沌基线，两带增益 + C0 + 默认分支全过，stage13 hazard 装置推荐）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 22:4x；预注册 docs/1279 先落盘，判据一字未改）
- 线：主线（算法存活线）
- 判决词：**`A1_adoptable`**（R5c 六旗采纳为 stage13 hazard 装置推荐旗组）
- 产物：`results/r5c_adoption_finalize_20261114_v2.json`（v1 判据 bug 保留 `results/r5c_adoption_finalize_20261114.json`）；脚本 `scripts/r5c_adoption_finalize.py`
- 授权：owner 本会话直接「确认放权」+ 台账 D-2026-11-14-01（采纳基线自主，硬规则 1 + 两带证据）。

## 1. 主结果（采纳判据全过）

### 1.1 两带重判（精化 regs_Z 门，1253 数据）

| 带 | net | CI（alive 差） | Z | base Z | regs_z | R4x regs_z | reg_rate | R4x reg_rate | verdict |
|---|---|---|---|---|---|---|---|---|---|
| 2260100 | −30 | [0.1125,0.2687] | 1 | 5 | 1 | 3 | 0.093 | 0.1744 | A1 |
| 2261100 | −24 | [0.0688,0.2313] | 2 | 5 | 1 | 1 | 0.1375 | 0.175 | A1 |

- 两带均：净 ≤ −3 且 alive 差 CI 下界 > 0（增益稳健）+ Z ≤ base Z + regs_z ≤ R4x 混沌 regs_z + reg_rate ≤ R4x 基线。

### 1.2 C0 三锚点逐位复验

| 锚点 | sum | expected | match | mism |
|---|---|---|---|---|
| v011 | 3.0125 | 241/80 | ✓ | 0 |
| v014 | 3.5625 | 57/16 | ✓ | 0 |
| v015 | 3.8500 | 77/20 | ✓ | 0 |

### 1.3 默认分支验证

- HazardFlagAgent 六旗全关 vs v0.15：clean 带 40 命逐位 **bad=0，pass=True** ⇒ 硬规则 1 默认分支不伤。

## 2. 核心结论：R5c 六旗采纳成立（硬规则 1 全套）

**A1_adoptable**：两带增益稳健 + 精化 regs_Z 门通过 + C0 三锚点逐位 + 默认分支逐位 ⇒ R5c 六旗采纳为 **stage13 hazard 装置推荐旗组**。

- **采纳形态**：HazardFlagAgent（scripts/hazard_flag_agent.py，六旗默认关）显式推荐配置；curiosity_exploration.py 默认值一字不动（v0.11 锚点 3.013 保住）。
- **regs_Z 门精化**（1257 D1 证据驱动）：regs_z ≤ R4x 混沌基线（区分机制新 Z 通道 vs 混沌固有 Z 回归）；R5c regs_z 1/1 ≤ R4x 3/1 两带成立。非 p-hacking（先有 1257 诊断后精化，数据不变）。

## 3. 自我更正（v1 判据 bug）

**v1 错误**：增益判据误用「CI 上界 < 0」（net 差口径），但 1253 的 ci95 是 **alive 差**（正=有利，下界 > 0 表增益）⇒ v1 误判 A3_no_gain。**修正**：gain_ok = net ≤ −3 且 alive 差 CI 下界 > 0 ⇒ v2 正确判 A1。v1 产物保留。教训：CI 口径须先确认是 alive 差还是 net 差（1253 用 alive 差）。

## 4. 采纳限定（headline 不超证据）

1. **装置限定**：R5c 是 **stage13 hazard 装置（TTL=3，相位切换）** 推荐旗组；**不替代 v0.16 K=3**（p_body 注册带存活基线）。两装置不同，R5c 在 p_body 注册带的效果未测（p_body 迁移 1261 净 −90 是另一装置方向证据）。
2. **R5c vs R4b 差 ≤2 死**（混沌量级）：不主张 R5c 净轴优于 R4b；成立的是 Z 降（5→1/2）+ 回归率低于混沌 + regs_Z 混沌内 + 通道面收窄。
3. **Z 增益重分类性质**：脱 Z 命可能仍死（1257），Z 降不全等于存活救回。
4. **regs_Z 门精化是判据演进**：保留「regs_z > R4x 混沌基线 ⇒ VETOED」硬门（机制新 Z 通道仍禁）。
5. **两带本装置**：硬规则 3 两带复现成立，不外推其他装置。

## 5. 判词树执行核对（制度补丁①）

预注册 A1–A6。C0 全过 ⇒ 非 A5；默认分支 pass ⇒ 非 A6；两带 regs_z ≤ R4x ⇒ 非 A4；两带 A1_band_adoptable ⇒ A1_adoptable。确认分支可达且达到。

## 6. 下一步

1. **AGENTS.md 基线行更新**：R5c 六旗为 stage13 hazard 装置推荐（v0.16 K=3 仍 p_body 注册带基线），落本编号文档。
2. **R5c 与 v0.16 K=3 整合**（后续）：两装置推荐配置能否统一（HazardFlagAgent + KBTriggerAgent），须另实验。
3. **chain 线补推进**：headroom coverage 洞修复（1278 seal 通病）/headroom bin 采纳评估。
4. **核验 GLM 通宵产出**（inbox/glm_attack2_*，先核验再采纳）。

## 7. 边界与纪律自查

- 不改 src/ chain 核心、不改 curiosity_exploration 默认值、不改 registered_*、不改 1253/1257/1279 原文（硬规则 4）。
- 零新带（重判 1253 既有带 + C0 注册带）；results/ 只追加（v1/v2 并存）。
- 资源：内存 15.1GB（workers=4）、affinity=0xFFFF、BelowNormal、17.0s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；硬规则 1 全套（C0 + 默认分支 + 两带）
- [x] 自我更正：v1 CI 口径 bug，修正 alive 差下界 > 0，v1 保留
- [x] headline 不超证据：装置限定（stage13 非 p_body）；R5c vs R4b 混沌量级；Z 重分类
- [x] 日期真实；编号 1280 接续；gaps_considered 行首 none