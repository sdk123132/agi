# docs/1276 — 结果：shadow 口径修正仍 S4（m_cap 用全局 HZ=300 装置结构障碍），三轮探针未测得上界，建议转在线设计

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 21:1x；预注册 docs/1275 先落盘，判据一字未改）
- 线：主线（算法存活线）
- 判决词：**`S4_device_floor`（sim_none_frac 93.1%），口径修正（window 参数）无效，根因是 m_cap 用全局 HZ=300 的装置结构障碍**
- 产物：`results/shadow_caliber_probe_20261114.json`；脚本 `scripts/shadow_caliber_probe.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层离线探针（src/ 未改），零新带。

## 1. 主结果（144 budget_locked 命，window=death_step−probe_step）

- n_budget_locked=144（count vs 1265 通过）。
- probe_energy p50=94.5（充足）。
- **n_preview_survive=1（0.69%），n_sim_none=134（93.1%）** ⇒ S4（与 1273 几乎相同）。

## 2. 核心发现：口径修正无效，根因是装置结构（m_cap 全局 HZ）

### 2.1 window 参数修正无效

本轮把 plan_actions 的 window 改为 death_step−probe_step（撑到 death_step 而非 300），但 sim_none 仍 93.1%（与 1273 全程口径相同）。

### 2.2 根因：_p2_sub 的 m_cap 用全局 HZ=300

读码（glm_ba_optimal.py:84）：`budget = self.e0 + self.gained_max − self.passive * HZ`，HZ=300（全局常量）。m_cap = ceil(budget/move_cost) − 1。

**_p2_sub 构造 SubLayoutRem 时 m_cap 用 HZ=300**（不是 plan_actions 的 window）。budget_locked 命早期 e0+gained_max < passive×300=450 ⇒ budget<0 ⇒ m_cap<0 ⇒ **本轮脚本检查 sub.m_cap>=0 失败 ⇒ 不调 plan_actions ⇒ sim None**。

**即使 plan_actions window 改短，m_cap 门槛仍用 300** ⇒ 口径修正无效。须改 SubLayoutRem 构造（m_cap 用 window），但 _p2_sub 是 P2Agent 方法（用全局 HZ），修改需改 inbox GLM 代码或重写 SubLayoutRem 构造。

### 2.3 三轮探针总结（shadow 离线方向遇装置结构障碍）

| 轮 | 窗口 | 结果 | 根因 |
|---|---|---|---|
| 1269 | death_step−5（死前） | sim 全 None | 能量地板（e_now≈1） |
| 1273 | death_step//2（早期） | sim_none 93% | 全程预算口径（m_cap 用 HZ300） |
| 1275 | window=death_step−probe | sim_none 93% | m_cap 仍用 HZ300（window 参数无效） |

**三轮均未测得 shadow 真实可救上界**，根因层层深入：能量地板 → 全程口径 → m_cap 全局 HZ 装置结构。

## 3. 判词树执行核对（制度补丁①）

预注册 S1–S5。sim_none_frac 0.931≥0.5 ⇒ S4。口径修正未降 sim_none ⇒ 装置结构障碍（m_cap 全局 HZ）。确认分支可达且达到。

## 4. 局限与方向评估（headline 严格限定）

1. **S4 非 shadow 无空间**：是装置结构障碍（m_cap 全局 HZ），不能推 shadow 无空间。
2. **shadow 真实可救上界仍未测得**：三轮探针均因装置口径/结构未测得。
3. **继续离线探针成本高**：须改 SubLayoutRem 构造（m_cap 用 window），涉及 inbox GLM 代码或重写，复杂度高。
4. **建议转在线设计**：shadow flag 在线雏形（rollout 中决策时动态预演「此链能否撑到关键节点」作否决信号），绕过离线 m_cap 全局 HZ 问题。或先做新发现机制（1265 发现锁死 68.8% 主靶点，不依赖 shadow 预演）。
5. **本装置 p_body**：不外推。

## 5. 下一步

1. **shadow 方向暂停离线探针**（三轮装置障碍，成本高）：转在线 shadow flag 设计（rollout 动态预演），或暂搁 shadow 转其他主线方向。
2. **新发现机制设计**（1265 发现锁死 68.8% 主靶点，不依赖 shadow）：信息驱动探索/shadow 引导发现，新 flag + 先验 + 离线门。
3. **owner 决策 regs_Z 硬门**（六旗 R5c 采纳，1257/1261 证据链齐备）。
4. **chain headroom bin + seal 联合**（1271 errors 降 94%）。

## 6. 边界与纪律自查

- 不改 src/、不改默认值、不改 registered_*、不改 1273/1275 原文、不改 GLM 产物（只读）。
- 零新带（p_body 官方种子）；results/ 只追加。
- 资源：内存 15.81GB（workers=4）、affinity=0xFFFF、BelowNormal、1.3s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；smoke 先行后全量
- [x] 装置结构障碍如实披露：m_cap 全局 HZ，三轮未测得上界，不主张 shadow 无空间
- [x] headline 严格限定：建议转在线设计或暂搁，不继续高成本低效离线探针
- [x] 日期真实；编号 1276 接续；gaps_considered 行首 none