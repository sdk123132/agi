# docs/1239 — 结果：探索增强 p_body 无益有害，harvest_first 是存活关键（两带确立），1235 探索不足假设否证

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 17:2x；预注册 docs/1238 先落盘，判据一字未改）
- 线：主线（算法存活线）
- 判决词：**`harvest_first_critical_replicated`**（两带确立）+ **`explore_enhancement_no_benefit`** + 1235 探索不足假设否证
- 产物：`results/explore_horizon_6200000_20261114_v2.json`、`results/explore_horizon_6300000_20261114_v2.json`；脚本 `scripts/explore_horizon_experiment.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层实验（frontier_horizon_mult/harvest_first 既有参数，src/ 未改），新带 6200000/6300000。

## 1. 主结果（四臂，两带）

| 臂 | 配置 | 带 6200000 alive | 带 6300000 alive | disc | cov |
|---|---|---|---|---|---|
| **base** | v0.16 harvest_first=True, mult1.0 | **26** | **21** | 22.65/22.69 | 0.914/0.914 |
| **nf10** | harvest_first=False, mult1.0 | **4** | **2** | 22.95/22.59 | 0.922/0.909 |
| **nf15** | harvest_first=False, mult1.5 | **0** | **1** | 22.31/22.84 | 0.904/0.919 |
| **nf20** | harvest_first=False, mult2.0 | **1** | **0** | 22.78/21.58 | 0.919/0.873 |

**nf10 vs base（harvest_first 解除效应）**：Δalive **−22/−19**，CI [−0.3875,−0.1625]/[−0.35,−0.1375]（下界<0）⇒ **两带确立：harvest_first 是 p_body 存活关键**。

**nf15/nf20 vs nf10（探索增强效应）**：Δalive −4/−3（带 6200000）、−1/−2（带 6300000），discovered 几乎不变 ⇒ **探索增强无益甚至有害**。

## 2. 核心结论

### 2.1 harvest_first 是 p_body 存活关键（两带确立）

解除 harvest_first（nf10）存活暴跌 26→4 / 21→2（−22/−19，CI 下界<0）。**harvest_first 不是「压制探索的坏机制」，而是 knife-edge 世界（p_body 预算极紧）的存活保障**——优先收割已知食物避免饿死。

### 2.2 探索增强无益有害

frontier_horizon_mult 1.5/2.0（探索增强）在 harvest_first=False 下：存活不增反降（nf15/nf20 ≤ nf10），discovered 几乎不变（覆盖率已 0.91 高）。**p_body 预算极紧，探索耗预算降存活；且覆盖率已高，探索增不了发现**。

### 2.3 1235「探索腿不足致信息失败」假设否证

1235 推测 pure_info 命 rest_frac 0.496（探索腿不足）⇒ 信息失败，建议增探索。**本轮否证**：
- 增探索（nf15/nf20）discovered 不增（覆盖率已 0.91，远处食物不是「没探索」而是「预算够不着」）。
- 增探索存活反降（预算耗于探索）。
- **信息失败的真因是预算/路由锁死（1215 的 461/533），非探索倾向不足**。rest_frac 高是 knife-edge 世界的节能适应，不是「探索不够」。

## 3. 自我更正（v1 装置失败）

**v1 错误**：初版三臂（base/h15/h20）均在 harvest_first=True（V015）下变 frontier_horizon_mult ⇒ 三臂全同（param_effective=False）。**根因**（读码）：harvest_first=True 时 front_target 被强制设 None、front_value=0（harvest_first_block）⇒ frontier_horizon_mult 无论多大都被压制 ⇒ 无效。

**修正**：v2 四臂隔离——base（harvest_first=True）/nf10/nf15/nf20（harvest_first=False + mult 1.0/1.5/2.0），先解除 harvest 压制再测 mult。v1 产物保留不删。

**教训**：参数干预须先读码确认它在该配置下真生效（harvest_first 压制 frontier）；不能假设参数有效。

## 4. 判词树执行核对（制度补丁①）

预注册 V1–V5。v1 param_effective=False ⇒ V5（装置失败，如实记）。v2 参数生效，nf10 vs base Δalive −22/−19 CI 下界<0 ⇒ harvest_first 关键确立；nf15/nf20 探索增强 V2/V3/V4（无益）。确认分支可达且达到。

## 5. 局限（headline 不超证据）

1. **p_body 本装置**：knife-edge 预算极紧世界；结论不推广到预算宽松世界（那里探索可能有益）。
2. **frontier_horizon_mult 是探索倾向非保证发现**：覆盖率已 0.91，探索增不了发现是 ceiling 效应。
3. **harvest_first 关键 ≠ 不可改进**：harvest_first 保障存活，但信息失败（60.8%）仍需其他杠杆（预算/路由，非探索）。
4. **新带 6200000/6300000**：两带确立 harvest_first 关键，但探索增强无益是方向性（两带一致无益）。

## 6. 下一步

1. **信息失败真靶点转预算/路由**（1215 的 461/533 预算锁死）：探索倾向已否证，下一步测预算分配/路由改进（如 harvest 链优化、移动预算重构）。
2. **harvest_first 机制保护**：v0.16 采纳已含 harvest_first，本轮证其关键性，采纳决策加固。
3. **funnel 价值上界**：BA 最优是「全序+移动预算重构」（1215），funnel 蒸馏须含预算重构非仅换序。

## 7. 边界与纪律自查

- **不改 src/**（frontier_horizon_mult/harvest_first 既有参数）、不改基线、不改默认值。
- **不改** docs/1235/1215/1238 原文（硬规则 4）；本轮否证 1235 假设另记。
- **新带**：6200000/6300000（grep 内容级核实空闲，避开 funnel 预留），登记 band_algorithm。
- 资源：内存 8.25GB（workers=4）、affinity=0xFFFF、BelowNormal、3.2s/带；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；负结果如实记
- [x] 自我更正：v1 harvest_first 压制 frontier_horizon_mult，读码修正四臂，v1 保留
- [x] headline 不超证据：p_body 本装置；探索无益是 ceiling+预算；harvest_first 关键两带确立
- [x] 日期真实；编号 1239 接续；gaps_considered 行首 none