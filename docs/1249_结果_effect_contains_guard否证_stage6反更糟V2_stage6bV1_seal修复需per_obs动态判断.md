# docs/1249 — 结果：effect contains guard 否证（stage6 反更糟 V2 / stage6b V1），seal 修复需 per-obs 动态判断

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 18:4x；预注册 docs/1248 先落盘，判据一字未改）
- 线：chain（因果认证线）
- 判决词：**stage6 `V2_coverage_recovers_errors_rise` / stage6b `V1_effect_guarded_repairs`**（两带不一致 overall mixed_or_other）；**effect contains guard 假设否证**
- 产物：`results/seal_guard_effect_20261114.json`；脚本 `scripts/seal_guard_effect_experiment.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层 subclass 拦截 seal（src/ 未改），零新带。

## 1. 主结果（三臂 fine 词汇，两带）

| 带 | 臂 | forage_err | forage_cov | width | carves | total_err |
|---|---|---|---|---|---|---|
| **stage6** | baseline | 457 | 2368 | 5189.5 | 55 | 496 |
| **stage6** | no_seal | 617 | 3616 | 8662.5 | 0 | 656 |
| **stage6** | effect_guarded | **1094** | 3616 | 6925.0 | 22 | 1133 |
| **stage6b** | baseline | 523 | 3073 | 6287.0 | 44 | 546 |
| **stage6b** | no_seal | 384 | 3091 | 7741.5 | 0 | 407 |
| **stage6b** | effect_guarded | 384 | 3091 | 7589.0 | 5 | 407 |

- **stage6**：effect_guarded cov_ratio 1.527（恢复）、err_ratio **2.394**（errors 1094，**比 no_seal 617 还高 77%**）⇒ V2（代价比 no_seal 更大）。
- **stage6b**：effect_guarded cov_ratio 1.006、err_ratio 0.734（≡no_seal）⇒ V1。

## 2. 核心发现：effect contains guard 否证（先验被反证）

预注册先验：「子边区间 contains 父边区间 ⇒ fallback 安全 ⇒ effect guard 应兼顾 coverage 与 errors」。**实测否证**：stage6 effect_guarded errors（1094）不仅高于 baseline（457），还高于 no_seal（617）——**effect guard 比完全不 carve 更糟**。

### 2.1 机制（读码分析）

标准 seal 的 carve 条件：`not b.then.contains(a.then)`（**父边区间不 contains 子边** ⇒ fallback 不安全才 carve）且 `not a.subsumes(b)`。

effect guard 额外要求：`a.then.contains(b.then)`（**子边区间 contains 父边**）。

**两条件交集**：父不 contains 子 且 子 contains 父 ⇒ 区间不可比（互不 contains，非相等）。故 effect_guarded **只 carve 区间不可比的 claim 对**（22 次，baseline 55 的子集），跳过区间可比的。

**为何更糟**：这些「区间不可比」carve 移除了父边在子边区域的兜底（coverage 应降），但子边 when 更 specific 不覆盖该区域 ⇒ 洞 ⇒ 部分 obs 落到其他更宽 claim 预测错（errors 升）。effect_guarded 的 coverage 仍 3616（=no_seal）但 errors 1094（>no_seal 617）⇒ 这 22 次 carve 没降 coverage 却引入额外 errors（carve 改变了 predict 的 claim 选择，落到错误区间）。

### 2.2 结论

**effect contains 不是正确的 seal 修复 guard**。1245 的 when 蕴含 guard 失效（退化 no_seal），本轮 effect contains guard 更糟（stage6 errors 翻倍）。**两个静态 guard 都失败** ⇒ seal carve 的安全性是 **per-obs 动态性质**（取决于具体 obs 落点与区间关系），不能用静态 claim 对条件（when 蕴含 / effect 包含）刻画。

## 3. 与 1245/1241 的闭环深化

- 1241：coverage 塌 = seal carve 副作用（机制定位）。
- 1245：移除 carve 恢复 coverage 但代价带依赖；when guard 失效。
- **1249：effect guard 否证（更糟）；seal 修复须 per-obs 动态判断，静态 claim 对条件不行**。

**seal 机制理解深化**：标准 seal 的 carve（父不 contains 子）本意是「fallback 不安全才 carve」，但 carve 后子边不覆盖 ⇒ 洞。这是 seal 设计的内在张力（carve 保 accuracy 但伤 coverage），**带依赖**（stage6 张力大/stage6b 小）。简单静态 guard 无法解决。

## 4. 判词树执行核对（制度补丁①）

预注册 V1–V5。baseline 自检两带偏差 0 ⇒ 非 V5。stage6 cov 1.527≥0.95 但 err 2.394>1.1 ⇒ V2；stage6b cov 1.006≥0.95 且 err 0.734≤1.1 ⇒ V1。两带不一致 ⇒ mixed_or_other。确认分支可达且达到。

## 5. 局限（headline 不超证据）

1. **带依赖**：stage6 V2（更糟）/stage6b V1，方向相反，不可池化。
2. **effect guard 否证是本装置读数**：不推广「effect contains 永远无效」；但本装置两静态 guard 均失败是强信号。
3. **机制解释是读码推断**：errors 升的精确逐 obs 归因未做（须 per-obs 诊断），本轮只定位到「区间不可比 carve」层级。
4. **诊断非采纳**：seal 修复仍未解决，细化 bin 采纳暂缓。

## 6. 下一步

1. **per-obs 动态 seal**（最高价值）：carve 决策不用静态 claim 对条件，而是 per-obs 判断「父边兜底在该 obs 是否安全」（父边预测 holds 该 obs 的真值 ⇒ 安全保留，否则 carve）。或 predict 时动态 fallback（matching 空时回退到 when 满足的父边，检查 effect 安全性）。新预注册 + 两带。
2. **细化 bin + max_width 交互**（1248 候选②）：放宽 max_width 让子边区间更宽（可能 contains 父边），改变 seal 张力。
3. **接受 seal 张力为已知代价**：若 per-obs 修复复杂，可考虑细化 bin 采纳时接受 stage6 coverage 代价（errors 大降 79% 是主收益），须 owner 权衡。
4. **forage 增益建模（1095 方向 B）**：比 bin/seal 更根本（备选）。

## 7. 边界与纪律自查

- **不改 src/**（subclass 覆写 seal/copy）、不改基线、不改默认值、不改 1245/1248 原文（硬规则 4）。
- **零新带**：复用 Stage6/6b 日志；results/ 只追加。
- 资源：内存 6.92GB（workers=2）、affinity=0xFFFF、BelowNormal、111.4s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；两带不一致如实记（不池化）
- [x] 先验否证如实记：effect guard 比 no_seal 更糟，不强行解释为有效
- [x] headline 不超证据：effect guard 否证；seal 修复需 per-obs；诊断非采纳
- [x] 日期真实；编号 1249 接续；gaps_considered 行首 none