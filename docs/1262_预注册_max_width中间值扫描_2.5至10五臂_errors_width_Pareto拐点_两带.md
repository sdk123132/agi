# docs/1262 — 预注册：max_width 中间值扫描（2.5/4.0/6.0/8.0/10.0 五臂，errors/width Pareto 拐点，两带）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 20:1x）
- 线：chain（因果认证线）
- 上游：docs/1259（max_width 放宽 errors 大降 82%/88% 但 width 大增 6–7×；mw2.5/5.0/10.0 三点）
- 性质：scripts 层实验（ChainLearner max_width 参数，标准 seal，src/ 未改），零新带（复用 Stage6/6b）。
- 授权：owner 本会话直接确认放权（D-2026-11-14-01）后推进。

## 1. 科学问题

1259 证 max_width 放宽降 errors 但增 width（精度/粗度权衡），仅三点（2.5/5.0/10.0）。本轮**扫描中间值**（4.0/6.0/8.0）找 **errors/width Pareto 拐点**：是否存在 max_width 使 errors 显著降而 width 增幅可控（拐点）？为采纳权衡提供精细证据。

## 2. 装置（复用 1258/1259）

- 复用 fine_grain_bin_experiment（BANDS/load_trans/FINE_VOCAB），fine 词汇，标准 seal。
- 两带：stage6（2204700）/ stage6b（2204900），fit 60 / val 40。
- **五臂**：max_width = 2.5（baseline）/ 4.0 / 6.0 / 8.0 / 10.0。
- 端点：forage_errors / forage_coverage / width / n_claims / n_seal_carves。
- **Pareto 分析**：以 mw2.5 为参照，各臂 errors_ratio（err/mw2.5_err）与 width_ratio（width/mw2.5_width）；拐点=errors_ratio 显著降（≤0.5）而 width_ratio 增幅最小（≤3×）的臂。

## 3. 判词树（冻结）

- **P1_knee_found**：存在某臂两带均 errors_ratio ≤ 0.5 且 width_ratio ≤ 3.0 ⇒ Pareto 拐点成立（errors 减半而 width 增幅可控），该 max_width 是候选采纳值。
- **P2_tradeoff_monotone**：errors_ratio 随 mw 单调降但 width_ratio 单调增，无臂满足 width_ratio ≤ 3.0 且 errors_ratio ≤ 0.5 ⇒ 纯权衡无拐点（errors 降必伴 width 大增）。
- **P3_no_errors_gain**：所有臂 errors_ratio > 0.5（errors 未减半）⇒ 中间值无显著 errors 收益。
- **P4_mixed**：两带拐点不一致 ⇒ 带依赖。
- **P5_device_drift**：mw2.5 forage_err 偏离 1259 >10% ⇒ 装置漂移。

## 4. 可行性三件套

1. **效应量与分辨率**：1259 mw5.0 stage6 err_ratio 0.672/width_ratio 3.32；mw10.0 err_ratio 0.182/width_ratio 7.26。中间值 4.0/6.0/8.0 分辨率=逐转移，可辨拐点。
2. **地板效应**：mw2.5 err>0；width_ratio 分母>0。
3. **先验与真值距离**：1259 三点显示 errors 降 width 增单调；先验可能无拐点（P2）。核心可证伪点：是否存在 errors 减半而 width≤3× 的臂。

## 5. 制度补丁六条核对

- ①判词树确认分支可达：P1–P5 非空设。
- ②分母非零：errors_ratio/width_ratio 分母=mw2.5>0。
- ③无恒保守扰动：max_width 参数扫描。
- ④口径无自加约束：复用同口径同日志。
- ⑤oracle 天花板：非 oracle。
- ⑥headline 不超证据：两带本装置；拐点是候选非采纳；width 代价须同引。

## 6. 预期产物

- `scripts/seal_maxwidth_scan.py`（五臂扫描 + Pareto）。
- `results/seal_maxwidth_scan_20261114.json`。
- 结果文档 docs/1263。

## 7. 边界

- 不改 src/、不改基线、不改默认值（MAX_CLAIM_WIDTH=2.5 不动）、不改 1259 原文。
- 零新带；results/ 只追加。
- 资源：内存 16.48GB ⇒ workers=4；affinity=0xFFFF、BelowNormal；外部进程未碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。