# docs/1226 — 预注册：相位边界 firing 类型解剖（chase_miss / hard_miss / contra，纯离线零新带）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 15:4x；落盘前已验 `docs/1226_*` 唯一，游标 1225）
- 线：主线（算法存活线）
- 性质：**纯离线诊断**（重跑已消耗带捕获事件级数据，零新带零新世界）。不改 src/、不改基线、不改默认值。
- 授权：owner 本会话直接确认放权生效；scripts 层离线诊断本就在既有授权内。
- 前置：docs/1223（S 协议相位边界有火两族 V2，source 65 火/same_density 73 火，63–71% 在边界±5）、1219（T 协议零火）。
- 装置：`scripts/v016_fire_dissect.py`（新建）；产物 `results/v016_fire_dissect_20261114.json`。

## 1. 问题（1223 的机制深化）

1223 证 S 协议相位边界有火（63–71% firing 在步 100/200±5），但**未区分 firing 类型**。触发器（miss3w100|multi2，TRIG_K=3，TRIG_WINDOW=100）有两信号：
- **信号 A（_trig_events）**：hard_miss（forage 零收益）+ chase_miss（move 时 miss 计数增）。
- **信号 B（_trig_contra）**：重观测已知 eid 残差 > CONTRA_CLIP（资源位置突变）。

firing 规则：A≥3 或 B≥3。**相位边界资源位置突变 ⇒ 预期 signal B（contra）主导**（重观测旧 eid 发现位置变了），但须实测确认。本轮解剖 firing 类型，理解 transient 机制。

## 2. 数据可得性（先核实，不假设）

**1223 产物只有 fire_steps（无 ledger 详情）** ⇒ 须重跑 S 协议捕获完整 _trig_ledger（含 window_miss_events/window_contra_events/a_satisfied/b_satisfied）+ 事件级数据（hard_miss/chase_miss/contra 各自步号）。**复用已消耗带 5404500（STATIC_STRIDE 200），零新带**。

## 3. 装置（事前写死）

- S 协议（每相位 switch_phase），fam ∈ {source, same_density}，band=5404500，N=60 种子，v016 臂（KBTriggerAgent miss3w100|multi2, k_b=3）。
- 每命捕获：
  - **ledger**：每次 firing 的 {step, window_miss_events(A), window_contra_events(B), a_satisfied, b_satisfied}。
  - **事件流**：hard_miss 步号、chase_miss 步号、contra 步号（从 learn_step/_perceive 逻辑离线复算，或直接 instrument 记录）。
- workers ≤ 4（内存 10.15GB）；affinity=0xFFFF、BelowNormal。

## 4. 判据（先写死，执行前落盘；完全划分）

对每族，统计 firing 按主导信号分类：
- **A-only**：a_satisfied=True, b_satisfied=False（miss 主导）
- **B-only**：b_satisfied=True, a_satisfied=False（contra 主导）
- **both**：a_satisfied=True, b_satisfied=True

令 `B_frac` = (B-only + both) / 总 firing（contra 参与占比）；`boundary_B_frac` = 边界±5 firing 中 contra 参与占比。

- **V1「contra 主导（相位切换 transient）」**：B_frac ≥ 0.7 **且** boundary_B_frac ≥ 0.7 ⇒ 相位边界 firing 主要由 contra（资源位置突变重观测）驱动，确认 transient 机制。
- **V2「miss 主导」**：B_frac < 0.3 ⇒ firing 主要由 miss（hard/chase）驱动，非 contra ⇒ 相位边界 firing 机制须另解（可能觅食耗尽）。
- **V3「混合」**：0.3 ≤ B_frac < 0.7 ⇒ miss 与 contra 混合，如实记占比。
- **V4「地板/装置失败」**：firing=0（退化 T 协议）或 ledger 捕获失败 ⇒ 不出结论。

**完全划分**：按 B_frac 落 V1/V2/V3，firing=0 落 V4。确认分支可达。

## 5. 可行性三件套 + 制度补丁六条自查

- **效应量与分辨率**：firing 类型计数，分辨率=精确分类。n=60×2 族，firing 65+73（1223）足够刻画占比。
- **地板效应**：V4（firing=0/捕获失败）硬门。S 协议相位切换有火（1223 已证）。
- **先验与真值距离**：事件分类用触发器自身逻辑（hard_miss/chase_miss/contra 定义），零拟合；不读世界真值喂代理。

**制度补丁六条**：
1. **确认分支可达**：V1/V2/V3 按 B_frac 可达，V4 兜底。✓
2. **分母非零**：B_frac 分母总 firing>0（V4 兜底 firing=0）。✓
3. **变异集无恒保守扰动**：本轮纯诊断无变异集。✓
4. **口径无自加约束**：firing 分类用 ledger 原生 a_satisfied/b_satisfied。✓
5. **oracle 天花板先核被支配**：无 oracle 判据，不适用。✓
6. **headline 不超证据**：contra 主导 ≠ v0.16 有用/无用（机制理解非价值判断）；本装置内；零新带复用。✓

## 6. 边界

- **不改 src/**、不改基线、不改默认值。
- **不改** docs/1223/1219 原文（硬规则 4）。
- **零新带**：复用已消耗带 5404500。
- 资源：内存 10.15GB（workers=4）、affinity=0xFFFF、BelowNormal；外部进程未碰。