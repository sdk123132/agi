# GLM 接手：跨世界 v4 正式确认

时间：2026-10-30 23:00 后。项目根目录：`C:\Users\MR\Desktop\论文\11_具身自学习AGI`。项目不是 Git 仓库，不要初始化 Git。

## 当前真实状态

**已完成**

- v3 正式 240 对日志的定量错误归因；
- v4 连续生命时钟、非移动／移动分键、身体接触距离带修复；
- 来源分离的跨世界参与门；
- 相关 26 项测试、完整五道门；
- 20 对独立 v4 pilot；
- 相同 20 对种子的 v3 对照与 v4-v3 配对差值；
- 正式实验预注册。

**未完成**

- v4 正式 240 对尚未运行，不能写“正式通过”。
- 三项组件的独立消融尚未做。
- 多世界不变性门控、目标少量校准、效用加权 recall／abstain 只是后续路线，未验证行为收益。

## 必读文件

1. `docs/superpowers/evidence/2026-10-30-cross-world-diagnosis-v4-pilot.md`：根因数字、v4 设计、pilot 与同种子对照。
2. `docs/superpowers/specs/2026-10-30-episodic-v4-formal-preregistration.md`：正式种子、门槛、禁止事项。
3. `docs/22_长期科研路线与今夜攻关.md`：既有长期路线与服务器使用背景。

## 核心结果，不得改写成正式结论

- v3 原正式日志中，错误时钟使训练覆盖率从 13.4771% 降至 5.5330%。
- 可判定的旧否决中 76.1331% 是即时安全动作。
- v4 pilot：损伤差 5.140713353845661，CI [1.2221881446294198, 10.134294229513761]；存活 +34.25 步，CI [0.95, 74.5]。
- 同种子 v4-v3：损伤效应改善 6.695330490995583，CI [1.6104517499708357, 13.247632685733535]；存活 +42.6 步，CI [8.2, 84.2]。
- 以上全部是 pilot／事后同种子对照，不是正式验收。

## 你的任务：只做正式确认，不要重新设计

### 1. 先核对冻结哈希

在项目根目录执行：

```bash
sha256sum \
  src/viability_agi/episodic_action.py \
  src/viability_agi/episodic_action_v4.py \
  src/viability_agi/episodic_shadow.py \
  scripts/episodic_cross_world_v4_probe.py \
  results/phase2_checkpoint_v1/phase2_start.json
```

必须与预注册 §2 一致。Windows 本地使用 Git Bash；服务器使用对应路径。若不一致，停止并记录差异，不得静默跑“正式”。

### 2. 运行独立正式种子

- 训练 `670000—670239`，目标 `671000—671239`。
- 240 对，48 片，每片 5 对，horizon 300，`--mode formal`。
- 输出根目录建议：`results/episodic_v4_formal_shards/`。
- 不要混入任何 pilot、旧 formal、开发变体或不完整目录。

单片命令形状（第 0 片示例）：

```bash
python scripts/episodic_cross_world_v4_probe.py \
  --n 5 \
  --training-seed-start 670000 \
  --target-seed-start 671000 \
  --mode formal \
  --out results/episodic_v4_formal_shards/shard_0
```

第 `s` 片的训练起点为 `670000 + 5*s`，目标起点为 `671000 + 5*s`，`s=0…47`。服务器沿用既有 AC922 并行方式，48 片全部退出成功后才合并。不要为了提高数字而更换种子。

### 3. 合并时必须机器断言

- 恰好 48 片、240 对，种子无缺失、无重复；
- 每对 A0／A1 训练动作序列一致；
- 所有 episode 回放、episode 链、memory 链为真；
- 使用配对生命为统计单位与既有 `paired_bootstrap_ci`；
- 主判据：损伤差 CI 下界 >=0.05 且存活 CI 下界 >=-5；
- `A1_total_transfer_vetoes >0` 才能证明训练来源参与；总否决不能替代；
- 参与门失败不得判 `BENEFIT`；
- 保存每片 summary 哈希、代码／checkpoint 哈希和完整逐对结果。

可复用 `scripts/merge_episodic_v4_pilot.py` 的断言结构，但正式合并必须使用 `--mode formal` 的统计语义、48 片和预注册种子，不得直接沿用 pilot 的 20 对硬编码。

### 4. 正式后验证与报告

```bash
python scripts/run_all_gates.py --replay-extra results/phase1_candidate
```

Windows 本地为：

```bash
.venv/Scripts/python.exe scripts/run_all_gates.py --replay-extra results/phase1_candidate
```

发布原始 summary 与正式报告，明确 `BENEFIT`／`BELOW_REGISTERED_BENEFIT`／`INDETERMINATE`。不要只贴有利点估计。

## 数据目录口径

可用：

- `results/episodic_transfer_diagnosis_v1/`：v3 全量错误归因；
- `results/episodic_v4_pilot_shards/`：4 个完整 v4 pilot 分片；
- `results/episodic_v4_pilot_merged/`：v4 pilot 合并；
- `results/episodic_v3_same_seed_shards/`：4 个完整同种子 v3 对照分片；
- `results/episodic_same_seed_control_merged/`：v3、v4 与差值合并。

禁止混入：

- `results/episodic_cross_world_v4_pilot_20/`：串行超时留下的不完整目录；
- 任何旧 `_fixN`、pilot 或开发变体。

## 正式后才能做的事

- 若正式通过：换一批独立种子做时钟／动作分键／身体接触带消融，分离组件贡献。
- 若正式失败：回到多世界不变性、共享机制＋目标少量校准、效用／abstain 诊断。
- 不允许在同一批正式种子上继续事后修键、换阈值或挑有利生命。

当前最准确的口号是：**根因已定位，v4 pilot 有积极信号，正式确认待完成。** 不得写成“跨世界问题已经正式解决”或“AGI 已成功”。
