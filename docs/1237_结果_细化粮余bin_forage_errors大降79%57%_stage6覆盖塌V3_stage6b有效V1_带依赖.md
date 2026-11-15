# docs/1237 — 结果：细化粮余 bin forage errors 大降（79%/57%），stage6 覆盖塌 V3 / stage6b 有效 V1（带依赖）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 17:0x；预注册 docs/1236 先落盘，判据一字未改）
- 线：chain（因果认证线）
- 判决词：**stage6 `V3_collapse` / stage6b `V1_fine_effective`**（两带不一致 ⇒ 带依赖方向性，overall mixed_or_other）
- 产物：`results/fine_grain_bin_20261114.json`；脚本 `scripts/fine_grain_bin_experiment.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层实验（REGISTRY 运行时注入，src/ 未改），零新世界（复用 Stage6/6b 两带日志）。

## 1. 主结果（coarse vs fine，两带）

| 带 | 臂 | forage_err | forage_cov | 总 errors | width | n_claims | 粮余 claims |
|---|---|---|---|---|---|---|---|
| **stage6** | coarse | 2164 | 3364 | 2203 | 8807.5 | 19 | 7 |
| **stage6** | fine | **457** | **2368** | 496 | 5189.5 | 23 | 13 |
| **stage6b** | coarse | 1203 | 3087 | 1226 | 7737.0 | 12 | 2 |
| **stage6b** | fine | **523** | **3073** | 546 | 6287.0 | 18 | 9 |

- **stage6**：forage_err 降 **78.9%**（2164→457），但 forage_cov 塌 **29.6%**（3364→2368，cov_ratio 0.704<0.8）⇒ **V3_collapse**。
- **stage6b**：forage_err 降 **56.5%**（1203→523），forage_cov 几乎不塌（3087→3073，cov_ratio 0.996）⇒ **V1_fine_effective**。

## 2. 核心发现：细化 bin 对症有效，但带依赖 coverage 塌缩

**1233 真根因对症确认**：细化粮余 bin（cut 5/15/30/45/60）让 forage errors **大降 79%/57%** ⇒ 链确实学到了「资源剩余决定 forage 增益」（粮余 claims 7→13/2→9，分裂出更多粮余子边）。**1095 方向 A 对症有效**。

**但 coverage 带依赖**：
- stage6b：coverage 保持（0.996）⇒ 纯改进（V1）。
- stage6：coverage 塌 30%（0.704）⇒ 降 errors 部分靠「不预测」（fine 链对更多 forage 转移返回 None）⇒ V3。

**机制**：细化 bin ⇒ 更多更 specific 的粮余子边 ⇒ 每个子边覆盖更窄区域。stage6 带某些 forage 转移落入无 claim 区域（coverage 塌）；stage6b 带覆盖保持。**errors 大降是真改进**（链学到资源剩余），coverage 塌是细化的副作用（specific claim 覆盖少）。

## 3. 跨带判定（硬规则 3）

两带 verdict 不同（V3 vs V1）⇒ **带依赖方向性，不升级单一结论**。诚实表述：
- 细化 bin **大幅降 forage errors**（两带一致，79%/57%）——这是稳健的对症改进。
- coverage 是否塌缩**带依赖**（stage6 塌/stage6b 不塌）——须诊断 stage6 塌缩的具体区域。

## 4. 与 1233 的闭环

1233 诊断：粮余 bin 粗 ⇒ 99.45% 反例 cut=0 无分离力 ⇒ 97% 反例丢弃 ⇒ 链固化。
1237 验证：细化 bin ⇒ cut>0 可分离 ⇒ 分裂出粮余子边 ⇒ forage errors 大降。**诊断→改进闭环成立**（因果框架「读懂过程→精确修复」的实证）。

## 5. 判词树执行核对（制度补丁①）

预注册 V1–V5。stage6 ratio 0.211<0.8 但 cov_ratio 0.704<0.8 ⇒ V3；stage6b ratio 0.435<0.8 且 cov_ratio 0.996≥0.8 ⇒ V1。coarse 自检 stage6 forage_err 2164=stage6 报告（偏差 0）⇒ 非 V5。确认分支可达且达到。

## 6. 局限（headline 不超证据）

1. **带依赖**：不可写「细化 bin 完全有效」；coverage 塌缩带依赖。
2. **errors 大降稳健**：两带 forage errors 均大降（79%/57%），这是对症改进的强证据。
3. **coverage 塌 ≠ 无用**：stage6 coverage 塌是 specific claim 覆盖少，errors 仍大降；须权衡 coverage vs accuracy。
4. **width 上限未变**：本轮 max_width=2.5 默认，细化 bin 后 width 降（8807→5189）但仍是约束；后续可测 max_width 交互。
5. **本装置内**：Stage6/6b 两带日志，sparse_8/sparse_short6。

## 7. 下一步

1. **stage6 coverage 塌缩诊断**：哪些 forage 转移落入无 claim 区域？是粮余 bin 边界还是其他条件缺失？（纯离线）
2. **细化 bin + max_width 交互**：放宽 max_width 是否恢复 coverage 同时保持低 errors？（新预注册）
3. **细化 bin 采纳评估**：若 coverage 塌缩可解决，细化 bin 是 chain 过拟合的对症改进，可考虑纳入（须两带一致 V1）。
4. **forage 增益建模（1095 方向 B）**：链预测增益≈资源剩余，可能比 bin 更根本。

## 8. 边界与纪律自查

- **不改 src/**（REGISTRY 运行时注入，ChainLearner 自定义 vocabulary）、不改基线、不改默认值。
- **不改** docs/1095/1233/1236 原文（硬规则 4）。
- **零新世界**：复用 Stage6/6b 两带日志。
- 资源：内存 9.57GB（workers=4）、affinity=0xFFFF、BelowNormal、49.4s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；两带不一致如实记（不池化）
- [x] headline 不超证据：errors 大降稳健但 coverage 带依赖；本装置内
- [x] 日期真实；编号 1237 接续；gaps_considered 行首 none