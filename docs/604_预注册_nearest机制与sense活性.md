# 604 预注册：nearest 的机制（sparse_mid）与它在 sense_long 是否活着

- 日期：2026-11-17 20:00
- 类型：**预注册**（机制 + 活性探针，跑前写死；跑完只按 §3 判）
- 上游：docs/603（sparse_mid 采纳 nearest +0.1406）、docs/580（sense_long 对 cells 是 no-op）
- 判决词来源：`configs/policy_axisA_v7.json#verdict_vocabulary`

## 1 两件事

1. `sparse_mid` 的 `nearest` 收益是不是也来自**采集频率**（mid6/short6/sparse_8/sparse_short 都是）；
2. `nearest` 在 `sense_long` 是否**改变行为**（cells 在那里是 no-op，0.000）。

## 2 设计（一次跑完）

| 族 | 带 | 块 | 臂 |
|---|---|---|---|
| `sparse_mid` | `1212000` | 12 × 8 种子 | value / nearest:0.10 |
| `sense_long` | `1213200` | 12 × 8 种子 | value / nearest:0.10 |

合计 2 × 12 × 8 × 2 = **384 命**，并发 6。带号已 grep：0 命中。

每命记录：存活、`meals/100`、`gain/meal`、`dist/100`、动作序列（算不同率）。

## 3 判据（方向写死）

**G1**：两族 value 存活 ∈ [0.15, 0.85]。

**M1 机制成立（sparse_mid）**：`meals/100(nearest) − (value)` 的 CI **下界 > 0** 且 ≥ **0.5 餐/百步** → 与其它四族同机制。

**M2 sense 活性**：`nearest` 与 value 的动作不同率 ≥ **0.05** → 规则在 sense 活着（可进一步测效应）；< 0.05 → no-op，与 cells 同，登记“该族无选择余量”。

**S1 描述**：`sense_long` 的存活差只报数（12 块），不据此采纳。

**MDE**：12 块、SD≈0.0618 → 0.039（仅对 S1 参考）。

**预期剂量**：sparse_mid 的 `meals/100` 差 +2…+8；sense 的动作不同率 0（若 no-op）或 >0.3（若活）。

## 4 替代解释（必列）

- `nearest` 的机制可能与 `cells` 不同（它按距离选，可能“吃得更近”而非“更频”）。
- sense 的 no-op 可能只是 margin 0.10 在该族不触发，而非无余量。
- 12 块、每族 96 命，率噪声大于 589 的 12 块 × 384 命。

## 5 这不能证明什么

- 不证明 nearest 在其它族有效；不改 534–603 的任何数字与结论。
