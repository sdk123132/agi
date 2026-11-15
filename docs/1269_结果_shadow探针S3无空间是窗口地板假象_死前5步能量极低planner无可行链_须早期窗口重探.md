# docs/1269 — 结果：shadow 探针 S3 无空间是窗口地板假象（死前 5 步能量极低 planner 无可行链），须早期窗口重探

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 20:4x；预注册 docs/1268 先落盘，判据一字未改）
- 线：主线（算法存活线）
- 判决词：**`S3_shadow_no_headroom`（机械判词），但实质是窗口地板假象，非真无空间**——headline 严格限定
- 产物：`results/shadow_budget_probe_20261114.json`；脚本 `scripts/shadow_budget_probe.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层离线探针（复用 P2 预演接口，src/ 未改），零新带。

## 1. 主结果（144 budget_locked 命，死前 5 步预演）

- n_budget_locked=144（count vs 1265 核验通过）。
- **n_preview_alive=0，frac=0.0** ⇒ 机械判 S3。
- **但 sample 20 命 sim_end_energy 全 None**（_p2_funnel 返回 None，非「预演显示救不活」）。

## 2. 核心发现：S3 是窗口地板假象（装置局限，非科学结论）

### 2.1 机制

_p2_funnel 内部：`budget = energy + gained_max − passive × (HZ − t)`，`m_cap = ceil(budget/move_cost) − 1`；若 budget ≤ 0 则 m_cap < 0 ⇒ 返回 None（无可行链）。

死前 5 步（death_step−5）：
- agent 能量极低（1265 e_now p50=1.0）。
- 剩余步数 HZ−t 仍多（death_step 多在 280+，HZ=300，剩余 ~15–20 步）。
- passive × 剩余步数 > energy + rem_sum ⇒ **budget < 0 ⇒ m_cap < 0 ⇒ planner 无可行链 ⇒ sim None**。

**这不是「shadow 救不活」，是「死前 5 步已晚到任何 planner 都无可行链」**（能量地板）。preview_alive=0 是装置地板，非 shadow 无空间的证据。

### 2.2 n_known 衰减

sample 20 命中 5 个 n_known=0（死前 belief 已知集清空，资源耗尽/cool），其余 n_known>0 但 sim 仍 None（能量地板）。

## 3. 判词树执行核对（制度补丁①，标签局限）

预注册 S1（≥0.3）/S2（0<x<0.3）/S3（=0）/S4（装置）。frac=0 ⇒ 机械 S3。**但 S3 定义「预演也救不活」隐含「预演有可行链」前提**；本轮 sim 全 None（无可行链），S3 前提不成立 ⇒ **S3 标签误导**。数据读数优先标签：实质是窗口地板（死前 5 步太晚），非 shadow 无空间。事后披露不改预注册原文（硬规则 4）。

## 4. 局限（headline 严格限定）

1. **S3 非真无空间**：死前 5 步能量地板致 planner 无可行链，不能推「shadow flag 无空间」。
2. **窗口选择缺陷**：探针窗口（death_step−5）太晚；shadow flag 应在决策早期（能量充足时）预演否决致缺口链，非死前补救。
3. **预演上界性质**：即使早期窗口预演可活，也是上界（在线兑现须实验）。
4. **本装置 p_body**：不外推。

## 5. 下一步

1. **早期窗口重探**（最高价值）：在 death_step//2 或能量充足步（如 energy≥50）预演，避开能量地板，量化 shadow 真实可救上界。新预注册 + 同 144 命。
2. **shadow flag 在线设计**：若早期预演有空间，设计 shadow-ledger flag（决策时预演终局缺口否决），过 1215 离线门（净 ≥+2/80 零回归）再耗新带。
3. **新发现机制**（1265 发现锁死 68.8% 主靶点）：信息驱动探索/shadow 引导发现。
4. **owner 决策 regs_Z 硬门**（六旗 R5c 采纳）。

## 6. 边界与纪律自查

- 不改 src/、不改默认值、不改 registered_*、不改 P2/1265/1268 原文、不改 GLM 产物（只读）。
- 零新带（p_body 官方种子）；results/ 只追加。
- 资源：内存 16.13GB（workers=4）、affinity=0xFFFF、BelowNormal、6.7s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；smoke 先行后全量
- [x] 装置地板如实披露：S3 是窗口地板假象，不主张 shadow 无空间
- [x] headline 严格限定：死前 5 步太晚，须早期窗口重探
- [x] 日期真实；编号 1269 接续；gaps_considered 行首 none