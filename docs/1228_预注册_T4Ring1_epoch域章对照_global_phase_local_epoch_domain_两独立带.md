# docs/1228 — 预注册：T4 Ring1 epoch 域章对照（global / phase_local / epoch_domain，两独立带）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 15:5x；落盘前已验 `docs/1228_*` 唯一，游标 1227）
- 线：chain（因果认证线，T4 Ring1 / W4 §5 B7.1）
- 性质：**scripts 层对照实验**。ChainLearner/CausalChain 既有 src 类只读调用，epoch 谓词运行时注入 P.REGISTRY（W5/1214 模式），src/ 不改；不改基线、不改默认值；**两独立新带**（2264000/2264100，grep 内容级核实空闲）。
- 授权：owner 本会话直接确认放权生效；新带分配与 scripts 层实验属放权范围。
- 前置：docs/1091/1093（相位局部化首带正→复现失败，种子依赖，width 22 极窄）、1095（过拟合根因 forage 占 98.2%，链没学资源剩余）、1214（T4 Ring1 epoch 谓词原型演示）、W4 §5 B7.1（epoch 域章对照设计）。
- 装置：`scripts/t4_epoch_domain_chain.py`（新建，复用 stage6 引擎）；产物 `results/t4_epoch_domain_2264000_20261114.json`、`results/t4_epoch_domain_2264100_20261114.json`。

## 1. 问题（epoch 域章 vs 相位局部化）

1093 证相位局部化（每相位重置链）复现失败：每相位 100 步证据少 ⇒ 极窄区间（width 22）⇒ val 大量出错。**根因是「重置链丢证据」**。

**epoch 域章是第三条路**（W4 §5 B7.1）：**不重置链**（保留全部证据归纳宽区间），但给每个 claim 盖 epoch 域章（when 含 epoch_is_k 谓词），val 引用时若 claim 的 epoch ≠ 当前 epoch ⇒ 谓词 False ⇒ applies False ⇒ predict 不返回（降级 amb，不覆盖）。**只降级跨域主张，不删本域证据**——区别于相位局部化的「全删」。

**诚实预期**（1095 根因）：过拟合真根因是「链没学资源剩余决定 forage 增益」（条件词汇不足），**不是跨 epoch 陈旧**。epoch 域章只处理跨 epoch 陈旧，**可能边际有限**。判词树须含「域章无边际」分支。

## 2. 装置（复用 stage6 引擎，三臂）

- **世界**：transfer_world(fam, pseed(seed, phase))，fam ∈ {sparse_8, sparse_short6}（fam_of(seed)=FAMS[seed%2]），S 协议相位切换（步 100/200），TOTAL=300。
- **fit/val 切分**（stage6 同）：FIT_N=60（fit 种子），VAL_N=40（held-out val 种子，先 val 后 fit）。
- **三臂**：
  - **global**：ChainLearner 跨相位累积链（stage5c 基线）。
  - **phase_local**：每相位重置链（stage6，1093 失败对照）。
  - **epoch_domain**：不重置链，claim 盖 epoch 域章（when 注入 epoch_is_k），val obs 注入当前 epoch 上下文 ⇒ 跨 epoch claim 降级 amb。
- **epoch 域章实现**（scripts 层，src 不改）：
  - 运行时注入 P.REGISTRY["epoch_is_k"]（k=0,1,2），per-step 上下文 _EPOCH_CTX[obs.step]=phase。
  - fit 时 observe_fit 的 transition.pre 注入当前 phase 的 epoch 上下文 ⇒ 归纳的 claim.when 含 epoch_is_k。
  - val 时 observe_validation 的 transition.pre 注入当前 phase ⇒ score_chain predict 时跨 epoch claim 的 epoch_is_k False ⇒ 不匹配。
- **端点**：score_chain errors / coverage / width（val），按动作归因（forage/move/rest，1095 框架）。
- workers ≤ 4（内存 10.28GB）；affinity=0xFFFF、BelowNormal；按 `(arm, seed)` 排序归约。

## 3. 判据（先写死，执行前落盘；完全划分）

主端点 val errors（forage 口径，1095）。令 E_global / E_phase / E_epoch 为三臂 val errors；W_epoch 为 epoch_domain width。

- **V1「域章有效且不塌」**：E_epoch < E_global × 0.8（降 errors ≥20%）**且** W_epoch ≥ W_global × 0.5（width 不塌，区别相位局部化）**且** coverage_epoch ≥ coverage_global × 0.8 ⇒ epoch 域章有效处理跨 epoch 陈旧且不丢证据。
- **V2「域章无边际」**：E_epoch ≥ E_global × 0.95（errors 几乎不降）⇒ 跨 epoch 陈旧不是过拟合主因（与 1095 根因一致：真根因是条件词汇不足），epoch 域章边际有限。
- **V3「域章塌缩」**：E_epoch < E_global × 0.8 但 W_epoch < W_global × 0.5 或 coverage 塌 ⇒ 域章降 errors 但靠塌缩（同相位局部化失败模式），非有效。
- **V4「中间/混合」**：介于 V1/V2 之间（0.8≤E_epoch/E_global<0.95）⇒ 如实记降幅，不声称有效/无边际。
- **V5「地板/装置失败」**：epoch 谓词注入失败 / claim 无 epoch 域章 / 三臂同 errors（域章未生效）⇒ 不出结论。

**完全划分**：按 E_epoch/E_global 比 + width/coverage 落 V1–V4，装置失败 V5。
**跨带规则**：两带同 verdict ⇒ 确立；不同 ⇒ 带依赖方向性（硬规则 3）。
**装置自检**：epoch_domain 臂须有跨 epoch claim 被降级（降级计数>0），否则域章未生效落 V5。

## 4. 可行性三件套 + 制度补丁六条自查

- **效应量与分辨率**：E_global 基线 ~1217–2200（1093/1095），V1 阈降 20%（~240–440 errors），n=40 val 命足够分辨。
- **地板效应**：V5（域章未生效）硬门 + 降级计数自检。
- **先验与真值距离**：epoch 谓词是确定性运行时注入；域章是 when 条件非拟合；score_chain 用符号判据（effect.holds），不读世界真值喂代理。

**制度补丁六条**：
1. **确认分支可达**：V1（降 errors 不塌）/V2（无边际）/V3（塌缩）均可达；V2 是诚实预期（1095 根因）。✓
2. **分母非零**：E_global>0（过拟合存在），比值分母非零。✓
3. **变异集无恒保守扰动**：三臂真实差异（累积/重置/域章）。✓
4. **口径无自加约束**：errors 用 score_chain 同口径。✓
5. **oracle 天花板先核被支配**：无 oracle 判据（errors 对照非 headroom），不适用。✓
6. **headline 不超证据**：域章有效 ≠ 过拟合解决（1095 根因是条件词汇）；域章无边际 ≠ epoch 概念无用；两带确立须跨带一致。✓

## 5. 边界

- **不改 src/**（epoch 谓词运行时注入，ChainLearner 只读调用）、不改基线、不改默认值。
- **不改** docs/1091/1093/1095/1214 原文（硬规则 4）。
- **新带**：2264000/2264100（grep 内容级核实空闲），登记 band_chain。
- 资源：内存 10.28GB（workers=4）、affinity=0xFFFF、BelowNormal；外部进程未碰。