# 354 结果：两份底账补齐且逐值可复现；policy 对象已落盘

- 日期：2026-11-09 09:20
- 类型：**预注册结果（补账）**
- 预注册：`docs/353`；产物：`results/axisA_policy_set_seeds_20261109.json`、`results/p3_within_block_seeds_20261109.json`、`configs/policy_axisA_v1.json`

## 1 结果

| 项 | 值 |
|---|---|
| 重跑命数 | 256（策略组：P0/P3 各 128）+ 256（块内配对：B40/B60 各 128） |
| 聚合复现 | **mismatches = 0**（P0 train 0.3594、P3 train 0.5625；B40 +0.031、B60 +0.047，与原 JSON 逐值相等） |
| 新文件行数 | 256 / 256（含 `seed/arm/alive/meals50`） |
| 守卫复检 | 两份新文件 **4/4 PASS**（含 `field: seed_rows anywhere=True`） |

判决：**C1/C2/C3 全部成立 → 底账补齐且可复现**（按 docs/353 §3 第 1 条）。

## 2 可写对象落地（docs/336 §4 五条检查）

`configs/policy_axisA_v1.json`：

- **可写字段**：`plan_full_lo`（bool）、`plan_min_lo`（bool）、`rest_floor`（bool），每个都注明引擎参数与证据来源；
- **选择状态**：`plan_full_lo` = 未采纳（docs/351：方向稳、量级低于 MDD）；`rest_floor` = 拒绝（同一目标下 0.562 → 0.125）；
- **archive**：两条记录（baseline 0.582、P3 0.707，均训练分，来源 `results/axisA_variance_20261109.json`）；
- **五条检查**：可写对象已命名 / 反馈来自真实世界 / 版本+分数落盘 / 下一轮从 archive 最优启动 / 训练留出分离。

## 3 覆盖了什么、没覆盖什么

覆盖：两轮实验的逐命底账（共 512 行）；聚合逐值复现；守卫复检；policy 对象与 archive。

没覆盖：docs/340 的另外三个策略（P1/P2/P4）的逐命底账——本轮回填只覆盖 P0/P3 两臂（其余三个策略的构造函数参数不同，需各自定义，本轮没做）；`sense_long` 的底账；archive 的自动选择逻辑（只是静态记录）。

## 4 这不能证明什么

- **不产生新证据**：聚合与原文件逐值相同，P3 仍未采纳。
- **不补齐 F97 全部债**：只补了这两轮；docs/325 盘点的 61 份仍缺。
- **policy.json 不是学习器**：只是可写对象的声明 + 静态 archive。
- **不改 docs/340/350 的原文件**。
