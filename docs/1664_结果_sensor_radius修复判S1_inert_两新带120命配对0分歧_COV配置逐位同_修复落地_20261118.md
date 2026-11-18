gaps_considered: none

> **编号**：1664（承 1663 预注册）。
> **性质**：结果文档。判 **S1_inert**。**`_sim_view` 半径修复在 COV 推荐配置上行为中性（120 命配对 0 分歧），修复落地。**

# 1664 — 结果：quirk 修复判 **S1_inert**——R2/S2 两新带 COV-quirk vs COV-fixed 逐命完全一致（57/56），契约 2 测过

- 日期：2026-11-18（真实本机日期）
- 预注册：docs/1663
- 产物：`results/simfix_recert_1663.json`（两带 60 命 × 2 臂 = 240 命，9.3s）
- 授权：D-2026-11-18-01④

---

## 一、判词

**`S1_inert`**（两带逐命四元组 [surv/meals/action_counts/energy] 分歧 0/60＋0/60；fixed 存活 57/56 与 quirk 逐位同）。

| 带 | COV-quirk | COV-fixed | 逐命分歧 |
|---|---|---|---|
| **R2**（8300000–8300059） | 57/60 | 57/60 | **0/60** |
| **S2**（8350000–8350059） | 56/60 | 56/60 | **0/60** |

**机制解释（与 1663 预注册预测一致）**：COV 的覆盖臂 return 决策只读 `move_sim_energy`（step-0 捕获，sim_pos 未推进 ⇒ 视图与修复无关）；argmax 决策中被修复改变的多步视图从不翻转胜者（空咬 gated FORAGE 支配或覆盖臂先决）。修复在认证配置上**行为中性**，落地。

## 二、落地内容

- `src/viability_agi/chain/mech_agent.py` `_sim_view`：radius 读 `self._sensor_radius_cfg`（agent 构造常数，本体感口径），恢复 docs/1615 §2「按 sim 距离重过滤」的设计意图；此前 `getattr(self, "_sensor_radius", None)` 恒 None ⇒ sim 视图从不过滤（隐性乐观）。
- 契约：`tests/test_sim_view_radius_contract.py` K6（半径过滤单元测，含恰在 4.0 边界的资源保留）/K7（默认分支 1613 基线 6 行逐位）全过；全量 pytest 回归另行跑（本收口批次）。
- 默认分支零影响（`_sim_view` 仅 advance_sim=True 路径调用）；AGENTS.md COV 行增修复注记。

## 三、边界

修复只影响 advance_sim=True 路径中「已见资源距 sim 位置 >传感器半径」的视图；RSI v1/v2/v3 的 D1 探针只查 sim_pos 推进、不读视图内容 ⇒ 探针语义不变；不外推 CuriosityAgent（无 _sim_view）。
