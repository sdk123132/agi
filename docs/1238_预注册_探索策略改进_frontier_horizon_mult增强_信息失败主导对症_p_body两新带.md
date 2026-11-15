# docs/1238 — 预注册：探索策略改进（frontier_horizon_mult 增强，信息失败主导对症，p_body 两新带）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 17:1x；落盘前已验 `docs/1238_*` 唯一，游标 1237）
- 线：主线（算法存活线）
- 性质：**scripts 层对照实验**（frontier_horizon_mult 既有参数，默认 1.0 逐位一致；新机制默认关 flag 符合硬规则 1）。src/ 不改、不改默认值；**两独立新带**（6200000/6300000，grep 内容级核实空闲，避开 funnel 预留 6000000/6100000）。
- 授权：owner 本会话直接确认放权生效；新带分配与 scripts 层实验属放权范围。
- 前置：docs/1235（T1 信息失败主导 60.8%，pure_info 命 rest_frac 0.496 探索腿不足，info_never 食物 x 中位 12.87 远离出生点）、1215（461/533 发现/预算锁死）。
- 装置：`scripts/explore_horizon_experiment.py`（新建）；产物 `results/explore_horizon_6200000_20261114.json`、`results/explore_horizon_6300000_20261114.json`。

## 1. 问题（1235 信息失败主导的对症改进）

1235 证 p_body 死命 60.8% 是纯信息失败（关键食物从未发现），pure_info 命 rest_frac 0.496（探索腿不足），info_never 食物多在远处（x 中位 12.87）。**改进方向＝增加探索倾向（增远处覆盖），非路由重排**。

**干预点**（读码确认）：`frontier_horizon_mult` 拉伸 frontier 探索票视野（value = _gross × frontier_horizon_mult − _fprice），增大 ⇒ frontier 价值升高 ⇒ 更倾向探索 vs harvest/rest。默认 1.0 逐位一致（docs/532），是干净的探索干预点。

## 2. 装置（三臂对照，p_body 两新带）

- **世界**：perturbed_world('p_body', seed + offset)，80 种子（900–979）× 2 带（offset 6200000/6300000），HORIZON=300。
- **三臂**（均 v0.16 显式配置 KBTriggerAgent miss3w100|multi2 k_b=3 + V015，唯一变量＝frontier_horizon_mult）：
  - **base**：frontier_horizon_mult=1.0（v0.16 基线）。
  - **h15**：frontier_horizon_mult=1.5（探索增强 50%）。
  - **h20**：frontier_horizon_mult=2.0（探索增强 100%）。
- 每命记：alive/steps/meals/gained/moves_total/rest_steps/forage_steps + **discovered**（发现资源数）/coverage_end。
- **信息失败代理指标**：discovered（发现资源数，越多⇒信息失败越少）+ coverage_end。
- workers ≤ 4（内存 8.25GB）；按 `(arm, seed)` 排序归约；affinity=0xFFFF、BelowNormal。

## 3. 判据（先写死，执行前落盘；完全划分）

主端点 alive（存活数/80）。令 A_base / A_h15 / A_h20 为三臂存活数（每带），D 为 discovered 均值。

- **V1「探索增强有效」**：max(A_h15, A_h20) ≥ A_base + 4（存活≥+5pp）**且** 配对 bootstrap 95% CI 下界 > 0 **且** D_enhanced > D_base（发现增）⇒ 探索增强降信息失败提存活。
- **V2「探索增强有害」**：max(A_h15, A_h20) ≤ A_base − 4 且 CI 上界 < 0 ⇒ 探索增强降存活（探索耗预算）。
- **V3「无差异」**：CI 跨 0 或 |ΔA| < 4 ⇒ 探索增强无存活效应。
- **V4「发现增但存活不增」**：D_enhanced > D_base 但 ΔA 不显著 ⇒ 探索增发现但未转化为存活（预算/路由约束）。
- **V5「地板/装置失败」**：base 臂存活与 v0.16 已知偏差>10% 或 frontier_horizon_mult 未生效（三臂 discovered 全同）⇒ 不出结论。

**完全划分**：按 ΔA + CI + D 落 V1–V4，装置失败 V5。
**跨带规则**：两带同 verdict ⇒ 确立；不同 ⇒ 带依赖方向性（硬规则 3）。

## 4. 可行性三件套 + 制度补丁六条自查

- **效应量与分辨率**：p_body base 存活 ~3/80（1212 注册带）但新带可能不同；V1 阈 +4/80=5pp，n=80 配对足够。
- **地板效应**：V5（base 偏差/参数未生效）硬门。p_body 是 knife-edge 世界（存活低），有测量对象。
- **先验与真值距离**：frontier_horizon_mult 是既有参数（非拟合）；discovered/coverage 是代理自身记账；不读世界真值喂代理。

**制度补丁六条**：
1. **确认分支可达**：V1（增存活）/V2（降）/V3（无）/V4（发现增存活不增）均可达。✓
2. **分母非零**：n=80>0。✓
3. **变异集无恒保守扰动**：三臂真实 horizon_mult 差异（1.0/1.5/2.0）。✓
4. **口径无自加约束**：alive 用同口径。✓
5. **oracle 天花板先核被支配**：无 oracle 判据（存活对照），不适用。✓
6. **headline 不超证据**：探索增强有效 ≠ 信息失败完全解决；p_body 本装置；frontier_horizon_mult 是探索倾向非保证发现。✓

## 5. 边界

- **不改 src/**（frontier_horizon_mult 既有参数）、不改基线、不改默认值（默认 1.0）。
- **不改** docs/1235/1215 原文（硬规则 4）。
- **新带**：6200000/6300000（grep 内容级核实空闲，避开 funnel 预留），登记 band_algorithm。
- 资源：内存 8.25GB（workers=4）、affinity=0xFFFF、BelowNormal；外部进程未碰。