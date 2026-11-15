# docs/1244 — 预注册：seal 策略改进（no_seal 诊断 + guarded_seal 修复，fine 词汇，两带复现）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 18:0x）
- 线：chain（因果认证线）
- 上游：docs/1241（coverage 塌缩真因 = seal carve 副作用，两带 100%；细化子边 carve 父边但子边 when 更 specific 不覆盖被 carve 区域 ⇒ 洞 ⇒ predict=None）
- 性质：scripts 层实验（ChainLearner subclass 拦截 seal，src/ 未改），零新带（复用 Stage6/6b 两带日志）。
- 授权：owner 本会话直接确认放权（D-2026-11-14-01）后推进。

## 1. 科学问题

1241 定位 coverage 塌缩 100% 是 seal carve 副作用。本实验回答：**修复 seal 策略能否恢复 coverage 同时保持细化 bin 的低 errors？** 若成立，细化 bin（1237 errors 大降 79%/57%）+ seal 修复 = chain 过拟合的对症改进可采纳（须两带一致）。

## 2. 装置（复用 1237/1241，读码已核实）

- 复用 `fine_grain_bin_experiment.py` 的 BANDS/load_trans/FINE_VOCAB（fine = full + 10 细化粮余谓词 cut 5/15/30/45/60）。
- 两带：stage6（2204700）/ stage6b（2204900），各 fit 60 / val 40。
- **三臂**（均 fine 词汇）：
  - **fine_baseline**：标准 seal（CausalChain.seal 原样，1237/1241 装置）。
  - **fine_no_seal**（诊断臂）：NoSealChain subclass 覆写 seal 返回 []（不 carve）。隔离「不 carve 时 coverage/errors」——若 coverage 恢复但 errors 回升，证 seal 必要（兜底不安全）；若 errors 不回升，证 carve 过度。
  - **fine_guarded_seal**（修复臂）：GuardedSealChain subclass 覆写 seal，carve 前检查子边覆盖——对每对 (a,b)，仅当 b.when 语义蕴含 a.when（`region_contains(b.when, a.when)`，即 b 覆盖 a 整个区域）才 carve；否则跳过（保留父边兜底）。**只 carve 子边完全覆盖父边的安全情形**。
- subclass 仅覆写 seal 方法（no behavior change 其余逻辑），learner.chain 替换为 subclass 实例。
- 端点：forage_errors / forage_coverage / 总 errors / width / n_claims（同 1237 口径）。

## 3. 判词树（冻结，主判据 guarded_seal vs baseline，两带）

- **V1_guarded_repairs**：guarded_seal 的 forage_cov_ratio（vs baseline）≥ 0.95（coverage 几乎不塌）且 forage_err_ratio ≤ 1.1（errors 不显著回升）⇒ **修复成立**，两带一致则可采纳评估。
- **V2_coverage_recovers_errors_rise**：cov_ratio ≥ 0.95 但 err_ratio > 1.1 ⇒ coverage 恢复但 errors 回升（seal 兜底必要，修复有代价），须权衡。
- **V3_guarded_no_effect**：cov_ratio < 0.95（coverage 仍塌）⇒ 修复无效（洞非 carve 覆盖问题，或 guarded 条件太严仍 carve）。
- **V4_mixed**：两带 verdict 不一致 ⇒ 带依赖方向性，不升级单一结论。
- **V5_device_drift**：fine_baseline forage_err 偏离 1237 报告 >10% ⇒ 装置漂移，实验无效。

**no_seal 诊断臂**（辅助，不作主判据）：报 coverage/errors，机制解读——
- no_seal coverage 恢复 + errors 大升 ⇒ seal 必要（兜底不安全），guarded 须精确。
- no_seal coverage 恢复 + errors 不升 ⇒ carve 过度（父边兜底其实安全），guarded 方向对。

## 4. 可行性三件套

1. **效应量与分辨率**：stage6 baseline forage_cov 2368（1237），塌缩洞 1068（1241）；guarded 若恢复 coverage 应回到 ~3364（coarse 水平），分辨率=逐转移计数。errors baseline 457，回升阈 1.1×=503。
2. **地板效应**：baseline coverage 2368>0（非地板）；若 guarded coverage=0 则装置错（V5）。stage6b baseline coverage 3073（几乎不塌），guarded 效应可能小（ceiling），须标 stage6b 接近 ceiling。
3. **先验与真值距离**：**关键先验**——1241 证洞是「父边被 carve、子边 when 不满足」。guarded_seal 只在子边覆盖父边时 carve，理论上应保留父边兜底 ⇒ coverage 恢复。**但风险**：保留的父边兜底可能不安全（子边区间不含父边 ⇒ 父边在子边区域预测错）⇒ errors 回升（V2）。这是核心可证伪点：guarded 能否兼顾 coverage 与 errors。

## 5. 制度补丁六条核对

- ①判词树确认分支可达：V1（修复）/V2（代价）/V3（无效）/V4（混合）/V5（漂移）非空设；V1 需 cov≥0.95 且 err≤1.1 同时满足，可达。
- ②分母非零：cov_ratio/err_ratio 分母=baseline>0（2368/457）。
- ③无恒保守扰动：guarded_seal 是机制修复非扰动；no_seal 是诊断臂。
- ④口径无自加约束：复用 1237 同口径同日志同词汇；subclass 仅覆写 seal，其余逻辑逐位同。
- ⑤oracle 天花板：本实验非 oracle 比较。
- ⑥headline 不超证据：只报 stage6/6b 两带本装置；stage6b 接近 ceiling 标局限；guarded 修复 ≠ 采纳（采纳须另评估）。

## 6. 预期产物

- `scripts/seal_repair_experiment.py`（subclass 拦截 seal，复用 1237 装置）。
- `results/seal_repair_20261114.json`（per_band：三臂 forage_err/cov/errors/width/n_claims + cov_ratio/err_ratio + verdict）。
- 结果文档 docs/1245（判词 + 机制 + 采纳评估方向）。

## 7. 边界

- 不改 src/（subclass 覆写 seal，ChainLearner 其余逻辑不动）、不改基线、不改默认值、不改 1237/1241 原文（硬规则 4）。
- 零新带（复用 Stage6/6b 日志）；results/ 只追加。
- 资源：内存 6.97GB ⇒ workers=2；affinity=0xFFFF、BelowNormal；外部进程未碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。