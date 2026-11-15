# docs/1248 — 预注册：精确 guarded seal（effect contains guard，fallback 安全真条件，两带复现）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 18:4x）
- 线：chain（因果认证线）
- 上游：docs/1245（seal 修复带依赖；guarded_seal 的 when 蕴含 guard `region_contains(a.when,b.when)` 失效退化 no_seal；stage6 父边兜底不安全 errors+35% / stage6b 安全 errors−27%）
- 性质：scripts 层实验（subclass 拦截 seal，src/ 未改），零新带（复用 Stage6/6b 两带日志）。
- 授权：owner 本会话直接确认放权（D-2026-11-14-01）后推进。

## 1. 科学问题

1245 证：移除 seal carve 恢复 coverage 但代价带依赖（stage6 父边兜底不安全 errors 升 / stage6b 安全 errors 降）；when 蕴含 guard 失效（子边 when 更 specific 不蕴含父边）。

**fallback 安全的真条件不是 when 蕴含，而是 effect 包含**：子边 a 的预测区间 contains 父边 b 的区间（`a.then.contains(b.then)`）⇒ 在子边区域用父边兜底预测仍在子边区间内（安全）。本实验用 effect contains guard 精确 carve，回答：**能否恢复 coverage 同时保持低 errors（解决 stage6 代价），使两带一致 V1？**

## 2. 装置（复用 1245，读码已核实）

- 复用 `seal_repair_experiment.py` 的 `_copy_as`/FG 装置（BANDS/load_trans/FINE_VOCAB）/REF。
- 两带：stage6（2204700）/ stage6b（2204900），各 fit 60 / val 40，fine 词汇。
- **三臂**：
  - **fine_baseline**：标准 seal（1245 同）。
  - **fine_effect_guarded**（修复臂）：EffectGuardedSealChain subclass，seal 时 guard 条件 `a.then.contains(b.then)`（子边区间 contains 父边区间）——满足才 carve（fallback 安全），否则跳过保留父边兜底。其余逻辑同标准 seal。覆写 copy 保持 subclass（1245 教训）。
  - **fine_no_seal**（对照臂）：seal→[]（1245 同，参照）。
- 端点：forage_errors / forage_coverage / 总 errors / width / n_claims / n_seal_carves。

## 3. 判词树（冻结，主判据 effect_guarded vs baseline，两带）

- **V1_effect_guarded_repairs**：effect_guarded cov_ratio（vs baseline）≥ 0.95 且 err_ratio ≤ 1.1 ⇒ **修复成立**（coverage 恢复 + errors 不升）；两带一致 V1 ⇒ 可采纳评估。
- **V2_coverage_recovers_errors_rise**：cov_ratio ≥ 0.95 但 err_ratio > 1.1 ⇒ coverage 恢复但 errors 升（仍有代价）。
- **V3_effect_guarded_no_effect**：cov_ratio < 0.95 ⇒ coverage 仍塌（guard 太严，carve 不足）。
- **V4_mixed**：两带 verdict 不一致 ⇒ 带依赖方向性。
- **V5_device_drift**：fine_baseline forage_err 偏离 1245 报告 >10% ⇒ 装置漂移。

**与 1245 对照**：effect_guarded vs when_guarded（1245 退化 no_seal）——若 effect_guarded errors 低于 no_seal（特别 stage6），证 effect guard 比 when guard 精确（保留安全 carve，去掉不安全 carve）。

## 4. 可行性三件套

1. **效应量与分辨率**：stage6 baseline forage_cov 2368 / err 457；no_seal cov 3616 / err 617（1245）。effect_guarded 目标 cov≥2250（0.95×2368）且 err≤503（1.1×457）。分辨率=逐转移计数。
2. **地板效应**：baseline cov 2368>0；stage6b baseline cov 3073 接近 ceiling（不塌），effect_guarded 效应可能小，须标 stage6b ceiling。
3. **先验与真值距离**：**关键先验**——effect contains 是 fallback 安全的真条件（子边区间含父边 ⇒ 父边兜底预测安全）。预期 effect_guarded 在 stage6 保留安全 carve（errors 不升如 no_seal）+ 恢复 coverage。**风险**：若 stage6 的不安全 carve 恰是 effect 不 contains 的那些，guard 跳过它们 ⇒ errors 保持低；但若安全 carve 也少（effect contains 少），coverage 恢复有限（V3）。核心可证伪点：effect guard 能否兼顾 coverage 与 errors。

## 5. 制度补丁六条核对

- ①判词树确认分支可达：V1–V5 非空设；V1 需 cov≥0.95 且 err≤1.1 同时满足。
- ②分母非零：cov_ratio/err_ratio 分母=baseline>0。
- ③无恒保守扰动：effect guard 是机制修复非扰动。
- ④口径无自加约束：复用 1245 同口径同日志同词汇；subclass 仅覆写 seal/copy。
- ⑤oracle 天花板：非 oracle 比较。
- ⑥headline 不超证据：只报两带本装置；stage6b ceiling 标局限；修复 ≠ 采纳。

## 6. 预期产物

- `scripts/seal_guard_effect_experiment.py`（EffectGuardedSealChain，复用 1245 装置）。
- `results/seal_guard_effect_20261114.json`（per_band 三臂端点 + cov_ratio/err_ratio + verdict）。
- 结果文档 docs/1249。

## 7. 边界

- 不改 src/（subclass 覆写 seal/copy）、不改基线、不改默认值、不改 1245 原文（硬规则 4）。
- 零新带（复用 Stage6/6b 日志）；results/ 只追加。
- 资源：内存 6.92GB ⇒ workers=2；affinity=0xFFFF、BelowNormal；外部进程未碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。