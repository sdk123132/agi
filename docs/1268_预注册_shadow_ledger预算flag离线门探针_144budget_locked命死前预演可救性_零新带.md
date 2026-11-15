# docs/1268 — 预注册：shadow-ledger 预算 flag 离线门探针（144 budget_locked 命死前预演可救性，零新带）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 20:4x）
- 线：主线（算法存活线）
- 上游：docs/1265（budget_locked 144/31.2%，shadow 上界 18% 死命）；docs/1215（离线门制度：净 ≥+2/80 零回归才耗新带）；docs/1239（探索倾向否证）
- 性质：scripts 层离线探针（复用 P2 BA planner 预演接口，读 budget_locked 死命），零新带零 src。
- 授权：owner 本会话直接确认放权（D-2026-11-14-01）后推进；inbox 产物先核验再采纳。

## 1. 科学问题

1265 量化 budget_locked 144 命（已知资源够但没吃到），shadow-ledger 预算 flag 理论上界 18% 死命。**但「已知够」≠「实际可救」**（须路由/预算兑现）。本轮离线探针：对 144 budget_locked 死命，在死前几步用 BA planner（_p2_funnel 同接口）在 belief 已知集预演最优 harvest 链，量化「预演显示可活但实际死」比例（shadow 可救上界），给 shadow flag 在线实验效应量先验（1215 离线门制度）。

## 2. 装置（复用 P2 BA planner 预演）

- 读 `inbox/glm_t3_deficit_20261114.json` 取 budget_locked 命（rem_sum ≥ passive_floor_deficit，1265 口径）。
- 对每命：perturbed_world("p_body", seed) + P2Agent（mode=p1，V015）rollout 到 death_step−5（死前 5 步），用 _p2_funnel（beam_orders_full width=800 max_orders=8 + plan_actions）在 belief 已知集预演。
- **预演判定**：plan_actions sim 终局能量 > 0（预演可活）且 sim.gained > 0。
- 记录：death_step、预演步、n_known、rem_sum、预演 sim 终局能量/gained/moves、预演可活与否。
- 复用 P2 import（beam_orders_full/plan_actions/HZ/SubLayoutRem），不改 P2/src。

## 3. 判词树（冻结）

- **S1_shadow_headroom**：预演可活比例 ≥ 0.3（144 中 ≥43 命预演显示可活）⇒ shadow flag 有空间（上界 ≥30% budget_locked），值得在线实验（须过 1215 离线门）。
- **S2_shadow_limited**：预演可活比例 < 0.3 但 > 0 ⇒ shadow 空间有限（多数 budget_locked 即使最优预演也救不活，可能死亡不可逆或 belief 不准）。
- **S3_shadow_no_headroom**：预演可活比例 = 0 ⇒ shadow 无空间（budget_locked 命预演也救不活，「已知够」是静态假象）。
- **S4_device_error**：rollout/预演失败或 budget_locked 数与 1265 不符（±5%）⇒ 探针无效。

## 4. 可行性三件套

1. **效应量与分辨率**：144 budget_locked 命逐命预演，分辨率=逐命；比例精确到 1%。
2. **地板效应**：144>0；若预演可活=0 则 S3（shadow 无空间）。
3. **先验与真值距离**：budget_locked 定义 rem_sum≥deficit（静态够），但死前 5 步可能能量已极低（e_now p50=1.0）⇒ 预演可能也救不活（S2/S3）。核心可证伪点：预演可活比例是否 ≥0.3。

## 5. 制度补丁六条核对

- ①判词树确认分支可达：S1–S4 非空设。
- ②分母非零：144 budget_locked。
- ③无恒保守扰动：离线探针非扰动。
- ④口径无自加约束：budget_locked 定义同 1265；预演用 P2 同接口（belief-only 无泄漏）。
- ⑤oracle 天花板：预演是 belief-only planner（非全知 oracle），上界性质。
- ⑥headline 不超证据：预演可活是上界非实际可救（在线兑现须实验）；本装置 p_body；死前 5 步是探针窗口非全轨迹。

## 6. 预期产物

- `scripts/shadow_budget_probe.py`（复用 P2 预演接口）。
- `results/shadow_budget_probe_20261114.json`。
- 结果文档 docs/1269。

## 7. 边界

- 不改 src/、不改默认值、不改 registered_*、不改 P2/1265 原文、不改 GLM 产物（只读）。
- 零新带（p_body 官方种子）；results/ 只追加。
- 资源：内存 16.13GB ⇒ workers=4；affinity=0xFFFF（前 16 核）、BelowNormal；外部进程未碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。