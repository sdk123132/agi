# docs/1266 — 预注册：forage 增益结构探针（方向 B 可行性，固定 meal vs 资源剩余决定，两带）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 20:3x）
- 线：chain（因果认证线）
- 上游：docs/1095（方向 B：forage 增益建模为资源剩余函数）；docs/1263（max_width 无 Pareto 拐点，width 代价）；docs/1233（粮余 bin 粗 97% 反例丢弃）
- 性质：scripts 层离线探针（读 Stage6/6b fit/val 日志 forage 转移，量化增益结构），零新带零 src。
- 授权：owner 本会话直接确认放权（D-2026-11-14-01）后推进。

## 1. 科学问题

1263 证 max_width 放宽降 errors 但 width 大增（无拐点）。1095 方向 B 提出更根本路径：**forage 增益 ≈ 资源剩余函数**（区间自然窄，避免 width 代价）。但 _forage 公式 gained=min(meal=25, remaining, headroom=100−energy)。**关键问题**：forage 增益主要由什么决定？若多数 gained=meal（固定，headroom 充足且 remaining≥25），则方向 B（资源剩余函数）只适用少数低剩余转移，主部分用固定 meal 即可；若多数 gained=remaining（资源剩余决定），方向 B 适用。本轮量化结构，判方向 B 可行性与适用比例。

## 2. 装置（读 Stage6/6b 日志 forage 转移）

- 复用 fine_grain_bin_experiment（BANDS/load_trans/FINE_VOCAB）。
- 两带：stage6（2204700）/ stage6b（2204900），fit+val forage 转移（gained>0）。
- 每 forage 转移记录：d_energy（实际 gained）、remaining（_nearest_resource_remaining）、headroom（100−pre.energy）、meal=25。
- **分类**（gained>0）：
  - **fixed_meal**：gained=meal（remaining≥meal 且 headroom≥meal）⇒ 固定增益，区间 [25,25] 自然窄。
  - **remaining_limited**：gained=remaining<meal（资源剩余不足）⇒ 方向 B 适用（gained≈remaining）。
  - **headroom_limited**：gained=headroom<meal（能量近满）⇒ gained≈headroom。
- 量化各类占比 + gained 分布 + remaining/headroom 分位数。

## 3. 判词树（冻结）

- **G1_fixed_meal_dominant**：fixed_meal 占比 ≥ 0.5 ⇒ 多数 forage 增益固定 meal，方向 B（资源剩余函数）只适用少数；chain 主部分用固定 meal 区间即可窄，方向 B 收益有限。
- **G2_remaining_dominant**：remaining_limited 占比 ≥ 0.5 ⇒ 多数增益资源剩余决定，方向 B 适用（建模 gained≈remaining 区间自然窄）。
- **G3_mixed**：两者均 < 0.5 ⇒ 混合，须分段建模（固定 meal + 资源剩余 + headroom）。
- **G4_device_drift**：forage 转移数=0 或字段缺失 ⇒ 探针无效。

## 4. 可行性三件套

1. **效应量与分辨率**：Stage6/6b forage 转移数千，分辨率=逐转移；占比精确到 1%。
2. **地板效应**：forage 转移>0（1237 forage_cov 2368/3073）；若 fixed_meal=0 则全 remaining/headroom（G2/G3）。
3. **先验与真值距离**：meal=25，资源初始 remaining 多≥25（1233 样本 75→50），headroom 多≥25（energy 多<75）⇒ 先验 fixed_meal 可能主导（G1）。核心可证伪点：fixed_meal 占比是否 ≥0.5。

## 5. 制度补丁六条核对

- ①判词树确认分支可达：G1–G4 非空设。
- ②分母非零：forage 转移>0。
- ③无恒保守扰动：离线探针。
- ④口径无自加约束：用 _forage 公式同口径（meal/remaining/headroom）。
- ⑤oracle 天花板：非 oracle。
- ⑥headline 不超证据：本装置两带；结构探针非改进实验；方向 B 可行性是适用比例非实际收益。

## 6. 预期产物

- `scripts/forage_gain_model_probe.py`（读日志量化增益结构）。
- `results/forage_gain_model_20261114.json`。
- 结果文档 docs/1267。

## 7. 边界

- 不改 src/、不改默认值、不改 registered_*、不改 1095/1263 原文。
- 零新带（复用 Stage6/6b 日志）；results/ 只追加。
- 资源：内存 16.09GB ⇒ workers=4；affinity=0xFFFF、BelowNormal；外部进程未碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。