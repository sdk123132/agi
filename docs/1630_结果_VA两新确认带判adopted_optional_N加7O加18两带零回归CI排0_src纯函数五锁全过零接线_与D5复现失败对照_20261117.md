gaps_considered: none

> **编号**：1630（承 1627 采纳预注册）。
> **性质**：结果文档。判 **S1_adopted_optional**。**D1 替代 V-A 采纳成立（可选件形态）。**

# 1630 — 结果：V-A 两新确认带判 **S1_adopted_optional**——N +7／O +18、**两带零回归**、CI 均排 0；src 纯函数落地五锁全过、零接线

- 日期：2026-11-17（真实本机日期）
- 预注册：docs/1627
- 产物：`results/va_confirm_1627.json`（N/O 各 200 命 × 2 臂 = 800 命）、`tests/test_out_energy_guard_contract.py`（5 锁）
- 授权：D-2026-11-17-03 ②

---

## 一、判词

**`S1_adopted_optional`**（两带 CI 排 0 且零回归 ＋ 五锁过）。

| 带 | 种子 | net | gained | lost | CI | 排 0 |
|---|---|---|---|---|---|---|
| **N** | 6700000–6700199 | **+7** | 7 | **0** | [+0.015,+0.065] | ✅ |
| **O** | 6750000–6750199 | **+18** | 18 | **0** | [+0.055,+0.130] | ✅ |

**确认带（N/O）独立于发现带（J/K，1624）**，且**零回归特征复现**（J/K 也是 lost 0）。**这是普适增益，不是带过拟合**——与 D5 R1only（1629 新带复现失败）形成对照。

## 二、src 落地（硬规则 1，默认关零接线）

`src/viability_agi/chain/mechanism.py` 增：
- `OUT_ENERGY_GUARD = False`、`OUT_GUARD_MARGIN_DEFAULT = 10.0`；
- 纯函数 `out_walk_energy_ok(energy, dist, max_move, passive, move_cost, margin)`，语义与 scripts 守卫 verbatim 一致（`proj = energy − ceil(dist/max_move)·(passive+move_cost)`，`proj ≤ margin` 时拒绝）。

**五锁全过**：
- K1 默认关＋**src 内除定义外零调用**（grep 级断言）⇒ 默认行为不可能变；
- K2 与 scripts 守卫在 75 组网格上判定逐位一致（含 proj==margin 边界）；
- K3 margin 单调；K4 边界（proj==margin 拒绝、dist=0 ⇒ proj=energy）；K5 变异（≤改<）可检出。

**一处编辑自伤已修**：插入 src 函数时误吞 1617 注释首行，已补回（只注释，无语义影响）。

## 三、采纳形态（预声明，不放大）

- **默认关可选件**：scripts `InvariantChainAgent(out_energy_guard=True, out_guard_margin=10.0)` 为推荐显式配置；src 纯函数供未来接线。
- **不切换任何默认值**；**不接线 src 决策路径**；**不外推 p_body/stage13**。
- AGENTS.md 硬规则 1 增「D1 替代 V-A 可选件」行（见收口）。

## 四、边界

1. 装置限定 `InvariantChainAgent`＋`make_world` 单相位 n_poly=32。
2. **V-B 仍不采纳**（1624：15 条回归、CI 含 0）；本件只采纳 V-A。
3. 确认带净 +7/+18（200 命尺度）与发现带 +10/+12 同量级，**无衰减**⇒ 稳健。
4. 零漂移：装置同 1624（已验 K1 对账 20/20），本件未另跑，如实注明。

## 五、与 D5 的对照（方法论）

**同一天、同一套纪律，两个候选两种命运**：V-A 新带确认成功（零回归复现），R1only 新带复现失败（1629）。**新带门不是形式——它真的区分了普适增益与带过拟合。**