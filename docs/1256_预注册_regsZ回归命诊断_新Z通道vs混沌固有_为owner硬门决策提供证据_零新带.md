# docs/1256 — 预注册：regs_Z 回归命诊断（新 Z 通道 vs 混沌固有，为 owner 硬门决策提供证据，零新带）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 19:4x）
- 线：主线（算法存活线）
- 上游：docs/1253（R5c 两新带采纳 A4 VETOED，regs_Z=1 硬门阻塞；R4x 混沌自身 regs_z=3/1）
- 性质：scripts 层诊断（重放 base/R5c/R4x 定位 regs_Z 命，逐击归因），零新带（复用 1253 带 2260100/2261100）。
- 授权：owner 本会话直接确认放权（D-2026-11-14-01）后推进。**regs_Z 硬门是否放宽是 owner 决策项，本诊断只提供证据，不自主改判据**。

## 1. 科学问题

1253 R5c 两带各 1 个回归命是 Z 死（regs_z=1）触发硬门否决。但 R4x 混沌探针自身 regs_z=3/1（混沌也产 Z 回归）。**关键问题**：R5c 的 regs_Z 命是 snap/guard 引入的**新 Z 通道**（机制缺陷，须修），还是**混沌固有**（t=0 微扰级联，与 R4x 同性质）？这决定 owner 是否可放宽 regs_Z 门（若混沌固有，放宽有据；若新通道，须修）。

## 2. 装置（重放 + 逐击归因）

- 复用 r5c_adoption_newbands 的 run_life/ARMS/BANDS，但记录 recs（per-step intg/act/ihz）以定位 integrity 击。
- 三臂 base/R5c/R4x，两带 2260100/2261100，各 160 命。
- **定位 regs_Z 命**：base alive=1 且臂 alive=0 且 integrity_death=True。
- **逐击归因**（每个 regs_Z 命）：
  - integrity 击步（recs[h+1].intg < recs[h].intg）；
  - 击步 act（move/forage/rest）、ihz（最近 hazard 真距）、是否 fallback 步（v10_mt_logs）、是否 guard fire（v3_r5_fires）、是否 snap（p1_snaps/v8_hzs_snaps 步）；
  - 首击步与 base 轨迹分歧步（R5c 何时偏离 base）。
- **R4x 对照**：R4x regs_Z 命同样归因（t=0 rest 级联）。

## 3. 判词树（冻结）

- **D1_chaos_inherent**：R5c regs_Z 命的首击/分歧源于 t=0 早期微扰级联（分歧步早、击步无 snap/guard 直接触发），与 R4x regs_Z 同性质 ⇒ **混沌固有**，owner 放宽 regs_Z 门有据。
- **D2_new_z_channel**：R5c regs_Z 命的击步直接由 snap/guard 触发（击步∈snap/guard fire 步，或 guard 改道后走入 hazard）⇒ **新 Z 通道**，须修机制，不宜放宽。
- **D3_mixed**：两带 regs_Z 命性质不同（一混沌一新通道）⇒ 混合，须分别处理。
- **D4_insufficient**：regs_Z 命=0（重放未复现 1253）或归因数据不足 ⇒ 诊断无效，查装置。

## 4. 可行性三件套

1. **效应量与分辨率**：每带 1 个 regs_Z 命（共 2），样本极小⇒逐命深度归因（非统计），分辨率=逐击步。
2. **地板效应**：regs_Z 命=2>0（非地板）；若重放=0 则装置漂移（D4）。
3. **先验与真值距离**：1253 R4x regs_z=3/1 先验混沌产 Z 回归；R5c regs_z=1≤R4x 先验可能混沌固有。核心可证伪点：regs_Z 命击步是否 snap/guard 直接触发。

## 5. 制度补丁六条核对

- ①判词树确认分支可达：D1–D4 非空设。
- ②分母非零：regs_Z 命=2。
- ③无恒保守扰动：诊断非扰动。
- ④口径无自加约束：复用 1253 同装置同带。
- ⑤oracle 天花板：非 oracle。
- ⑥headline 不超证据：样本 2 命，归因是定性非统计；不自主改判据（owner 项）。

## 6. 预期产物

- `scripts/regsz_diag.py`（重放 + regs_Z 命逐击归因）。
- `results/regsz_diag_20261114.json`（per_band regs_Z 命归因 + R4x 对照 + verdict）。
- 结果文档 docs/1257。

## 7. 边界

- 不改 src/、不改默认值、不改 registered_*、不改 1253 原文、**不自主改 regs_Z 判据**。
- 零新带（复用 2260100/2261100）；results/ 只追加。
- 资源：内存 16.01GB ⇒ workers=4；affinity=0xFFFF（前 16 核，避让 GLM v12 后 16 核）、BelowNormal；外部进程（PID 43588 GLM/20532 kimi）不碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。