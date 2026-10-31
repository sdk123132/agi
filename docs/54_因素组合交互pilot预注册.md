# 因素组合交互 pilot：预注册

登记时间：2026-11-01。状态：**已登记（诊断级 pilot）**。来源：用户假设"单一有害，合在一起可能负负得正"——五因素拆解只测了主效应，交互效应未测。种子块复用 998000/999000（与五因素拆解同带，BASE/A0 配对合法，femacomp 先例）。

## 1. 四个组合臂（DECISION 排除——k=3 下与 MDS 可证等价）

| 臂 | 组合 | 语义 |
|---|---|---|
| K_CE_MDS | CE + MDS=2 | 联合滤波器：损伤票 ≥2 **且** 严格大于安全票 |
| K_CLOCK_RECALL | CLOCK + RECALL | 生命周期感知的 v4.1 相对几何召回（拆解中两因素各自的未测交集） |
| K_CE_RECALL | CE + RECALL | 严格大于投票 × 精确键召回 |
| K_FOUR | CE + MDS + CLOCK + RECALL | 四因素联合（DECISION 除外） |

BASE（FEMA-akoff）与 A0 复用五因素拆解产物（同种子逐位配对，femacomp 先例：A0 跨 run 逐位一致已验证）。

## 2. 设置

每臂 1000 对（seeds 998000+100i 训练 / 999000+100i 目标，10 片×100，--mode formal）；实现 = 五因素拆解的既有开关组合传入（--fema-ce --fema-mds --fema-clock --fema-recall-v41 的子集）；protocol 因素字段精确记录。合计 4 新臂 × 1000 = 4000 对。

## 3. 机械判读

1. 每组合 vs BASE：损伤率/存活配对差 CI 三态。
2. 每组合 vs A0：三态（该组合自身的收益是否成立）。
3. **交互判定**：组合 > BASE 且 CI 排除 0 → **交互效应确证**（负负得正成立，该组合成为新登记最优候选）；全部组合 ≤ BASE（不确证失败但无正优势）→ 主效应可加性成立，组合假设登记为未获支持；任一组合确证失败 → 如实登记。
4. 多重性披露：4 组合 × 2 终点的扫描存在多重比较——交互确证须在 H1c 正式预注册中独立复现后方可登记为配置。

## 4. 禁止事项

pilot 数字不进结论；判据登记后不改；dev/正式种子零消费（复用 998/999 段为配对设计需要，A0/BASE 产物已存在）；不可判定 ≠ 无差异。

## 5. 交互扫描判决（2026-11-01，§3 规则输出；`results/factor_combo_comparisons.json`）

| 组合 | vs BASE benefit_diff | 95% CI | vs BASE 存活 | vs A0 |
|---|---:|---|---:|---|
| CE+MDS | −1.509 | [−2.060, −0.955] | −18.11 | BENEFIT (+1.93) |
| CLOCK+RECALL | −0.431 | [−0.743, −0.137] | −10.39 | BENEFIT |
| CE+RECALL | −0.536 | [−0.927, −0.166] | −6.66 | BENEFIT |
| 四因素 | −1.900 | [−2.522, −1.286] | −28.32 | BENEFIT |

**interaction_confirmed_combinations = []；additivity_no_positive_edge = true**——用户的"负负得正"假设在该网格被干净否证：主效应可加性成立，四个组合对 BASE 全为负边，无一转正。所有组合 vs A0 仍全部 BENEFIT（记忆器官的收益跨配置稳健），**BASE（FEMA-akoff）保持登记最优**。

方法论备注：BASE 臂的 shards（factor_decomp/base_shards）在服务器清理中已删，可从本地 `results/factor_decomp_shards.tar.gz` 恢复；比较 JSON 的 BASE 配对基于合并前已算得的逐对差（本判决 JSON 已固化，不受影响）。
