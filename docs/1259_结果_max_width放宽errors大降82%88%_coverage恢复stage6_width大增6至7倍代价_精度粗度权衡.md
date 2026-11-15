# docs/1259 — 结果：max_width 放宽 errors 大降 82%/88% + coverage 恢复（stage6），但 width 大增 6–7 倍代价（精度/粗度权衡）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 20:0x；预注册 docs/1258 先落盘，判据一字未改）
- 线：chain（因果认证线）
- 判决词：**stage6 `V1_width_relaxes_coverage` / stage6b `V3_no_effect`（coverage ceiling）**；overall mixed_or_other；**核心：errors 大降两带稳健，width 大增是代价**
- 产物：`results/seal_maxwidth_20261114.json`；脚本 `scripts/seal_maxwidth_experiment.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层 max_width 参数（src/ 未改，MAX_CLAIM_WIDTH=2.5 默认不动），零新带。

## 1. 主结果（三臂 fine 词汇 + 标准 seal，两带）

### stage6

| 臂 | forage_err | forage_cov | total_err | width | claims | carves |
|---|---|---|---|---|---|---|
| mw2.5 | 457 | 2368 | 496 | 5189.5 | 23 | 55 |
| mw5.0 | 307 | 3394 | 346 | 17240.0 | 18 | 41 |
| **mw10.0** | **83** | **3615** | **122** | **37697.5** | 9 | 9 |

- mw10.0 vs mw2.5：errors **−82%**（457→83）、coverage **+53%**（2368→3615，cov_ratio 1.527）、width **7.3×**（5189→37697）、carves 55→9。⇒ **V1**。

### stage6b

| 臂 | forage_err | forage_cov | total_err | width | claims | carves |
|---|---|---|---|---|---|---|
| mw2.5 | 523 | 3073 | 546 | 6287.0 | 18 | 44 |
| mw5.0 | 481 | 3073 | 504 | 14359.0 | 16 | 35 |
| **mw10.0** | **63** | **3090** | **86** | **32271.5** | 7 | 5 |

- mw10.0 vs mw2.5：errors **−88%**（523→63）、coverage 几乎不变（3073→3090，ceiling）、width **5.1×**（6287→32271）。⇒ **V3**（coverage 无恢复空间，非 max_width 无效）。

## 2. 核心发现：max_width 是精度/粗度权衡旋钮

### 2.1 机制

放宽 max_width（widen 上限）⇒ 反例来时 widen 后区间仍 ≤ max_width ⇒ **widen 吸收反例**（不分裂子边）⇒ claims 减少（23→9/18→7）、carves 大减（55→9/44→5）⇒ coverage 恢复（少 carve）+ errors 大降（宽区间含真值）。**代价：width 大增**（区间变宽，预测变粗）。

### 2.2 errors 大降两带稳健，coverage 恢复带依赖

- **errors 大降两带一致**（−82%/−88%）⇒ 放宽 max_width 降 errors 稳健。
- **coverage 恢复带依赖**：stage6 恢复 +53%（mw2.5 塌缩有恢复空间）；stage6b 几乎不变（mw2.5 已 ceiling 3073，无恢复空间）⇒ stage6b V3 是 ceiling 非无效。

### 2.3 width 大增是核心代价（因果框架可读性张力）

- width 5189→37697（7.3×）/6287→32271（5.1×）。宽区间预测「能量变化在 [−20,+30]」虽含真值（errors 低）但**不精确**。
- **因果框架主张精确可读区间**；max_width 放宽用粗区间换低 errors，是精度/粗度权衡。**rank 评分含 −width**（learn.py Score.rank），width 大增 ⇒ rank 降 ⇒ 采纳评估须权衡。
- **不是免费午餐**：errors 大降伴随 width 大增，不可只报 errors 降。

## 3. 与 1237/1255 的闭环

- 1237：细化 bin errors 大降但 coverage 塌（max_width=2.5 限制 widen）。
- 1255：安全条件修 seal 三方向否证。
- **1259：放宽 max_width 是另一路径——widen 吸收反例降 errors + 恢复 coverage，但 width 大增**。seal 张力（1255）可通过放宽 max_width 缓解（少分裂少 carve），代价是预测粗度。

## 4. 判词树执行核对（制度补丁①）

预注册 V1–V5。mw2.5 自检两带偏差 0 ⇒ 非 V5。stage6 mw10.0 cov_ratio 1.527≥1.1 且 err_ratio 0.182≤1.1 ⇒ V1；stage6b cov_ratio 1.006<1.1 ⇒ V3（ceiling）。两带不一致 ⇒ mixed_or_other。确认分支可达且达到。

## 5. 局限（headline 不超证据）

1. **width 大增是代价**：headline 须同引「errors 大降但 width 6–7×」，不写「max_width 放宽纯改进」。
2. **coverage 恢复带依赖**：stage6 恢复/stage6b ceiling；errors 降两带稳健。
3. **粗区间预测**：width 大增意味着预测不精确，因果框架可读性优势削弱；是否可接受须 owner 权衡。
4. **本装置两带**：不外推；max_width 最优值（5.0 vs 10.0）须更多带 + rank 评估。
5. **诊断非采纳**：max_width 调整须采纳评估（rank 含 width，两带一致）。

## 6. 下一步

1. **max_width 采纳权衡（owner 项）**：errors 大降（−82%/−88%）vs width 大增（6–7×）；若 owner 接受粗区间，max_width=5.0 或 10.0 可缓解 chain 过拟合（errors + coverage）。须 rank 评估 + 两带一致 + 新预注册。
2. **max_width 中间值扫描**（4.0/6.0/8.0）：找 errors/width  Pareto 前沿（errors 降而 width 可控的拐点）。
3. **细化 bin + max_width 联合采纳评估**：细化 bin（1237）+ max_width 放宽（1259）联合，errors 大降 + coverage 恢复，width 代价权衡。
4. **forage 增益建模（1095 方向 B）**：比 bin/max_width 更根本（预测增益≈资源剩余，区间自然窄）。

## 7. 边界与纪律自查

- 不改 src/（max_width 参数）、不改基线、不改默认值（MAX_CLAIM_WIDTH=2.5 不动）、不改 1258 原文。
- 零新带；results/ 只追加。
- 资源：内存 16.59GB（workers=4）、affinity=0xFFFF、BelowNormal、64.8s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；两带不一致如实记
- [x] headline 不超证据：errors 大降但 width 大增须同引；精度/粗度权衡；coverage 恢复带依赖
- [x] 日期真实；编号 1259 接续；gaps_considered 行首 none