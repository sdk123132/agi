# docs/1275 — 预注册：shadow 口径修正重探（撑到 death_step 窗口 + sim['survive'] 判定，144 命，零新带）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 21:1x）
- 线：主线（算法存活线）
- 上游：docs/1273（shadow 早期探针 S4 是全程预算口径问题，planner 要求撑到 300 但命注定早死）；docs/1265（budget_locked 144）
- 性质：scripts 层离线探针（复用 P2 预演，window 改 death_step−probe_step，sim['survive'] 判定），零新带零 src。
- 授权：owner 本会话直接确认放权（D-2026-11-14-01）后推进。

## 1. 科学问题

1273 证 shadow 早期探针 sim_none 93% 是「全程存活预算口径」问题（planner 要求撑到 HORIZON=300，但 budget_locked 命注定早死 death_step<300）。本轮**口径修正**：预演窗口改「撑到 death_step」（window=death_step−probe_step），用 sim['survive']（plan_actions 内窗口存活判定）量化 shadow 真实可救上界。

## 2. 装置（复用 P2 预演，口径修正）

- 读 deficit 取 144 budget_locked 命。
- 对每命：P2Agent rollout 到 death_step//2（早期，能量充足），取 belief 已知集（_p2_known）。
- 构造 SubLayoutRem（_p2_sub），beam_orders_full（width=800 max_orders=8）取最优 order，**plan_actions(window=death_step−probe_step)**（撑到 death_step 而非 300）。
- **预演判定**：sim['survive']==1（plan_actions 窗口内 alive：not dead 且 energy>0 且 integrity>0 且 step>=window）。
- 记录：probe_step、probe_energy、window、sim['survive']/energy/gained/moves、sim None 与否。
- **装置自检**：sim None 比例（口径修正后应大降）；probe_energy 分位数。

## 3. 判词树（冻结）

- **S1_shadow_headroom**：预演可活比例（sim['survive']==1）≥ 0.3 ⇒ shadow flag 有空间（上界 ≥30% budget_locked ≈ 5.4% 全 800 死命），值得在线实验。
- **S2_shadow_limited**：0 < 比例 < 0.3 ⇒ shadow 空间有限。
- **S3_shadow_no_headroom**：比例 = 0 且 sim None < 0.5 ⇒ shadow 真无空间（口径修正后仍救不活）。
- **S4_device_floor**：sim None ≥ 0.5 ⇒ 口径修正仍地板（须查 m_cap 或更早期）。
- **S5_device_error**：budget_locked 数不符或 rollout 失败。

## 4. 可行性三件套

1. **效应量与分辨率**：144 命逐命预演，分辨率=逐命；比例精确到 1%。
2. **地板效应**：口径修正（撑到 death_step）后 sim None 应大降；若仍≥0.5 则 S4。
3. **先验与真值距离**：1273 全程口径 sim_none 93%；撑到 death_step 窗口短（death_step//2 ≈ 114–150 步），passive 累积少 ⇒ budget 可能>0 ⇒ sim None 大降。核心可证伪点：口径修正后预演可活比例是否 ≥0.3。

## 5. 制度补丁六条核对

- ①判词树确认分支可达：S1–S5 非空设；S3 加 sim None<0.5 排除地板。
- ②分母非零：144 命。
- ③无恒保守扰动：离线探针。
- ④口径无自加约束：budget_locked 同 1265；预演同 P2 接口；仅 window 改撑到 death_step（修正 1273 口径偏差）。
- ⑤oracle 天花板：belief-only planner 上界。
- ⑥headline 不超证据：预演可活是上界非实际可救；本装置 p_body；撑到 death_step 是「避免该次死亡」上界非全程存活。

## 6. 预期产物

- `scripts/shadow_caliber_probe.py`（口径修正预演）。
- `results/shadow_caliber_probe_20261114.json`。
- 结果文档 docs/1276。

## 7. 边界

- 不改 src/、不改默认值、不改 registered_*、不改 1273/1265 原文、不改 GLM 产物（只读）。
- 零新带（p_body 官方种子）；results/ 只追加。
- 资源：内存 15.81GB ⇒ workers=4；affinity=0xFFFF、BelowNormal；外部进程未碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。