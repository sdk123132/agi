# docs/1267 — 结果：forage 增益 headroom 主导 94%（方向 B 资源剩余否证，方向 D headroom 提出，1233 粮余根因须重审）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 20:3x；预注册 docs/1266 先落盘，判据一字未改）
- 线：chain（因果认证线）
- 判决词：**判词树机械 `G3_mixed`（标签局限），实质 headroom 主导 94%**——方向 B 否证，方向 D 提出
- 产物：`results/forage_gain_model_20261114.json`；脚本 `scripts/forage_gain_model_probe.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层离线探针（src/ 未改），零新带。

## 1. 主结果（Stage6/6b forage 转移 gained>0 分类）

| 带 | n_forage | fixed_meal | remaining_limited | headroom_limited | other |
|---|---|---|---|---|---|
| stage6 | 7443 | **0（0%）** | **0（0%）** | **7007（94.14%）** | 436（5.86%） |
| stage6b | 7752 | **0（0%）** | **0（0%）** | **7356（94.89%）** | 396（5.11%） |

- **gain 分位数**：stage6 p50=1.0/p90=4.0；stage6b p50=1.0/p90=2.0（增益极小）。
- **headroom 分位数**：p50=1.0/p90=4.5（stage6）、p50=1.0/p90=2.0（stage6b）⇒ agent 能量几乎总近满（99/100）。
- **remaining 分位数**：p50=41/42（资源充足，远≥meal=25）。

## 2. 核心发现：forage 增益由 headroom 决定，非资源剩余（重大，出乎先验）

### 2.1 机制

_forage 公式 gained=min(meal=25, remaining, headroom=100−energy)。实测：
- **remaining 充足**（中位 41/42 ≥ 25）⇒ remaining 不是限制因子。
- **headroom 极小**（中位 1.0，agent 能量近满 99）⇒ **headroom 是限制因子**，gained=headroom≈1。
- **fixed_meal=0**：没有 gained=25 的转移（agent 从未在低能量时 forage 吃满 meal）。
- **remaining_limited=0**：没有 gained=remaining<25 的转移（资源剩余从未不足）。

**结论**：agent 几乎总在能量近满时 forage（吃 1 单位补满），forage 增益 ≈ headroom（100−energy），**不是资源剩余函数**。

### 2.2 方向 B 否证，方向 D 提出

- **1095 方向 B（增益≈资源剩余函数）否证**：remaining_limited=0，资源剩余不决定增益。
- **方向 D（增益≈headroom 函数）提出**：94% 转移 gained=headroom，建模 gained≈100−energy 区间自然窄（headroom 中位 1，p90 仅 2–4.5）。

### 2.3 1233 粮余根因须重审（重要含义）

1233 诊断「粮余 bin 粗（10/20 两档）致 97% 反例 cut=0 丢弃」是 chain 过拟合根因。**但本轮发现 forage 增益由 headroom 决定，非粮余**⇒ **粮余 bin 粗可能不是真根因（或不是主因）**——真根因可能是**条件词汇缺 headroom bin**（链无法表达「能量近满时增益小」）。

- 1237 细化粮余 bin errors 大降 79%/57% 须重审：可能不是粮余 bin 本身的功劳，而是细化分裂间接捕获了 headroom 相关结构（或粮余与 headroom 相关）。
- **新方向**：加 headroom bin（如「油不低于 95/99」）可能比细化粮余 bin 更对症。须另实验验证。

## 3. 判词树执行核对（制度补丁①，标签局限）

预注册 G1（fixed_meal≥0.5）/G2（remaining≥0.5）/G3（混合）/G4（装置）。fixed_meal=0、remaining=0 ⇒ 非 G1/G2；n_forage>0 ⇒ 非 G4；机械判 G3_mixed。**但 G3 标签误导**：实质 headroom 94% 主导（非「混合」），判词树未设 headroom 分支（设计缺陷，因先验未料到 headroom 主导）。**数据读数优先标签**：实质 headroom 主导，方向 B 否证。事后披露不改预注册原文（硬规则 4）。

## 4. 局限（headline 不超证据）

1. **本装置两带**：Stage6/6b（sparse_8/sparse_short6）；agent 能量近满行为可能装置依赖（其他装置 agent 可能低能量 forage）。
2. **结构探针非改进实验**：本轮量化增益结构，方向 D（headroom 建模）的实际收益须另实验。
3. **1233 重审是含义非定论**：粮余根因须重审，但 1237 errors 大降是实测；headroom 是否真根因须加 headroom bin 实验验证。
4. **other 5–6%**：非严格 headroom/remaining/meal（可能浮点边界或多资源），未深究。

## 5. 下一步

1. **headroom bin 实验**（最高价值）：加 headroom 谓词（油不低于 95/99 等）到 chain 词汇，测 forage errors 是否大降（验证 headroom 是真根因）。新预注册 + 两带。
2. **1233/1237 重审**：细化粮余 bin errors 大降的机制重审（是否间接捕获 headroom）；粮余 vs headroom 贡献分离。
3. **方向 D 增益建模**：chain 预测 gained≈headroom（区间自然窄），比 max_width 放宽更根本（避免 width 代价）。
4. **主线 owner 决策 regs_Z 硬门**（六旗 R5c 采纳）/新发现机制（1265 发现锁死 68.8%）。

## 6. 边界与纪律自查

- 不改 src/、不改默认值、不改 registered_*、不改 1095/1233/1266 原文（硬规则 4）。
- 零新带（复用 Stage6/6b 日志）；results/ 只追加。
- 资源：内存 16.09GB（workers=4）、affinity=0xFFFF、BelowNormal、1.1s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；标签局限如实披露
- [x] 重大发现如实记：headroom 主导出乎先验，方向 B 否证，1233 根因须重审
- [x] headline 不超证据：结构探针非改进；本装置；1233 重审是含义非定论
- [x] 日期真实；编号 1267 接续；gaps_considered 行首 none