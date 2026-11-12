# docs/85 预注册：p_dynamics / p_hazard 大样本（n=3000）存活确认

登记：2026-11-02T16:20+08:00。性质：**确认性（大样本，加功效）**。上游：docs/84（clean n=3000 存活超越成立 +3.70pp pass）、docs/79/81（两轮 n=1100 存活对反射"正但不显著"）。

## 动机

- 三条件两轮 n=1100 中，p_dynamics / p_hazard 的 path−A′ 存活点估计均为正（p_dyn +2.18/−0.55；p_haz +1.45/+1.36），但均不可判定。
- clean 加功效到 n=3000 后从 ind 变为 pass（+3.70pp [1.80,5.60]），提示 n=1100 是功效不足而非无效应。
- 本实验对剩余两个可存活条件做同法大样本确认，补齐三条件大样本表。

## 设计

- **臂**：C-TR（constraint+table_reflex）、A′（零学习反射）、C-TR+AG-path。口径与 docs/62/83 完全一致（checkpoint neural_train_mlp_v5、horizon 300、memory-tau 150、trip-gate 2.0、approach-gate path）。
- **段**：
  - p_dynamics：seed-offset **610000–612999**（n=3000）
  - p_hazard：seed-offset **620000–622999**（n=3000）
  - 均与已用段（pilot 992xxx、docs/62 段、994600–995699、996000–997099、998800–999899、clean 600000–602999）无重叠。
- **预注册主判**（每条件）：
  1. 主：path−A′ 存活差 CI95 排除 0 且为正 → "存活超越反射成立"；
  2. 副：path−C-TR 存活差、path−A′ 步数差（预期 pass，作稳健性检查）。
- **决策规则**：若主判成立 → 与 clean 并列写入总账为稳健存活超越；若仍 ind → 如实记"该条件下存活效应 ≤ n=3000 可检测下限"，不再宣称、不再无限加样本。

## 结果登记（实验后填写）

- 见 docs/86。
