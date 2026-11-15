# docs/1273 — 结果：shadow 早期探针 S4 非能量地板，是「全程存活预算」口径问题（planner 要求撑到 300 但命注定早死），须改撑到 death_step 口径

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 20:5x；预注册 docs/1272 先落盘，判据一字未改）
- 线：主线（算法存活线）
- 判决词：**`S4_device_floor`（sim_none_frac 93.1%≥0.5），但实质非能量地板，是「全程存活预算」口径问题**
- 产物：`results/shadow_early_probe_20261114.json`；脚本 `scripts/shadow_early_probe.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层离线探针（复用 P2 预演，src/ 未改），零新带。

## 1. 主结果（144 budget_locked 命，death_step//2 早期窗口）

- n_budget_locked=144（count vs 1265 通过）。
- **probe_energy p50=94.5**（p10=71/p90=100）⇒ **能量充足，非能量地板**（区别 1269 死前 5 步 e_now≈1）。
- **n_sim_none=134（93.1%）**，n_preview_alive=2（1.4%）⇒ S4。

## 2. 核心发现：S4 非能量地板，是「全程存活预算」口径问题

### 2.1 机制（sample 实证）

_p2_funnel 的 budget = energy + rem_sum − passive × (HZ − t)，HZ=HORIZON=300。m_cap = ceil(budget/move_cost) − 1；budget ≤ 0 ⇒ m_cap < 0 ⇒ sim None。

sample seed 908：probe_step 114、energy 82.5、rem 81 ⇒ energy+rem=163.5；remaining_steps=300−114=186；passive×186 ≈ 186 > 163.5 ⇒ **budget < 0 ⇒ sim None**。

**关键**：probe 能量充足（82.5），但 planner 要求能量撑到 **HORIZON=300**（全程存活），而 budget_locked 命**注定早死**（death_step 228 < 300）。早期窗口 remaining_steps 多（186），passive 累积超过 energy+rem ⇒ planner 判「无可行链」。

### 2.2 口径问题（非 shadow 无空间）

**这不是「shadow 救不活」，是「planner 用全程存活预算口径，但命注定早死」**：
- budget_locked 命在 death_step 死（如 228），若 planner 要求撑到 death_step（而非 300），budget = energy+rem − passive×(death_step−t) 可能 > 0 ⇒ 有可行链。
- 当前 planner 用 HZ=300（全程），对早死命过于严苛 ⇒ sim None 是口径假象。

### 2.3 与 1269 的区别

- 1269 死前 5 步：能量地板（e_now≈1，budget<0 因能量极低）。
- **1273 早期窗口：能量充足（94.5），budget<0 因 remaining_steps 多（全程口径）**。两者都 sim None 但机制不同；1273 揭示 planner 口径问题。

## 3. 判词树执行核对（制度补丁①）

预注册 S1–S5。sim_none_frac 0.931≥0.5 ⇒ S4（地板/装置）。**S4 标签正确（装置口径问题），但「地板」非能量地板而是预算口径**。数据读数优先：probe 能量充足证非能量地板，sim None 是全程预算口径。确认分支可达且达到。

## 4. 局限（headline 严格限定）

1. **S4 非 shadow 无空间**：是 planner 全程存活预算口径对早死命过严，不能推 shadow 无空间。
2. **shadow 真实可救上界仍未测得**：1269（能量地板）+1273（预算口径）两轮探针都因装置口径未测得真实上界。
3. **须改口径重探**：planner 用「撑到 death_step」而非「撑到 300」，或 shadow flag 在线决策时动态预演（非离线固定窗口）。
4. **本装置 p_body**：不外推。

## 5. 下一步

1. **shadow 口径修正重探**（最高价值）：planner 预演窗口改「撑到 death_step」（budget=energy+rem−passive×(death_step−t)），量化真实可救上界。或直接在 rollout 中动态预演（shadow flag 在线雏形）。
2. **shadow flag 在线设计**：决策时预演「此链能否撑到下一步/关键节点」作否决信号，非离线全程预演。过 1215 离线门。
3. **新发现机制**（1265 发现锁死 68.8% 主靶点）。
4. **owner 决策 regs_Z 硬门**（六旗 R5c）/chain headroom bin+seal 联合（1271）。

## 6. 边界与纪律自查

- 不改 src/、不改默认值、不改 registered_*、不改 1268/1269/1272 原文、不改 GLM 产物（只读）。
- 零新带（p_body 官方种子）；results/ 只追加。
- 资源：内存 16.02GB（workers=4）、affinity=0xFFFF、BelowNormal、1.3s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；S4 加 sim None 检测排除能量地板
- [x] 装置口径问题如实披露：S4 非能量地板是全程预算口径，不主张 shadow 无空间
- [x] headline 严格限定：真实可救上界仍未测得，须改口径重探
- [x] 日期真实；编号 1273 接续；gaps_considered 行首 none