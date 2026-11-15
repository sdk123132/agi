# docs/1254 — 预注册：per-obs 动态 seal（SafeFallbackChain，predict 安全回退被 carve 父边，两带复现）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 19:3x）
- 线：chain（因果认证线）
- 上游：docs/1249（两静态 guard 均失败：when 蕴含退化 no_seal、effect 包含更糟；seal 安全性是 per-obs 动态性质）
- 性质：scripts 层实验（subclass 覆写 predict 实现 per-obs 动态 fallback，src/ 未改），零新带（复用 Stage6/6b 两带日志）。
- 授权：owner 本会话直接确认放权（D-2026-11-14-01）后推进。

## 1. 科学问题

1249 证静态 claim 对 guard（when 蕴含/effect 包含）无法修复 seal carve 的 coverage 塌缩。本轮改用 **per-obs 动态 fallback**：保留标准 seal（carve 不变），但在 predict 时若 matching 空（obs 落在被 carve 区域），动态回退到 when 满足但被 carve 的父边——**仅当 fallback 在该 obs 安全**（父边区间 contains 某 applicable 子边区间）才用。回答：**per-obs 动态安全回退能否恢复 coverage 同时保持低 errors，两带一致？**

## 2. 装置（复用 1245/1249，读码已核实）

- 复用 fine_grain_bin_experiment（BANDS/load_trans/FINE_VOCAB）+ seal_repair_experiment（_copy_as）。
- 两带：stage6（2204700）/ stage6b（2204900），fine 词汇，fit 60 / val 40。
- **三臂**：
  - **fine_baseline**：标准 seal + 标准 predict（1245 同）。
  - **fine_perobs_fallback**（修复臂）：SafeFallbackChain subclass，seal 标准（carve 不变），覆写 predict：matching 非空→标准；matching 空→找 when 满足但被 carve 的父边（carved_parents），对每个父边 p 检查是否存在 applicable 子边 c（c.when 全 holds）使 p.then.contains(c.then)（fallback 安全）→取最 specific 安全父边返回 Prediction；无安全父边→None。覆写 copy 保持 subclass。
  - **fine_no_seal**（对照臂）：seal→[]（1245 同）。
- 端点：forage_errors / forage_coverage / width / n_claims。

## 3. 判词树（冻结，主判据 perobs_fallback vs baseline，两带）

- **V1_perobs_repairs**：perobs_fallback cov_ratio ≥ 0.95 且 err_ratio ≤ 1.1 ⇒ 修复成立；两带一致 V1 ⇒ 可采纳评估。
- **V2_coverage_recovers_errors_rise**：cov_ratio ≥ 0.95 但 err_ratio > 1.1 ⇒ coverage 恢复但 errors 升（fallback 安全检查仍不足）。
- **V3_perobs_no_effect**：cov_ratio < 0.95 ⇒ coverage 仍塌（安全 fallback 条件太严，回退不足）。
- **V4_mixed**：两带不一致 ⇒ 带依赖。
- **V5_device_drift**：baseline forage_err 偏离 1245 >10% ⇒ 装置漂移。

## 4. 可行性三件套

1. **效应量与分辨率**：stage6 baseline cov 2368 / err 457；no_seal cov 3616 / err 617。perobs 目标 cov≥2250 且 err≤503。分辨率=逐转移。
2. **地板效应**：baseline cov>0；stage6b 接近 ceiling 标局限。
3. **先验与真值距离**：**关键先验**——per-obs fallback 只在安全时回退（父边 contains 子边区间），理论上 coverage 恢复（洞被安全父边填）且 errors 不升（不安全不回落）。**风险**：若洞区域无 applicable 子边（子边 when 也不满足），则无安全参照⇒仍 None（V3）；若父边 contains 子边但子边区间本身错（fit 过拟合），fallback 仍错（V2）。核心可证伪点：per-obs 安全回退能否兼顾。

## 5. 制度补丁六条核对

- ①判词树确认分支可达：V1–V5 非空设。
- ②分母非零：cov_ratio/err_ratio 分母=baseline>0。
- ③无恒保守扰动：per-obs fallback 是机制修复。
- ④口径无自加约束：复用同口径同日志；subclass 仅覆写 predict/copy。
- ⑤oracle 天花板：非 oracle 比较。
- ⑥headline 不超证据：两带本装置；stage6b ceiling；修复 ≠ 采纳。

## 6. 预期产物

- `scripts/seal_perobs_experiment.py`（SafeFallbackChain）。
- `results/seal_perobs_20261114.json`（per_band 三臂 + verdict）。
- 结果文档 docs/1255。

## 7. 边界

- 不改 src/（subclass 覆写 predict/copy）、不改基线、不改默认值、不改 1249 原文。
- 零新带；results/ 只追加。
- 资源：内存 10.83GB ⇒ workers=4；affinity=0xFFFF、BelowNormal；外部进程未碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。