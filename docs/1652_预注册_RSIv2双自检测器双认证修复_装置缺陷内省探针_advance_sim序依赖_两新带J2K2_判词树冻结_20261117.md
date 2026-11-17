gaps_considered: 考虑过的替代方案——(a)只加第二个静止类检测器（如能量衰减触发 rest 调整）：拒绝，1645 已证局部能量守卫在 p_body 不对症且 chain 无对应已认证修复，认证库只能放已有四带证据的机制；(b)把 V-A 的 out_energy_guard 放进库并迁 MechAgent：拒绝，1643 已证 V-A 对 MechAgent 族迁移近 no_dose，不重复已关闭路线；(c)先测 COV+SE 组合：拒绝，SE/explore_early 未采纳（1631/1635 触发太晚、必要非充分），组合未认证组件不构成合法「自采纳已认证修复」；(d)不改 rsi_loop.py 另起新文件：采用——v2 新类 RSILoopV2Agent 与 v1 同文件不同类，v1 行为零改动，便于契约分别锁定。

> **编号**：1652（docs_cursor 现为 1651）。
> **授权**：D-2026-11-17-05 通宵放权（owner「找到更优质的算法去研究……我放权给你」）；本件是 1649 §六「扩认证库与自检测器（完整 RSI）」待 owner 项的第一步执行。
> **性质**：预注册＋实现。**先落盘再跑**。

# 1652 — 预注册：RSI v2——双自检测器＋双认证修复（装置缺陷内省探针→advance_sim ＋ 静止不动点→coverage），两新带 J2/K2

- 日期：2026-11-17（真实本机日期）
- 前序：1648/1649/1650/1651（RSI v1 单检测器单修复四带采纳成立）。

## 一、目的操作化

1649 边界写明：完整 RSI 需要「更多自检测器＋更大认证库」。本件把闭环从 **1 检测器→1 修复** 扩到 **2 检测器→2 修复**，并引入一个新形态的自检测——**内省探针**（agent 对自身决策装置做结构自检，而非只看 proprioception）：

- **D1（内省探针）＝「lookahead 位置冻结」自检**：agent 镜像复算自身 `_choose_by_mechanism` 的 MOVE 分支位置簿记（docs/1614 实测缺陷：advance_sim 关时模拟位置永不离开真实位置 ⇒ 移动的多步价值结构性不可见）。探针问题：「我对 MOVE 的模拟里，我的模拟位置动过吗？」——没动过 ⇒ 自身装置有缺陷 ⇒ 从认证库自采纳 `advance_sim`（1615/1616 认证，COV 推荐配置的组成部分）。
- **D2（proprioception，承 v1）＝静止不动点**（无移动∧无可见可用资源∧能量下降，K=1）⇒ 自采纳 `coverage_explore`（1636–1639 四带认证）。
- **序依赖假设**：D1 在第 1 步即触发（不需要等待能量下降），D2 需能量下降信号（第 2–3 步）；若 D1 未先修复，coverage 采纳后 agent 仍可能困于 FORAGE 陷阱（1614：空视野 gated FORAGE 49.0 > MOVE 47.5）⇒ **自采纳顺序是闭环成立的承重结构**，这是 v1 没有的新维度。

**认证库**：`CERTIFIED_FIXES_V2 = {"advance_sim", "coverage_explore"}`——两者均有独立带认证证据（advance_sim：1615/1616 六锁＋COV 四带推荐配置；coverage：1636–1639 四带）。库不含任何未认证机制；**不读世界真值**。

## 二、实现（src，默认关）

`src/viability_agi/chain/rsi_loop.py` 增类 `RSILoopV2Agent(MechAgent)`：
- `rsi_v2_enabled=False` 默认关 ⇒ 逐位＝MechAgent（含 advance_sim/coverage 默认值原样）。
- `_selftest_lookahead_freeze(obs)`：镜像复算 MOVE 分支的位置簿记（只镜像 sim_pos 更新条件，不调 learner.predict——冻结签名是纯结构性质），返回「模拟位置未离开真实位置」布尔。**镜像声明**：镜像对象是本 commit 的 `_choose_by_mechanism` 内层循环（lines 182–270 的位置簿记分支）；若未来 MechAgent 内层结构改动，契约 K2 的双臂对照会暴露镜像失真。
- 采纳门：探针触发 ∧ 修复在库 ∧ 未采纳过 ⇒ 置 flag ＋ journal（step/event/fix/reason）。
- D1 先于 D2 检查（act 顺序内），journal 记录两检测器触发序。

## 三、实验（两新带 × 五臂）

| 带 | 种子 | 命数 |
|---|---|---|
| J2 | 7800000–7800059 | 60 |
| K2 | 7850000–7850059 | 60 |

臂：
1. **bare**：`MechAgent()`（全关，无 RSI）——已知地板（复跑自包含）；
2. **v2**：`RSILoopV2Agent(rsi_v2_enabled=True)`（起点全关，自采纳两者）——主臂；
3. **oracle_full**：`MechAgent(coverage_explore=True, advance_sim=True)`——外部上界（COV 推荐配置）；
4. **cov_only**：`MechAgent(coverage_explore=True, advance_sim=False)`——**新测量轴**（advance_sim 对存活是否承重，此前从未单测）；
5. **adv_only**：`MechAgent(advance_sim=True)`——已知 0（≡1648 off 臂，复跑自包含）。

**带分配三查**（登记于 auto-state band_cursor）：auto-state 零命中 ✓ / results 文件名零命中 ✓ / results 内容 token 边界扫描（进行中，开跑前必须完成并记录）。

## 四、判据（冻结）

主判据（v2 两带全部满足）：存活 ≥10/60 ∧ meals>0 ∧ v2 存活 ≥ 0.8×oracle_full 存活。
辅助读数（不设门槛，如实报）：
- 探针自采纳率（预期两带 60/60，step 1）；
- coverage 自采纳率（预期 ≥54/60，静止触发）；
- **cov_only vs oracle_full 存活差**＝advance_sim 承重性读数；
- v2 内 D1→D2 触发序一致性（journal 验证）。

## 五、判词树（冻结）

```
S1_prereg_violation    预注册未先落盘 / 带三查未过即跑
S1_default_drift       rsi_v2 关时与 MechAgent 逐位不一致（契约 K1）
S1_selftest_mismatch   探针在 advance_sim=True 对照 agent 上误触发（探针不真实性，契约 K2）
S1_no_self_trigger     v2 无任何自采纳 ⇒ 闭环未启动，诊断
S1_v2_fail             触发但存活不达门 ⇒ 双检测器闭环无效，如实
S1_v2_closed           达门 ⇒ 双自检测器＋双认证修复闭环成立（完整 RSI 第一步：扩库＋扩检测器＋序依赖）
```

## 六、可行性三件套
1. 效应量：oracle_full 四带历史 54–58/60；bare/adv_only 已知 ~0/60；v2 预期 ≈oracle_full（若 D1→D2 序正确）。cov_only 未知——这正是要测的。
2. 地板：bare/adv_only 全死为已知地板；若 bare>0 先查装置（世界生成器/learner 装载漂移）。
3. 先验与真值距离：探针只镜像自身算法结构（零世界输入）；D2 只用 proprioception；认证库不含真值读取（契约 K3）。

## 七、诚实边界
只可写：五臂两带读数、自采纳率与触发序、journal 结构、判 S1_*。**不切换任何默认值**；装置限定 chain/MechAgent＋make_world 单相位＋冻结 learner 2193000，不外推 p_body/stage13；**「完整 RSI」不作声明**——本件是扩库＋扩检测器的第一步，跨世界泛化仍未测。
