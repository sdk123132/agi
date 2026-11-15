# docs/1229 — 结果：T4 Ring1 epoch 域章主带 V1 / 复现带 V5（归纳种子依赖，带依赖方向性）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 16:0x；预注册 docs/1228 先落盘，判据一字未改）
- 线：chain（因果认证线，T4 Ring1 / W4 §5 B7.1）
- 判决词：**主带 2264000 `V1_epoch_effective_no_collapse` / 复现带 2264100 `V5_device_epoch_not_induced`**（两带不一致 ⇒ 带依赖方向性，不升级）
- 产物：`results/t4_epoch_domain_2264000_20261114.json`、`results/t4_epoch_domain_2264100_20261114.json`；脚本 `scripts/t4_epoch_domain_chain.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层实验（src/ 未改，epoch 谓词运行时注入），新带 2264000/2264100。

## 1. 主结果（三臂对照，两带）

### 主带 2264000

| 臂 | errors | coverage | width | forage_err | epoch_claims |
|---|---|---|---|---|---|
| global | 990 | 8580 | 8262.5 | 981 | 0 |
| phase_local | 2315 | 7834 | 0.0 | 2288 | 0 |
| **epoch_domain** | **518** | 8575 | 7227.0 | 509 | **2** |

epoch/global：errors_ratio=**0.523**（降 47.7%）、width_ratio=0.875（不塌）、cov_ratio=0.999 ⇒ **V1_epoch_effective_no_collapse**。

### 复现带 2264100

| 臂 | errors | coverage | width | forage_err | epoch_claims |
|---|---|---|---|---|---|
| global | 213 | 9201 | 10623.0 | 194 | 0 |
| phase_local | 5449 | 5613 | 0.0 | 0 | 0 |
| **epoch_domain** | **213** | 9201 | 10623.0 | 194 | **0** |

epoch/global：errors_ratio=**1.000**（完全相同）、epoch_claims=**0** ⇒ **V5_device_epoch_not_induced**（域章未归纳）。

## 2. 核心发现：epoch 域章归纳种子依赖（两带不一致）

- **主带 V1**：epoch 域章归纳出 2 个 epoch_claims，降 errors 47.7% 且 width/coverage 不塌 ⇒ 机制有效（区别相位局部化的塌缩）。
- **复现带 V5**：epoch_claims=0，epoch_domain 与 global 逐位相同 ⇒ **epoch 谓词未被归纳为 separator**，域章未生效。

**按预注册跨带规则**：两带 verdict 不同（V1 vs V5）⇒ **带依赖方向性，不升级结论**（硬规则 3）。**epoch 域章不是稳健改进**——与 1091→1093 相位局部化「首带正→复现失败」同型脆弱。

## 3. 机制诊断（为何归纳种子依赖）

**读码（_separators）**：epoch 谓词成为 separator 须满足：
1. holds(epoch_is_k, transition.pre)=True（当前 obs 在 epoch k）；
2. cut>0（support obs 不满足 epoch_is_k，即 support 来自其它 epoch）。

**种子依赖根源**：
- 若某反例的 support **全来自当前 epoch**（无跨 epoch support）⇒ epoch 谓词 cut=0 ⇒ 不被提议 ⇒ 域章不归纳。
- 若反例恰好有跨 epoch support ⇒ epoch 谓词 cut>0 ⇒ 被提议 ⇒ 域章归纳。
- **是否跨 epoch support 取决于种子**（agent 路径/资源布局/反例时机）⇒ 域章归纳种子依赖。

**主带**恰有 2 个反例触发跨 epoch 分裂（epoch_claims=2）；**复现带**无 ⇒ 域章未归纳。这不是装置 bug（V5 是诚实的「域章未生效」），是**机制本身的归纳条件依赖数据**。

## 4. 与相位局部化（1093）的对比

| 维度 | 相位局部化（1093） | epoch 域章（本轮） |
|---|---|---|
| 机制 | 每相位重置链（丢证据） | 不重置，盖域章降级跨域 |
| 失败模式 | width 塌缩（22）⇒ val 错 | 归纳种子依赖（域章可能不归纳） |
| 主带 | errors 43（首带正） | errors 518（降 47.7%，不塌） |
| 复现带 | errors 2363（反向） | errors 213（域章未生效，≡global） |
| 稳健性 | 种子依赖（1093 否证） | 种子依赖（本轮两带不一致） |

**epoch 域章避免了相位局部化的「width 塌缩」**（主带 width_ratio 0.875），但**继承了「种子依赖」脆弱性**（归纳条件依赖数据）。两者都不是稳健的过拟合解药。

## 5. 与 1095 根因的关系

1095 证过拟合真根因是「链没学资源剩余决定 forage 增益」（条件词汇不足）。本轮：
- 主带 epoch 域章降 errors 47.7%，但 forage_err 仍 509（占 errors 518 的 98.3%）⇒ **域章降的是跨 epoch 陈旧 errors，forage 条件词汇不足的真根因仍在**。
- 复现带域章未归纳 ⇒ 真根因完全未触及。
- **epoch 域章处理跨 epoch 陈旧（部分有效但种子依赖），不解决条件词汇不足（1095 真根因）**。

## 6. 判词树执行核对（制度补丁①）

预注册 V1–V5。主带 ratio 0.523<0.8 + width 0.875≥0.5 + cov 0.999≥0.8 + epoch_claims 2>0 ⇒ V1。复现带 epoch_claims=0 ⇒ V5。确认分支可达且达到。**跨带不一致 ⇒ 带依赖方向性**（如实记，不池化掩盖）。

## 7. 局限（headline 不超证据）

1. **两带不一致**：不可写「epoch 域章有效」或「epoch 域章无用」单一结论；只能写「主带有效但不稳健，复现带未归纳」。
2. **归纳种子依赖**：域章是否归纳取决于反例是否有跨 epoch support，数据依赖。
3. **不解决真根因**：1095 的条件词汇不足（资源剩余）未被域章触及。
4. **epoch_claims 少**：主带仅 2 个，样本小。
5. **本装置内**：限 sparse_8/sparse_short6 S 协议漂移链。

## 8. 下一步

1. **epoch 域章方向评估**：机制可行（主带 V1）但种子依赖（复现带 V5），与相位局部化同型脆弱。**建议不单独采纳 epoch 域章作为过拟合解药**；可作为「跨 epoch 陈旧处理」的组件，但须解决归纳稳定性（如强制 epoch 域章而非依赖分裂归纳）。
2. **转 1095 真根因**：过拟合真根因是条件词汇不足（资源剩余），下一步应扩充 forage 条件词汇（资源剩余谓词已有「粮余不低于/低于」，但链没学到——须诊断为何分裂没选资源剩余谓词）。
3. **强制 epoch 域章对照**：不依赖分裂归纳，直接给所有 claim 盖 epoch 域章（设计变体），测是否避免种子依赖。

## 9. 边界与纪律自查

- **不改 src/**（epoch 谓词运行时注入，ChainLearner 只读调用）、不改基线、不改默认值。
- **不改** docs/1091/1093/1095/1214/1228 原文（硬规则 4）。
- **新带**：2264000/2264100（grep 内容级核实空闲），登记 band_chain。
- 资源：内存 10.28GB（workers=4）、affinity=0xFFFF、BelowNormal、76.7s/121.7s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；两带不一致如实记（不池化）
- [x] headline 不超证据：带依赖方向性；归纳种子依赖；不解决 1095 真根因
- [x] 日期真实；编号 1229 接续；gaps_considered 行首 none