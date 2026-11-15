# docs/1245 — 结果：seal 修复带依赖（stage6 代价 V2 / stage6b 修复 V1），guarded 退化 no_seal，copy 装置缺陷更正

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 18:1x；预注册 docs/1244 先落盘，判据一字未改）
- 线：chain（因果认证线）
- 判决词：**stage6 `V2_coverage_recovers_errors_rise` / stage6b `V1_guarded_repairs`**（两带不一致 ⇒ overall mixed_or_other，带依赖方向性）
- 产物：`results/seal_repair_20261114_v2.json`（v1 装置缺陷保留 `results/seal_repair_20261114.json`）；脚本 `scripts/seal_repair_experiment.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层 subclass 拦截 seal（src/ 未改），零新带。

## 1. 主结果（三臂 fine 词汇，两带）

| 带 | 臂 | forage_err | forage_cov | width | n_claims | carves |
|---|---|---|---|---|---|---|
| **stage6** | baseline | 457 | 2368 | 5189.5 | 23 | 55 |
| **stage6** | no_seal | **617** | **3616** | 8662.5 | 25 | 0 |
| **stage6** | guarded_seal | **617** | **3616** | 8662.5 | 25 | 26 |
| **stage6b** | baseline | 523 | 3073 | 6287.0 | 18 | 44 |
| **stage6b** | no_seal | **384** | **3091** | 7741.5 | 13 | 0 |
| **stage6b** | guarded_seal | **384** | **3091** | 7741.5 | 13 | 11 |

- **stage6**：guarded cov_ratio **1.527**（coverage 恢复超 coarse 3364）、err_ratio **1.350**（errors +35%）⇒ **V2 代价**。
- **stage6b**：guarded cov_ratio **1.006**（不塌）、err_ratio **0.734**（errors −27%）⇒ **V1 修复**。

## 2. 核心发现

### 2.1 seal 修复带依赖（两带不一致，硬规则 3）

- **stage6**：不 carve（no_seal/guarded）coverage 大幅恢复（2368→3616）但 errors 回升（457→617）⇒ **seal carve 在 stage6 必要**（父边兜底不安全，子边区间不含父边，保留父边预测错）。
- **stage6b**：不 carve coverage 保持（3073→3091）且 errors 反降（523→384）⇒ **seal carve 在 stage6b 过度**（父边兜底安全，carve 反而丢覆盖）。
- **机制**：coverage 恢复伴 width 大增（stage6 5189→8662、stage6b 6287→7741）——不 carve 保留父边宽区间兜底。父边兜底是否安全**带依赖**（stage6 不安全/stage6b 安全）。**不可池化**，不升级单一结论。

### 2.2 guarded_seal 退化为 no_seal（guard 条件失效）

guarded_seal 与 no_seal 的 forage 端点**两带全同**（617/3616、384/3091），尽管 guarded 仍 carve 26/11 次（baseline 55/44）。**根因**：guard 条件 `region_contains(a.when, b.when)`（子边 when 蕴含父边 when）几乎不满足——子边 when = 父边 when + separator，更 specific，不蕴含父边。故 guarded 跳过的 carve 恰是影响 forage 预测的那些，保留的 26/11 carve 不影响 forage ⇒ **guarded 在 forage 端点等价 no_seal**。guard 设计未达「精确 carve 安全情形」目标。

### 2.3 与 1241 的闭环

1241 诊断 coverage 塌 = seal carve 副作用。本轮证：**移除 carve 确实恢复 coverage**（验证 1241 机制），但代价带依赖（stage6 errors 升/stage6b 降）。**seal 不是单纯「过度 carve」，其必要性带依赖**——stage6 需要 carve 保 accuracy，stage6b carve 过度伤 coverage。

## 3. 自我更正（v1 装置缺陷）

**v1 错误**：三臂 forage 端点全同（457/2368），no_seal carves=55（与 baseline 同）⇒ subclass 未生效。**根因**（读码 + smoke 验证）：`CausalChain.copy()`（chain.py:155）硬编码 `clone = CausalChain()`，`_propose:237`/`_rebase:299` 用 `self.chain.copy()` 构造 candidate ⇒ subclass 被丢失，candidate 用标准 seal，revise 接受后 chain 变回标准 CausalChain。

**修正**：NoSealChain/GuardedSealChain 覆写 `copy()` 保持 subclass（`_copy_as` helper）。smoke 验证 no_seal full fit carves=0（v1 为 55）⇒ v2 生效。v1 产物保留不删。

**教训**：subclass 拦截方法时须查该方法是否经 copy/clone 路径——硬编码基类构造会静默丢失 subclass。这是「全零警觉」纪律的又一次实证（三臂全同 ⇒ 查装置）。

## 4. 判词树执行核对（制度补丁①）

预注册 V1–V5。baseline 自检两带偏差 0（457/523=1237）⇒ 非 V5。stage6 cov 1.527≥0.95 但 err 1.35>1.1 ⇒ V2；stage6b cov 1.006≥0.95 且 err 0.734≤1.1 ⇒ V1。两带不一致 ⇒ overall mixed_or_other。确认分支可达且达到。

## 5. 局限（headline 不超证据）

1. **带依赖**：不可写「seal 修复有效」；stage6 代价/stage6b 修复，方向相反。
2. **guarded 退化**：guard 条件失效，guarded ≡ no_seal（forage 端点），未实现精确 carve；本轮实质是 no_seal 诊断。
3. **width 代价**：coverage 恢复伴 width 大增（父边宽区间），width 是 chain 评分维度（rank 含 −width），修复的 width 代价须纳入采纳评估。
4. **本装置内**：Stage6/6b 两带日志；父边兜底安全性带依赖，不推广。
5. **诊断非采纳**：本轮证机制，采纳须解决带依赖（精确 carve 安全情形）+ 两带一致。

## 6. 下一步

1. **精确 guarded seal**（最高价值）：guard 条件改为「子边区间 contains 父边区间」（`a.then.contains(b.then)`，子边预测覆盖父边）而非 when 蕴含——这才是兜底安全的真条件。或「按 obs 动态判断父边兜底是否安全」。新预注册 + 两带。
2. **细化 bin + max_width 交互**（1244 候选②）：放宽 max_width 让子边区间更宽（contains 父边），可能自然满足安全 carve。
3. **采纳评估暂缓**：seal 修复带依赖，须先解决 stage6 代价（精确 carve）使两带一致 V1，再议细化 bin 采纳。
4. **forage 增益建模（1095 方向 B）**：比 bin/seal 更根本（备选）。

## 7. 边界与纪律自查

- **不改 src/**（subclass 覆写 seal/copy，ChainLearner 其余逻辑不动）、不改基线、不改默认值。
- **不改** docs/1241/1244 原文（硬规则 4）；本轮深化另记。
- **零新带**：复用 Stage6/6b 日志；results/ 只追加（v1/v2 并存）。
- 资源：内存 6.97GB（workers=2）、affinity=0xFFFF、BelowNormal、v2 106.3s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；两带不一致如实记（不池化）
- [x] 自我更正：v1 copy 丢失 subclass，读码 + smoke 修正，v1 保留
- [x] headline 不超证据：seal 修复带依赖；guarded 退化 no_seal；width 代价
- [x] 日期真实；编号 1245 接续；gaps_considered 行首 none