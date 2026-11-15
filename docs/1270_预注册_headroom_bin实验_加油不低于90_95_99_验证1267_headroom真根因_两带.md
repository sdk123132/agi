# docs/1270 — 预注册：headroom bin 实验（加「油不低于 90/95/99」，验证 1267 headroom 真根因，两带）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 20:4x）
- 线：chain（因果认证线）
- 上游：docs/1267（forage 增益 headroom 主导 94%，方向 B 否证，1233 粮余根因须重审）；docs/1237（细化粮余 bin errors 大降 79%/57%）
- 性质：scripts 层实验（REGISTRY 运行时注入 headroom 谓词，src/ 未改），零新带（复用 Stage6/6b）。
- 授权：owner 本会话直接确认放权（D-2026-11-14-01）后推进。

## 1. 科学问题

1267 发现 forage 增益 94% 由 headroom（100−energy）决定，非资源剩余。现有油量谓词仅 40/70/80 bin——agent 能量 99（headroom 1）与能量 95（headroom 5）时所有油量谓词同真，**链无法区分 headroom ⇒ 无法精确预测 forage 增益**。**假设**：加高油量 bin（油不低于 90/95/99）让链区分 headroom，可降 forage errors（验证 headroom 是真根因，比细化粮余 bin 更对症）。

## 2. 装置（复用 1237/1267，REGISTRY 注入）

- 复用 fine_grain_bin_experiment（BANDS/load_trans），标准 seal，max_width=2.5 默认。
- 两带：stage6（2204700）/ stage6b（2204900），fit 60 / val 40。
- **三臂**：
  - **baseline_full**：full vocab（现有油量 40/70/80 + 粮余 10/20）。
  - **headroom_bin**：full + 油不低于 90/95/99（lambda obs: obs.energy>=cut）+ 油低于 90/95/99。
  - **fine_liang**（对照）：full + 细化粮余 bin（1237 FINE_VOCAB，cut 5/15/30/45/60）。
- 端点：forage_errors / forage_coverage / width / n_claims / n_headroom_claims（含「油不低于 9」的 claim 数）。

## 3. 判词树（冻结，主判据 headroom_bin vs baseline_full，两带）

- **H1_headroom_effective**：headroom_bin forage_err_ratio（vs baseline）≤ 0.5（errors 减半）且 cov_ratio ≥ 0.8（coverage 不塌）⇒ headroom bin 对症有效，验证 1267 真根因。
- **H2_headroom_partial**：err_ratio ≤ 0.8 但 > 0.5 ⇒ headroom bin 部分有效。
- **H3_headroom_no_effect**：err_ratio > 0.8 ⇒ headroom bin 无效（headroom 非真根因，或链不会用 headroom 谓词）。
- **H4_mixed**：两带不一致 ⇒ 带依赖。
- **H5_device_drift**：baseline forage_err 偏离 1237 coarse >10% ⇒ 装置漂移。

**对照 fine_liang**：若 headroom_bin errors 降 ≥ fine_liang，证 headroom 比粮余更对症；若 fine_liang 降更多，粮余仍重要。

## 4. 可行性三件套

1. **效应量与分辨率**：1237 coarse stage6 forage_err 2164 / stage6b 1203；headroom 目标 err_ratio≤0.5（stage6≤1082）。分辨率=逐转移。
2. **地板效应**：baseline err>0；若 headroom_bin err=0 则完美（H1）。
3. **先验与真值距离**：1267 headroom 主导 94% ⇒ 先验 headroom bin 应有效（H1）。**风险**：链的 _separators 可能不选 headroom 谓词（cut 竞争），或 headroom bin 与现有油量 bin 冗余（99 包含于 80）⇒ 无效（H3）。核心可证伪点：headroom_bin err_ratio 是否 ≤0.5。

## 5. 制度补丁六条核对

- ①判词树确认分支可达：H1–H5 非空设。
- ②分母非零：err_ratio/cov_ratio 分母=baseline>0。
- ③无恒保守扰动：headroom bin 是词汇扩展。
- ④口径无自加约束：复用同口径同日志；仅注入 headroom 谓词。
- ⑤oracle 天花板：非 oracle。
- ⑥headline 不超证据：两带本装置；headroom bin 有效 ≠ 采纳（须两带一致 + 采纳评估）；与 fine_liang 对照须同引。

## 6. 预期产物

- `scripts/headroom_bin_experiment.py`（REGISTRY 注入 headroom 谓词）。
- `results/headroom_bin_20261114.json`。
- 结果文档 docs/1271。

## 7. 边界

- 不改 src/（REGISTRY 运行时注入）、不改基线、不改默认值、不改 1267/1237 原文。
- 零新带（复用 Stage6/6b 日志）；results/ 只追加。
- 资源：内存 16.12GB ⇒ workers=4；affinity=0xFFFF、BelowNormal；外部进程未碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。