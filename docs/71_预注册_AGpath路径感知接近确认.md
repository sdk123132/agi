# 预注册：AG-path（路径感知接近）确认实验

登记：2026-11-02T11:50+08:00。性质：**确认性（dev/test split）**。**已完成**（2026-11-01T23:13，三条件 RC=0）：主判成立，见 **docs/72**。上游：docs/66（残留）、docs/65（AG）、docs/70（AG+ 失败：危险"附近"回退太粗）。

## 1. 假设与开发证据

AG+ 失败在"危险在附近就回退"太粗（p_dynamics 到处是危险 → 频繁退回低效 forage，圈外失败 13734）。**AG-path** 改为：只有当可见危险**落在去资源的直线上**（点到线段距离 ≤ r）时才回退 agent 原动作，否则接近。

开发集（p_dynamics 992600–992899，n=300，**与验证段不重叠、不用于结论**）：
- AG 8.00%（24/300），mean 152.8；
- **AG-path 10.67%（32/300），mean 168.1**；
- reflex_fallback 0.2/0.3 与 AG 持平，0.4/0.5 更差（已排除）。

→ path 是唯一在开发集上同时抬存活与步数的变体。

## 2. 臂与种子

- C-TR（复用）、A′（复用）、AG（复用 docs/65）、**AG-path（新跑）**。
- 条件：p_dynamics（主）、clean（回归）、p_hazard（回归）。
- 种子：docs/62 验证段（clean 300000–301099、p_dynamics 320600–321699、p_hazard 340800–341899），n=1100，horizon=300；参数同 docs/64 + `--approach-gate --approach-gate-mode path`。

## 3. 判据（登记后不改）

1. **主判据**：p_dynamics (AG-path − AG) **存活配对差 95% CI 下界 > 0**（严格更多存活）；且 (AG-path − A′) 步差 CI 覆盖 0 或为正（不劣于反射）。
2. **回归保护**：p_hazard、clean 的 (AG-path − C-TR) 步差 CI 上界 **不得 < 0**。
3. **机制**：p_dynamics 觅食成功率 ≥ 0.90、圈外失败 ≤ 3000。
4. 三态/CI 用登记 bootstrap（20000，percentile）；无事后校正。

## 4. 禁止

- 不在验证段上调参；开发集结论不写入判决。
- 不改 C-TR 权重；AG-path 仅动作后处理（路径危险回退）。
- 主判为负/不可判定则如实登记，不改判据。

## 5. 产物

`results/h1v2genpath_<cond>/`、`results/h1v2genpath_comparisons.json`、结果写 docs/72。
