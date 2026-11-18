gaps_considered: 考虑过的替代方案——(a)不修、只记档：拒绝，D-2026-11-18-01④ 已授权修复，且留着会让未来 advance_sim 接线继承乐观 sim 视图；(b)修成读 config.sensor_radius：拒绝，agent 层不应读世界配置（本体感口径），用构造器参数 `_sensor_radius_cfg`（agent 自己被给定的常数，V18 约定）；(c)重冻结 registered_artifacts：不需要，mech_agent.py 不在冻结清单（1653 核过）；(d)把修复做成默认关 flag：拒绝——修复对象是从未被赋值过的属性读取（恒 None），不存在「旧行为依赖者」；advance_sim=False 的默认分支本来就不调 _sim_view，天然逐位。

> **编号**：1663（docs_cursor 现为 1662）。
> **授权**：D-2026-11-18-01④（`_sensor_radius` quirk 修否）。
> **性质**：预注册＋实现。**先落盘再跑**。

# 1663 — 预注册：`_sensor_radius` quirk 修复——`_sim_view` 按传感器半径过滤 sim 视图，两新带 R2/S2 重认证 COV 推荐配置

- 日期：2026-11-18（真实本机日期）
- 缺陷（1653 §二发现，1661 后核过注册表）：`src/viability_agi/chain/mech_agent.py` 的 `_sim_view` 读 `getattr(self, "_sensor_radius", None)`——MechAgent 构造器只写 `_sensor_radius_cfg`，`_sensor_radius` 恒不存在 ⇒ radius 恒 None ⇒ **sim 视图从不过滤距离**（docs/1615 §2 的设计意图是按 sim 距离重过滤已见列表）。影响：MOVE 的多步模拟偏乐观（已见资源在 sim 走远后仍被视作可见）。**冒烟（2026-11-18 08:0x，披露）**：COV 配置 8 种子 quirk vs fixed 逐命 0 分歧（覆盖臂的 return 决策只依赖 step-0 sim 能量，与 step-1+ 视图无关）。

## 一、实现（src，默认分支零影响）

`_sim_view`：`radius = float(self._sensor_radius_cfg)`（agent 自身本体感常数）。
- **默认分支逐位**：`_sim_view` 仅在 `advance_sim=True` 分支被调用；默认构造 advance_sim=False ⇒ 默认行为不可能变（契约全量回归佐证）。
- **空视野不变性**：可见列表为空时过滤是空操作 ⇒ bare/adv_only 的空视野路径逐位。
- **COV 覆盖臂不变性**：覆盖 return 决策读 `move_sim_energy`（step-0 捕获，sim_pos 未推进 ⇒ 视图与修复无关）⇒ 覆盖救援路径不受修复影响（冒烟佐证）。

## 二、重认证实验（两新带 × 两臂 × 60 命，配对）

| 带 | 种子 | 命数 | 臂 |
|---|---|---|---|
| R2 | 8300000–8300059 | 60 | COV-quirk（修复前行为，经运行时补丁还原）/ COV-fixed |
| S2 | 8350000–8350059 | 60 | 同上 |

**带分配三查**：auto-state 零命中／results 文件名零命中／results 内容 token 边界扫描（进行中，开跑前必须完成并记录）。
quirk 臂实现：运行时把 `_sim_view` 换回 `radius=None` 语义（与修复前逐位等价的补丁），确保同进程内可信配对。

## 三、判据（冻结）

- 逐命配对（action_counts/energy/surv/meals 四元组）分歧数分带报告。
- **主判据**：fixed 两带存活 ≥10/60 ∧ meals>0 ∧ fixed−quirk 存活差 ≥ −3/60（无回归界，1625 邻域口径）。

## 四、判词树（冻结）

```
S1_prereg_violation   预注册未先落盘 / 带三查未过即跑
S1_default_drift      默认分支（advance_sim=False）或空视野路径出现逐命分歧 ⇒ 停查装置
S1_regress            fixed 比 quirk 差超 −3/60 ⇒ 修复暂不落地，如实呈 owner
S1_inert              两带逐命分歧 0 ⇒ 修复行为中性，落地
S1_safe               有分歧但过主判据 ⇒ 修复落地且分歧如实披露
```

## 五、可行性三件套
1. 效应量：冒烟 8/8 逐命一致 ⇒ 预期 S1_inert；即便有分歧也限于边缘可见资源态。
2. 地板：COV 配置历史 54–58/60；fixed 若 <10 先查装置。
3. 先验与真值距离：修复用 agent 构造参数（本体感），不读世界配置；判据跑前冻结。

## 六、诚实边界
修复只动 `_sim_view` 一行语义；契约新增 K6（半径过滤单元测）/K7（空视野不变性）；不外推 CuriosityAgent（其无 _sim_view）；落地后 AGENTS.md COV 行增修复注记。
