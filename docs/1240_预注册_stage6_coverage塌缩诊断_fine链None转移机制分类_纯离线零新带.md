# docs/1240 — 预注册：stage6 coverage 塌缩诊断（fine 链 None 转移机制分类，纯离线零新带）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 17:3x）
- 线：chain（因果认证线）
- 上游：docs/1237（细化 bin forage errors 大降 79%/57%，但 stage6 coverage 塌 V3 / stage6b 不塌 V1，带依赖）
- 性质：**纯离线诊断**（重放 Stage6/6b 两带既有日志，零新世界、零新带、src/ 只读）
- 授权：owner 本会话直接确认放权（D-2026-11-14-01）后推进；scripts 层诊断脚本。

## 1. 科学问题

1237 发现细化粮余 bin 大幅降 forage errors（两带稳健），但 stage6 带 forage_coverage 从 3364 塌到 2368（−996，cov_ratio 0.704），stage6b 几乎不塌（3087→3073）。**coverage 塌 = fine 链对更多 forage 转移 predict 返回 None（不预测）**。

本诊断回答：**这 996 个「coarse 预测但 fine 不预测」的 forage 转移，落入无 claim 区域的机制是什么？** 是粮余 bin 边界外、其他条件缺失、还是 seal carve 副作用？这决定下一步改进方向（补 bin / 放宽 max_width / 修 seal）。

## 2. 装置（复用 1237，读码已核实）

- 复用 `scripts/fine_grain_bin_experiment.py` 的 BANDS/load_trans/FINE_VOCAB/run_arm 逻辑（import 复用，不重写）。
- 两带：stage6（logs/stage6_2204700/global，2204700）、stage6b（logs/stage6b_2204900/global，2204900），各 fit 60 / val 40。
- 两臂：coarse（full vocab）/ fine（full + 10 细化粮余谓词，cut 5/15/30/45/60）。
- predict=None ⇔ matching 空 ⇔ 无 active forage claim 满足 applies（when 全真且无 exception 命中）。
- 对每个 lost forage transition（coarse predict≠None 且 fine predict=None），分类 fine 链 forage active claims：
  - **when_satisfied** = when 全 holds 的 claims 数；
  - **carve_blocked** = when 全真但被 exception carve 掉的 claims 数；
  - 粮余 = `P._nearest_resource_remaining(tr.pre)`；fine 粮余谓词（10 个）满足数。

## 3. 互斥分类（每个 lost transition 一类）

- **C1_liang_out_of_bin**：粮余为 None，或 fine 粮余谓词满足数=0（粮余落所有 bin 之外）。
- **C2_seal_carve**：when_satisfied=0 且 carve_blocked>0（有 claim when 全真但全被 seal carve 掉）。
- **C3_other_cond_missing**：when_satisfied=0 且 carve_blocked=0（无 claim when 全真，且非 carve）。
- **C4_other**：when_satisfied>0 但 predict=None（逻辑异常，装置自检捕获）。

## 4. 判词树（冻结，主分类按 stage6 lost 占比）

- **V1_liang_boundary_dominant**：C1_frac ≥ 0.5 ⇒ 粮余 bin 边界主导（须补 bin / 调 cut）。
- **V2_other_cond_dominant**：C3_frac ≥ 0.5 ⇒ 其他条件缺失主导（细化粮余子边 when 更 specific，其他条件如距离/油量不匹配；改进方向 max_width 交互或补其他谓词）。
- **V3_seal_carve_dominant**：C2_frac ≥ 0.5 ⇒ seal carve 副作用主导（细化子边 carve 父边致覆盖丢失；改进方向 seal 策略）。
- **V4_mixed**：无单一 ≥ 0.5 ⇒ 混合（须分项报）。
- **V5_device_drift**：coarse forage_errors 偏离 1237 报告 >10%（装置重放漂移，诊断无效）。

**跨带对照**：stage6b lost 仅 14（不塌），同分类作对照——若 stage6 主因在 stage6b 占比低，证带依赖机制。

## 5. 可行性三件套

1. **效应量与分辨率**：stage6 lost=996（足够分类统计），stage6b lost=14（对照样本小，只作方向性参照不下强结论）。分类分辨率：互斥四类 + 粮余分位数。
2. **地板效应**：若 lost=0（无塌缩）则诊断无对象——但 1237 已测 stage6 lost=996>0，非地板。stage6b lost=14 接近地板，对照结论须标「小样本」。
3. **先验与真值距离**：**关键先验**——fine 粮余谓词（低于 5/15/30/45/60 + 不低于 5/15/30/45/60）覆盖完整：任意粮余≥0 必落某 bin（<5 或 ≥5），粮余 None 仅当无可见资源。故 **C1 理论预期≈0**（除非无粮可见）。若 C1 实测显著>0 须查装置；若 C1≈0 则否证「粮余超界」假设，指向 C2/C3。这是本诊断的核心可证伪点。

## 6. 制度补丁六条核对

- ①判词树确认分支可达：V1–V4 按占比可达，V5 自检；C1≈0 先验下 V2/V3 最可能，分支非空设。
- ②分母非零：lost>0 才分类（stage6=996）；frac 分母=lost，lost=0 时标 N/A。
- ③无恒保守扰动：本诊断非扰动实验，是机制分类，无此风险。
- ④口径无自加约束：复用 1237 同口径（同日志同 vocab 同 fit/val），无新增约束。
- ⑤oracle 天花板：本诊断非 oracle 比较，无此风险。
- ⑥headline 不超证据：只报 stage6/6b 两带本装置；stage6b 小样本对照标局限；不推广「coverage 塌缩普遍机制」。

## 7. 预期产物

- `scripts/stage6_coverage_diag.py`（import 复用 fine_grain_bin_experiment，纯离线）。
- `results/stage6_coverage_diag_20261114.json`（per_band：lost 数、四类计数与占比、粮余分位数、when_satisfied/carve_blocked 分布、lost 样本 30）。
- 结果文档 docs/1241（判词 + 机制 + 下一步方向）。

## 8. 边界

- 不改 src/（REGISTRY 运行时注入沿用 1237）、不改基线、不改默认值、不改 1237 原文（硬规则 4）。
- 零新带（复用 Stage6/6b 日志）；results/ 只追加新诊断产物。
- 资源：内存 7.64GB ⇒ workers=2；affinity=0xFFFF、BelowNormal；外部进程未碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。