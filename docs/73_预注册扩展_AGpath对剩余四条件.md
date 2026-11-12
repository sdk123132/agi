# 预注册（扩展）：AG-path 对剩余四条件

登记：2026-11-02T12:55+08:00。性质：**确认性扩展（配对，七条件收尾）**。**已完成**（2026-11-02T00:07，四条件 RC=0）：七条件表见 **docs/74**。上游：docs/72（path 在 clean / p_dynamics / p_hazard 主判成立）。

## 1. 目的

AG-path 已在三条件确认（主判成立、步数胜 A′）。本扩展在**剩余四条件**上同法跑 path，凑齐七条件剖面，逐条件报告 path−C-TR / path−A′ / 存活，不跨条件合并。

## 2. 臂与种子

- C-TR / A′ / AG 复用；**AG-path（新跑）**。
- 条件与种子（docs/62 验证段，配对同世界）：
  - p_resource_layout 310500–311599（offset 310000）
  - p_vision 330700–331799（offset 330000）
  - p_body 350900–351999（offset 350000）
  - p_scarcity 420000–421099（offset 370000，base 50000）
- n=1100，horizon=300，参数同 docs/71 + `--approach-gate --approach-gate-mode path`。

## 3. 指标（逐条件机械，登记 bootstrap）

- path−C-TR 步差 95% CI（三态）；path−A′ 步差 95% CI（三态）；存活率 C-TR/AG/path/A′；成功率、圈外失败。
- 不设确认性跨条件判据；不合并；不可判定 ≠ 平价（docs/56 口径）。

## 4. 禁止

- 不在验证段上调参；沿用 docs/71 的开发集选型（path 固定，不再改）。
- 不改 C-TR 权重；path 仅动作后处理（路径危险回退）。
- 结果如实登记，不改 docs/62/65/72。

## 5. 产物

`results/h1v2genpath_<cond>/`、`results/h1v2genpath_comparisons_all.json`（七条件）、结果写 docs/74。
