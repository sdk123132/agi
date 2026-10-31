# 跨世界情景记忆迁移正式结果

## 结论

**跨世界正式裁决为 `INDETERMINATE`，没有获得迁移收益证据。** LIFE 记忆确实跨世界召回并否决动作，但主终点 CI 跨过登记收益阈值，且存活保护失败；不能把同世界收益外推为跨世界泛化。

## pilot

- 训练 `640000—640019`，目标 `641000—641019`，20 对。
- 16 个生命在训练段有真实损伤；目标 A1 LIFE 否决 672 次，参与门通过。
- 主终点配对差 1.2939719327839432，配对 SD 3.4984548698023965；按上限冻结正式 240 对。

## 正式结果

训练 `642000—642239`，目标 `643000—643239`，240 个连续生命。训练段双臂动作序列逐生命完全一致，目标段只有 A1 开启 LIFE 召回。

```text
verdict: INDETERMINATE
A0_mean_damage_rate: 8.32492418427328
A1_mean_damage_rate: 8.003181905190553
damage_difference_A0_minus_A1: 0.3217422790827264
damage_difference_ci95: [-0.10672297057377321, 0.8364458870802646]
A0_total_damage_events: 721
A1_total_damage_events: 723
A0_mean_steps: 147.525
A1_mean_steps: 140.3125
steps_difference_A1_minus_A0: -7.2125
steps_difference_ci95: [-13.666666666666666, -0.9583333333333334]
survival_protection_passed: false
A1_total_vetoes: 6288
training_lives_with_damage: 204
all_episode_chains_verified: true
all_memory_chains_verified: true
all_replayed: true
```

主终点 CI 下界 −0.10672297057377321 小于 0.05，上界 0.8364458870802646 大于 0.05，因此损伤收益不可判定；存活差 CI 上界 −0.9583333333333334，下界 −13.666666666666666，跌破 −5 非劣界，存活保护失败。原始损伤事件总数也没有减少（A0 721、A1 723）。

## 审计与边界

- 正式合并摘要：`results/episodic_cross_world_formal_complete/summary.json`。
- 48 个连续五分片；合并时断言训练与目标种子各 240 个、无缺口无重叠。
- 每个生命两段世界，共 960 条正式 episode，全部世界回放通过；所有 episode 链与完整生命记忆链有效。
- 训练段两臂动作序列完全一致，目标段行为差异只来自 A1 的 LIFE 动作召回。
- 生产几何 veto、冻结 checkpoint、记忆配置与 `docs/13` 未改。
- 结果仅适用于无几何反射消融；不证明完整候选有害，也不证明跨世界记忆原理普遍无效。它明确否定了当前实现已经取得跨世界行为收益的说法。

## 最终工程复核

```text
动作记忆变异：3/3 通过
影子记忆变异：5/5 通过
完整测试：288 passed
基线回放：400/400
候选回放：80/80
注册产物：8296 files，0 changed，0 deleted，0 new
文档数字：ALL CONSISTENT
ALL GATES GREEN (5 checks)
```
