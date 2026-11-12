# docs/86 复现（大样本 n=3000）：p_dynamics / p_hazard 存活超越反射成立

上游：docs/85 预注册。执行：2026-11-02，三臂齐跑，段 p_dynamics 610000–612999、p_hazard 620000–622999（与所有已用段无重叠）。数据：`results/rep4_comparisons.json`（logs：`results/rep4_{ctr,aprime,path}_{p_dynamics,p_hazard}/`）。

## 主判结果（n=3000/臂）

| 条件 | 对比 | 步差 | 三态 | 存活差 | CI95 | 三态 |
|---|---|---:|---|---:|---|---|
| p_dynamics | path−C-TR | +23.408 | **pass** | +5.33pp | [+4.03,+6.60] | **pass** |
| p_dynamics | **path−A′** | **+11.731** | **pass** | **+2.33pp** | **[+0.88,+3.75]** | **pass** |
| p_hazard | path−C-TR | +8.051 | **pass** | +1.33pp | [+0.30,+2.40] | **pass** |
| p_hazard | **path−A′** | **+12.641** | **pass** | **+2.32pp** | **[+1.18,+3.45]** | **pass** |

存活率（C-TR / path / A′）：
- p_dynamics：6.43% / **11.77%** / 8.90%（path 成功率 0.912）
- p_hazard：5.53% / **6.87%** / 4.40%（path 成功率 0.906）

## 判定（按 docs/85 决策规则）

1. **两条件主判均成立**：path−A′ 存活差 CI95 排除 0 且为正 → **"存活超越反射"在 p_dynamics、p_hazard 上均确认**。
2. 副判同样全 pass：path 显著优于 C-TR（步数+存活），步数显著胜 A′。
3. 与 docs/84（clean +3.70pp pass）合并：**三个可存活条件在大样本下全部确认存活超越零学习反射 A′**。

## 与两轮 n=1100 的关系

| 条件 | n=1100 旧段 | n=1100 新段 | n=3000 |
|---|---|---|---|
| clean | +4.55pp (pass) | +2.09pp (ind) | **+3.70pp (pass)** |
| p_dynamics | +2.18pp (ind) | −0.55pp (ind) | **+2.33pp (pass)** |
| p_hazard | +1.45pp (ind) | +1.36pp (ind) | **+2.32pp (pass)** |

→ n=1100 的"不可判定"确系**功效不足**：真实效应约 +2~4pp，CI 宽约 ±2pp，n=3000 后稳定可判定。p_dynamics 新段 −0.55pp 属抽样波动（n=3000 下 +2.33pp 显著为正）。

## 效应量画像（三条件大样本）

- 存活超越幅度：clean +3.70pp > p_dynamics +2.33pp ≈ p_hazard +2.32pp。
- 相对幅度：clean +15.5%（27.6/23.9）、p_dynamics +26.2%（11.8/8.9）、p_hazard +56.4%（6.9/4.4）——**越难的条件相对提升越大**。
- 步数优势 6/6 维持（本实验 +11.7/+12.6，此前四轮 +10.0~+16.1）。

## 诚实边界

- 三个地板条件（p_vision/p_body/p_scarcity）仍为世界受限（docs/75），存活≈0，不适用本结论。
- p_resource_layout 为真平价（docs/63），不适用。
- 大样本段均为独立新段，无 cherry-picking；预注册在先（docs/83/85）。

## 结论

**C-TR+AG-path 在全部三个可存活条件上，经 n=3000 大样本独立段确认：步数与存活均显著超越零学习反射 A′，并显著优于原 C-TR。** 这是 H1-v2 超越线的最终形态。
