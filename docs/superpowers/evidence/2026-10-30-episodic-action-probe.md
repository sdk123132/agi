# 情景记忆动作收益探针结果

## 结论

**本轮没有获得行为收益证据，原因是探针中机制没有发挥作用的机会，而不是证明了记忆无效。**

完整 pilot 的 20 对独立 `p_hazard` 世界中：

- A0／A1 平均存活均为 215.0 步；配对差 0.0，95% CI `[0.0, 0.0]`。
- A0／A1 平均损伤事件率均为 0.0 次／100 步；配对差 0.0，95% CI `[0.0, 0.0]`。
- A1 总否决次数为 0。
- 40 条 episode 哈希链、40 条记忆哈希链全部有效，40/40 动作序列世界回放通过。

补充的既有高损伤族种子 `800—804` 诊断也得到 0 损伤、0 否决、双臂等价。这说明当前冻结候选的几何约束在这些条件下已经避免全部损伤，损伤记忆没有可学习的示例。

## 正式探针处置

未运行正式 240 对世界，未给出 `BENEFIT`、`BELOW_REGISTERED_BENEFIT` 或 `INDETERMINATE` 正式裁决。

停止理由是测量无信息价值：pilot 的主终点在双臂均为零且方差为零，增加同条件世界不能产生损伤经验或召回否决。该决定是对预注册执行计划的偏离，已明确披露；不得把 pilot 的零差写成“记忆无收益”的正式统计结论。

下一步若继续本命题，必须另立能允许损伤发生但不直接泄露答案的探针，并重新预注册，不能修改本轮种子或事后挑选有利条件。

## 工程中断与完成产物

- `episodic_action_pilot_v1`、`v2`、`v3` 和 `part2` 均因单次命令 300 秒上限中断，没有完整 summary，不作为 pilot 统计输入。
- 完成输入仅来自 `part1`（620000—620009）、`part2a`（620010—620014）、`part2b`（620015—620019），合并为 `results/episodic_action_pilot_complete/summary.json`。
- 中断后只做行为等价工程优化：末条日志读取、已写入来源的增量登记、精确键索引。相关单元、重建与行为回归通过。
- `results/episodic_action_engagement_diagnostic_v1/` 只是机制参与度诊断，不属于独立正式证据。

## 可复核命令

```powershell
.venv\Scripts\python.exe scripts\episodic_action_probe.py --mode pilot --seed-start 620000 --n 10 --out results/episodic_action_pilot_part1
.venv\Scripts\python.exe scripts\episodic_action_probe.py --mode pilot --seed-start 620010 --n 5 --out results/episodic_action_pilot_part2a
.venv\Scripts\python.exe scripts\episodic_action_probe.py --mode pilot --seed-start 620015 --n 5 --out results/episodic_action_pilot_part2b
```

合并摘要实测：

```text
pairs: 20
damage_difference_A0_minus_A1: 0.0
damage_difference_ci95: [0.0, 0.0]
steps_difference_A1_minus_A0: 0.0
steps_difference_ci95: [0.0, 0.0]
A0_mean_steps: 215.0
A1_mean_steps: 215.0
A0_mean_damage_rate: 0.0
A1_mean_damage_rate: 0.0
A1_total_vetoes: 0
all_episode_chains_verified: true
all_memory_chains_verified: true
all_replayed: true
```

## 边界

本轮没有改模型接受／回滚、训练预算、冻结世界或 `docs/13`。没有运行七条件、Step B 或持续学习主实验。动作适配器的 F1—F8 机制证据仍成立，但不能外推为外部行为收益。

## 最终复核

```text
动作记忆变异：3/3 项均能抓住机制移除，恢复后测试通过
影子记忆变异：5/5 项均能抓住机制移除，恢复后测试通过
完整测试：278 passed
基线回放：400/400
候选回放：80/80
注册产物：8296 files，0 changed，0 deleted，0 new
文档数字：ALL CONSISTENT
ALL GATES GREEN (5 checks)
```

复核命令：

```powershell
.venv\Scripts\python.exe scripts\episodic_action_mutation_check.py
.venv\Scripts\python.exe scripts\episodic_mutation_check.py
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe scripts\check_registered.py --write
.venv\Scripts\python.exe scripts\run_all_gates.py --replay-extra results/phase1_candidate
```
