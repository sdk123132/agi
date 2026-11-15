# docs/1277 — 预注册：headroom bin coverage 洞机制诊断（lost 转移分类，seal carve 对比 1241，两带）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 21:1x）
- 线：chain（因果认证线）
- 上游：docs/1271（headroom bin errors 降 94% 但 stage6 coverage 塌 30%）；docs/1241（fine 粮余 coverage 塌 100% seal carve）；docs/1255（seal 修复三静态条件否证）
- 性质：scripts 层离线诊断（复用 1271 headroom 装置 + 1241 lost 分类方法），零新带零 src。
- 授权：owner 本会话直接确认放权（D-2026-11-14-01）后推进。

## 1. 科学问题

1271 headroom bin errors 降 94%（重大正结果），但 stage6 coverage 塌 30%（cov_ratio 0.699），stage6b 保持（0.984）。**coverage 洞机制是什么？** 1241 证 fine 粮余 coverage 塌 100% 是 seal carve 副作用。headroom bin 的 coverage 塌是否同机制（seal carve），还是 headroom 特有（如 headroom 子边退役留永久 carve）？这决定 headroom bin 采纳的 coverage 修复方向。

## 2. 装置（复用 1271 + 1241 方法）

- 复用 headroom_bin_experiment（HEAD_VOCAB 注入油不低于 90/95/99，BANDS/load_trans）。
- 两带：stage6（2204700）/ stage6b（2204900），fit 60 / val 40。
- 两臂：baseline_full / headroom_bin（同 1271）。
- 对每个 lost forage 转移（baseline predict≠None 且 headroom predict=None），分类 headroom 链 forage active claims（1241 方法）：
  - **C1_headroom_out_of_bin**：headroom 谓词满足数=0（能量落所有 headroom bin 之外，理论上不应发生因 90/95/99 覆盖）。
  - **C2_seal_carve**：when 全真但被 exception carve（when_satisfied=0 且 carve_blocked>0）。
  - **C3_other_cond_missing**：when 不全真且非 carve（when_satisfied=0 且 carve_blocked=0）。
  - **C4_other**：when_satisfied>0 但 predict=None（异常）。
- 记录：lost 数、四类计数/占比、carve_blocked 分布、headroom claims 的 exceptions 数。

## 3. 判词树（冻结，主分类按 stage6 lost 占比）

- **D1_seal_carve_dominant**：C2_frac ≥ 0.5 ⇒ headroom coverage 洞同 1241 机制（seal carve），修复方向同 seal 张力（1255 三静态条件否证，须新机制或接受代价）。
- **D2_headroom_specific**：C1_frac ≥ 0.5 ⇒ headroom 特有（bin 覆盖问题），须调 headroom bin。
- **D3_other_cond_dominant**：C3_frac ≥ 0.5 ⇒ 其他条件缺失主导。
- **D4_mixed**：无单一 ≥ 0.5 ⇒ 混合。
- **D5_device_drift**：baseline forage_err 偏离 1271 >10% ⇒ 装置漂移。

## 4. 可行性三件套

1. **效应量与分辨率**：stage6 lost ≈ 3364−2352=1012（1271），分辨率=逐转移分类。
2. **地板效应**：lost>0（stage6 coverage 塌）；stage6b lost ≈ 49（小样本对照）。
3. **先验与真值距离**：1241 fine 粮余 100% seal carve；headroom bin 同用 seal ⇒ 先验 C2 主导（D1）。核心可证伪点：C2_frac 是否 ≥0.5。

## 5. 制度补丁六条核对

- ①判词树确认分支可达：D1–D5 非空设。
- ②分母非零：lost>0。
- ③无恒保守扰动：离线诊断。
- ④口径无自加约束：复用 1271 同装置同词汇；分类同 1241 方法。
- ⑤oracle 天花板：非 oracle。
- ⑥headline 不超证据：两带本装置；stage6b 小样本；诊断非修复。

## 6. 预期产物

- `scripts/headroom_coverage_diag.py`（复用 1271 + 1241 分类）。
- `results/headroom_coverage_diag_20261114.json`。
- 结果文档 docs/1278。

## 7. 边界

- 不改 src/、不改默认值、不改 registered_*、不改 1271/1241 原文。
- 零新带（复用 Stage6/6b 日志）；results/ 只追加。
- 资源：内存 15.67GB ⇒ workers=4；affinity=0xFFFF、BelowNormal；外部进程未碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。