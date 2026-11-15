# docs/1258 — 预注册：细化 bin + max_width 交互（mw 2.5/5.0/10.0 三臂，标准 seal，两带复现）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 19:5x）
- 线：chain（因果认证线）
- 上游：docs/1237（细化 bin errors 大降 79%/57% 但 coverage 带依赖塌）；docs/1255（三静态 guard 否证，seal 修复须放弃 carve 或新机制）
- 性质：scripts 层实验（ChainLearner max_width 参数变化，标准 seal，src/ 未改），零新带（复用 Stage6/6b）。
- 授权：owner 本会话直接确认放权（D-2026-11-14-01）后推进。

## 1. 科学问题

1255 证安全条件修 seal 三方向均否证。本轮转向**改变 seal 张力本身**：放宽 max_width（widen 上限）让子边区间更宽，可能 (a) 子边区间 contains 父边 ⇒ seal 跳过 carve（coverage 保持），或 (b) 子边覆盖更广 ⇒ coverage 塌缓解。回答：**放宽 max_width 能否在保持细化 bin 低 errors 的同时缓解 coverage 塌缩？**

## 2. 装置（复用 1237，读码已核实）

- 复用 fine_grain_bin_experiment（BANDS/load_trans/FINE_VOCAB），fine 词汇。
- 两带：stage6（2204700）/ stage6b（2204900），fit 60 / val 40。
- **三臂**（均 fine 词汇 + 标准 seal，仅 max_width 不同）：
  - **mw2.5**：max_width=2.5（默认，1237 baseline）。
  - **mw5.0**：max_width=5.0。
  - **mw10.0**：max_width=10.0。
- ChainLearner(vocabulary=FINE_VOCAB, max_width=mw)，标准 seal（不 subclass）。
- 端点：forage_errors / forage_coverage / 总 errors / width / n_claims / n_seal_carves。

## 3. 判词树（冻结，主判据 mw5.0/mw10.0 vs mw2.5，两带）

- **V1_width_relaxes_coverage**：某 mw>2.5 臂 cov_ratio（vs mw2.5）≥ 1.1（coverage 显著恢复）且 err_ratio ≤ 1.1（errors 不升）⇒ 放宽 max_width 缓解 coverage 塌且保 accuracy。
- **V2_coverage_up_errors_up**：cov_ratio ≥ 1.1 但 err_ratio > 1.1 ⇒ coverage 恢复但 errors 升（宽区间代价）。
- **V3_no_effect**：cov_ratio < 1.1（coverage 无显著恢复）⇒ max_width 不缓解 coverage 塌。
- **V4_mixed**：两带不一致 ⇒ 带依赖。
- **V5_device_drift**：mw2.5 forage_err 偏离 1237 >10% ⇒ 装置漂移。

## 4. 可行性三件套

1. **效应量与分辨率**：stage6 mw2.5 cov 2368 / err 457；coverage 恢复阈 1.1×=2605。分辨率=逐转移。
2. **地板效应**：mw2.5 cov>0；stage6b cov 3073 接近 ceiling，恢复空间小标局限。
3. **先验与真值距离**：max_width 控制 widen 上限，放宽 ⇒ 子边区间更宽。**风险**：宽区间可能 contains 父边（seal 跳过）但也可能预测更粗（errors 升）；或 coverage 恢复有限（子边 when 仍 specific）。核心可证伪点：放宽 max_width 是否缓解 coverage 塌。

## 5. 制度补丁六条核对

- ①判词树确认分支可达：V1–V5 非空设。
- ②分母非零：cov_ratio/err_ratio 分母=mw2.5>0。
- ③无恒保守扰动：max_width 是参数变化非扰动。
- ④口径无自加约束：复用同口径同日志；仅 max_width 变。
- ⑤oracle 天花板：非 oracle。
- ⑥headline 不超证据：两带本装置；width 增是代价须同引；stage6b ceiling。

## 6. 预期产物

- `scripts/seal_maxwidth_experiment.py`（三臂 max_width）。
- `results/seal_maxwidth_20261114.json`（per_band 三臂 + verdict）。
- 结果文档 docs/1259。

## 7. 边界

- 不改 src/（ChainLearner max_width 参数）、不改基线、不改默认值（MAX_CLAIM_WIDTH=2.5 不动，实验显式传参）、不改 1255 原文。
- 零新带；results/ 只追加。
- 资源：内存 16.59GB ⇒ workers=4；affinity=0xFFFF、BelowNormal；外部进程未碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。