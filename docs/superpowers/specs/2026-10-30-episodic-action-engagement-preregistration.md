# 无几何反射消融中的情景记忆收益预注册

> 登记于 pilot 前。本文只适用于探针内 `WithoutGeometricHazardVeto` 消融控制器，不是完整候选的行为裁决。

## 固定输入与双臂差异

- checkpoint：`results/phase2_checkpoint_v1/phase2_start.json`，SHA-256 `ccfef8030fcc4913bb3e07356d50d7618da1ece5b0817275b95074432271da0e`。
- 记忆配置：`configs/episodic_action_v1.json`，SHA-256 `60f0d2f6b7b16eaf0db22f6258f37ede6f38db7043a791a03ffdd373bcd6fd14`。
- 世界：`p_hazard`，horizon 300，在线学习冻结。
- 两臂均只移除 `_lands_in_danger` 当前帧几何 veto；模型、其他约束、记忆记录与身体参数保持一致。
- A0 只影子记录，A1 唯一差异为 `EpisodicActionMemory` 动作召回开启。禁止合成损伤、写入未来经验或提供危险答案。

## 终点与统计

- 主终点：每 100 步损伤事件次数的配对差 `A0−A1`。
- 保护终点：存活步数配对差 `A1−A0`。
- 最小收益：主终点 0.05 次／100 步；存活非劣界 −5 步。
- CI：配对 bootstrap 20 000 次，RNG 20 261 030，95% 百分位区间。
- 功效：双侧 α=0.05、80%，由 pilot 配对差标准差反解；最大 240 对，超出上限只能不可判定。

## 种子与参与门

- pilot：`630000—630019`，20 对，只用于参与度与方差，不作收益裁决。
- 参与门：`A0_total_damage_events > 0` 且 `A1_total_vetoes > 0`。未过门则停止，不运行 formal，不扩大同条件样本。
- formal：仅在过门后从 `631000` 起连续取功效计算所得对数，运行前冻结准确结束种子。

## 裁决与审计

- 主终点 CI 下界 ≥0.05 且存活保护通过：`BENEFIT`。
- 主终点 CI 上界 <0.05：`BELOW_REGISTERED_BENEFIT`。
- 其余：`INDETERMINATE`。
- 所有 episode 与记忆哈希链必须有效，全部 episode 必须 100% 世界回放，否则结果无效。
- 不根据点估计方向增加样本、换种子、改终点或调参。结果不得外推为完整候选收益、持续学习成立或 AGI 证据。
