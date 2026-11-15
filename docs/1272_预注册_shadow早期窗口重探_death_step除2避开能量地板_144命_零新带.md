# docs/1272 — 预注册：shadow 早期窗口重探（death_step//2 避开能量地板，144 命，零新带）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 20:5x）
- 线：主线（算法存活线）
- 上游：docs/1269（shadow 死前 5 步探针 S3 是窗口地板假象，sim 全 None，须早期窗口重探）；docs/1265（budget_locked 144/31.2%）
- 性质：scripts 层离线探针（复用 1268 P2 预演接口，窗口改 death_step//2），零新带零 src。
- 授权：owner 本会话直接确认放权（D-2026-11-14-01）后推进。

## 1. 科学问题

1269 死前 5 步预演 sim 全 None（能量地板：budget<0 ⇒ planner 无可行链），S3 是假象非 shadow 无空间。本轮**早期窗口重探**：在 death_step//2（轨迹中点，能量尚充足）预演，避开能量地板，量化 shadow-ledger 预算 flag 的真实可救上界（预演显示可活但实际死比例）。

## 2. 装置（复用 1268，窗口改 death_step//2）

- 读 deficit 产物取 144 budget_locked 命（rem_sum ≥ passive_floor_deficit）。
- 对每命：P2Agent（mode=p1，V015）rollout 到 **death_step//2**（早期，能量充足），用 _p2_funnel（BA planner，belief-only）预演。
- 预演判定：sim 终局能量 > 0（预演可活）。
- 记录：death_step、probe_step（death_step//2）、probe 时能量、n_known、sim 终局能量/gained、预演可活与否。
- **装置自检**：probe 时能量分位数（应显著高于 1269 死前 5 步的 e_now≈1）；sim None 比例（应显著低于 1269 的 100%）。

## 3. 判词树（冻结）

- **S1_shadow_headroom**：预演可活比例 ≥ 0.3 ⇒ shadow flag 有空间（上界 ≥30% budget_locked），值得在线实验（过 1215 离线门）。
- **S2_shadow_limited**：0 < 预演可活比例 < 0.3 ⇒ shadow 空间有限。
- **S3_shadow_no_headroom**：预演可活比例 = 0 **且 sim None 比例 < 0.5**（预演有可行链但都救不活）⇒ shadow 真无空间。
- **S4_device_floor**：sim None 比例 ≥ 0.5（早期窗口仍能量地板）⇒ 窗口仍太晚或装置问题，须更早期或查装置。
- **S5_device_error**：budget_locked 数与 1265 不符（±5%）或 rollout 失败。

**关键改进**：S3 须 sim None<0.5（排除地板假象），S4 显式标记地板（1269 教训）。

## 4. 可行性三件套

1. **效应量与分辨率**：144 命逐命预演，分辨率=逐命；比例精确到 1%。
2. **地板效应**：probe 能量应充足（death_step//2 早于死亡）；若 sim None≥0.5 则 S4（仍地板）。
3. **先验与真值距离**：1269 死前 5 步 sim 全 None（地板）；早期窗口能量充足先验 sim None 应大降。核心可证伪点：早期预演可活比例是否 ≥0.3。

## 5. 制度补丁六条核对

- ①判词树确认分支可达：S1–S5 非空设；S3 加 sim None<0.5 前提排除地板。
- ②分母非零：144 命。
- ③无恒保守扰动：离线探针。
- ④口径无自加约束：budget_locked 同 1265；预演同 P2 接口；仅窗口改早期。
- ⑤oracle 天花板：belief-only planner 上界。
- ⑥headline 不超证据：预演可活是上界非实际可救；本装置 p_body；早期窗口是探针非全轨迹。

## 6. 预期产物

- `scripts/shadow_early_probe.py`（复用 1268，窗口 death_step//2）。
- `results/shadow_early_probe_20261114.json`。
- 结果文档 docs/1273。

## 7. 边界

- 不改 src/、不改默认值、不改 registered_*、不改 1268/1269 原文、不改 GLM 产物（只读）。
- 零新带（p_body 官方种子）；results/ 只追加。
- 资源：内存 16.02GB ⇒ workers=4；affinity=0xFFFF、BelowNormal；外部进程未碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。