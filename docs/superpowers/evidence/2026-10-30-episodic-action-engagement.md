# 无几何反射消融中的情景记忆正式收益证据

## 结论

**预注册正式探针裁决为 `BENEFIT`。** 在双臂同时关闭当前帧几何危险 veto 的消融控制器中，动作情景记忆显著减少后续损伤，且存活保护通过。

该结论只证明“真实损伤经历 → 同世界同生命召回 → 后续动作收益”这条链路成立；不外推为完整候选收益、持续学习成立或 AGI 证据。

## 独立 pilot

- 种子 `630000—630019`，20 对，未用于正式收益裁决。
- A0 损伤事件 60，A1 损伤事件 56，A1 否决 789，参与门通过。
- 主终点配对差 2.8532874799611316 次／100 步，配对 SD 13.88827230275019。
- 功效公式需求超过上限，因此正式样本按预注册上限冻结为 240 对；样本封顶不自动导致不可判定，仍按 CI 裁决。

## 正式结果

正式种子 `631000—631239`，240 对，horizon 300，冻结在线更新。

```text
verdict: BENEFIT
A0_mean_damage_rate: 9.289576328671142
A1_mean_damage_rate: 6.340648959801333
damage_difference_A0_minus_A1: 2.9489273688698097
damage_difference_ci95: [1.7156799415355528, 4.2613236502238685]
A0_total_damage_events: 739
A1_total_damage_events: 685
A0_mean_steps: 138.77083333333334
A1_mean_steps: 151.35833333333332
steps_difference_A1_minus_A0: 12.5875
steps_difference_ci95: [2.75, 22.379166666666666]
survival_protection_passed: true
A1_total_vetoes: 9866
all_episode_chains_verified: true
all_memory_chains_verified: true
all_replayed: true
```

主终点 CI 下界 1.7156799415355528 高于登记阈值 0.05；存活差 CI 下界 2.75 高于 −5，因此两个收益条件同时满足。

## 审计与产物

- 正式合并摘要：`results/episodic_action_engagement_formal_complete/summary.json`。
- 24 个连续十分片均完成；合并时断言 240 个种子恰好覆盖 `631000—631239`，无缺口、无重叠。
- 480 条正式 episode 均世界回放通过；480 条 episode 链与 480 条记忆链全部有效。
- pilot 合并摘要：`results/episodic_action_engagement_pilot_complete/summary.json`。
- 探针只新增 `WithoutGeometricHazardVeto` 子类；生产 `candidate.py`、冻结 checkpoint、记忆配置与 `docs/13` 未改。

## 可复核命令

```powershell
.venv\Scripts\python.exe scripts\episodic_action_engagement_probe.py --mode pilot --seed-start 630000 --n 5 --out results/episodic_action_engagement_pilot_part1
.venv\Scripts\python.exe scripts\episodic_action_engagement_probe.py --mode formal --seed-start 631000 --n 10 --out results/episodic_action_engagement_formal_part01
```

其余分片按连续种子运行；所有统计以合并摘要为准，不能把单个分片的标签当作正式结论。

## 最终工程复核

```text
动作记忆变异：3/3 通过
影子记忆变异：5/5 通过
完整测试：283 passed
基线回放：400/400
候选回放：80/80
注册产物：8296 files，0 changed，0 deleted，0 new
文档数字：ALL CONSISTENT
ALL GATES GREEN (5 checks)
```
