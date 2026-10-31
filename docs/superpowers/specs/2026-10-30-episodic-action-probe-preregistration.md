# 情景记忆动作收益探针预注册

> 登记时间：pilot 运行前  
> 条件：仅 `p_hazard`；候选 checkpoint 冻结；禁止在线更新与参数调优

## 固定输入

- 起点：`results/phase2_checkpoint_v1/phase2_start.json`，SHA-256 `ccfef8030fcc4913bb3e07356d50d7618da1ece5b0817275b95074432271da0e`。
- 记忆配置：`configs/episodic_action_v1.json`，SHA-256 `60f0d2f6b7b16eaf0db22f6258f37ede6f38db7043a791a03ffdd373bcd6fd14`。
- horizon 300；A0 只影子记录，A1 唯一差异为动作召回开启。
- 主终点：每 100 步损伤事件次数的配对差 `A0−A1`。
- 保护终点：存活步数配对差 `A1−A0` 的 95% CI 下界不得小于 −5 步。
- 最小收益：主终点均值至少 0.05 次／100 步。
- CI：配对 bootstrap 20 000 次，固定 RNG 20 261 030，95% 百分位区间。
- 功效：双侧 α=0.05、80%，正态近似由 pilot 配对差标准差反解；最大 240 对世界。超过上限只能判不可判定。

## 种子隔离

- pilot：`620000—620019`，20 对，只用于估计方差与检查审计，不作正式收益裁决。
- formal：从 `621000` 起连续取 pilot 功效计算所得对数，正式运行前把准确结束种子写入冻结文件。
- 两段互不重叠，也不属于阶段 1、Step A 或保留的 Step B `410000—410079` 段。

## 裁决

- 主终点 CI 下界 ≥0.05 且存活保护通过：`BENEFIT`。
- 主终点 CI 上界 <0.05：`BELOW_REGISTERED_BENEFIT`。
- 其余：`INDETERMINATE`。
- 所有 episode 与记忆哈希链必须有效，全部 episode 动作序列必须 100% 世界回放；否则结果无效。
- 不根据点估计方向增加样本、改种子、改主终点或调记忆参数。
