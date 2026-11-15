# docs/1263 — 结果：max_width 扫描 P2 无 Pareto 拐点（errors 降必伴 width 增），mw4 权衡点 / mw10 errors 最优（width 5–7×）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 20:2x；预注册 docs/1262 先落盘，判据一字未改）
- 线：chain（因果认证线）
- 判决词：**`P2_tradeoff_monotone`**（两带一致，无 Pareto 拐点）
- 产物：`results/seal_maxwidth_scan_20261114.json`；脚本 `scripts/seal_maxwidth_scan.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层 max_width 参数（src/ 未改，默认 2.5 不动），零新带。

## 1. 主结果（五臂 fine 词汇 + 标准 seal，两带）

### stage6（mw2.5 baseline err 457 / width 5189.5）

| 臂 | forage_err | forage_cov | width | err_ratio | width_ratio |
|---|---|---|---|---|---|
| mw2.5 | 457 | 2368 | 5189.5 | 1.0 | 1.0 |
| mw4.0 | 319 | 3394 | 13401.0 | 0.698 | **2.582** |
| mw6.0 | 288 | 3394 | 19359.0 | 0.630 | 3.730 |
| mw8.0 | 274 | 3394 | 24449.0 | 0.600 | 4.711 |
| mw10.0 | 83 | 3615 | 37697.5 | **0.182** | 7.264 |

### stage6b（mw2.5 baseline err 523 / width 6287.0）

| 臂 | forage_err | forage_cov | width | err_ratio | width_ratio |
|---|---|---|---|---|---|
| mw2.5 | 523 | 3073 | 6287.0 | 1.0 | 1.0 |
| mw4.0 | 505 | 3073 | 8499.0 | 0.966 | 1.352 |
| mw6.0 | 329 | 3073 | 15078.0 | 0.629 | 2.398 |
| mw8.0 | 314 | 3073 | 17237.5 | 0.600 | 2.742 |
| mw10.0 | 63 | 3090 | 32271.5 | **0.121** | 5.133 |

## 2. 核心发现：无 Pareto 拐点，errors/width 纯权衡

### 2.1 判据：无臂满足「errors 减半 + width≤3×」

P1 拐点定义：err_ratio ≤ 0.5 且 width_ratio ≤ 3.0。**两带均无臂满足**：
- stage6：mw4.0 width_ratio 2.58≤3 但 err_ratio 0.698>0.5；mw10.0 err_ratio 0.182≤0.5 但 width_ratio 7.26>3。
- stage6b：mw6.0/8.0 width_ratio≤3 但 err_ratio 0.63/0.60>0.5；mw10.0 err_ratio 0.121 但 width_ratio 5.13>3。
⇒ **P2_tradeoff_monotone**：errors 降必伴 width 增，无免费拐点。

### 2.2 关键非线性：errors 大降集中在 mw8→10

- stage6：mw2.5→8.0 errors 缓降（457→274，err_ratio 0.60），**mw8→10 骤降**（274→83，err_ratio 0.60→0.18）。
- stage6b：mw8→10 骤降（314→63，0.60→0.12）。
- **机制**：资源剩余值域大（no_cand_sample 75→50），widen 区间需 width≥~10 才能吸收大部分反例；mw<8 时区间不够宽，反例仍触发分裂（errors 缓降）；mw≥10 区间够宽，widen 吸收（errors 骤降）。**这解释了 1259 mw10 errors 大降而 mw5 中等**。

### 2.3 权衡前沿（供 owner 采纳决策）

| max_width | errors 收益 | width 代价 | 适用偏好 |
|---|---|---|---|
| 4.0 | 中等（−30%/−3%） | 小（2.6×/1.4×） | 重精确可读 |
| 6.0–8.0 | 中等（−37~40%） | 中（2.4–4.7×） | 折中 |
| 10.0 | 大（−82%/−88%） | 大（5–7×） | 重 errors/coverage |

**无拐点意味着采纳是价值权衡**（精确 vs 准确），非技术最优解。须 owner 决定偏好。

## 3. 与 1259 的闭环

1259 三点（2.5/5.0/10.0）显示 errors 降 width 增；本轮五点扫描确认**单调权衡无拐点**，并揭示 mw8→10 非线性骤降（资源剩余值域机制）。细化 bin 过拟合的 max_width 缓解路径**有收益但必有 width 代价**。

## 4. 判词树执行核对（制度补丁①）

预注册 P1–P5。mw2.5 自检两带偏差 0 ⇒ 非 P5。两带无臂满足拐点 ⇒ 非 P1；errors 有降（mw10 err_ratio<0.5）⇒ 非 P3；⇒ P2。确认分支可达且达到。

## 5. 局限（headline 不超证据）

1. **无拐点是本装置读数**：两带一致 P2，但其他装置/词汇可能有拐点；不推广「max_width 永远无拐点」。
2. **width 代价须同引**：errors 收益必伴 width 增，headline 不写「max_width 纯改进」。
3. **拐点是候选非采纳**：采纳须 rank 评估（含 −width）+ 两带一致 + owner 偏好。
4. **stage6b coverage ceiling**：mw 各臂 coverage 几乎不变（3073），coverage 收益仅 stage6。

## 6. 下一步

1. **max_width 采纳权衡（owner 项）**：无拐点 ⇒ 价值权衡；若 owner 重 errors 选 mw10（width 5–7×），重精确选 mw4（errors −30%）。须 rank 评估 + 新预注册。
2. **forage 增益建模（1095 方向 B）**：预测增益≈资源剩余（区间自然窄），可能比 max_width 放宽更根本（避免 width 代价）。
3. **细化 bin + max_width 联合**：若 owner 接受 width 代价，细化 bin（1237）+ mw10 联合 errors 大降 + coverage 恢复。
4. **主线 owner 决策 regs_Z 硬门**（1257/1261 证据链齐备）。

## 7. 边界与纪律自查

- 不改 src/、不改基线、不改默认值（MAX_CLAIM_WIDTH=2.5 不动）、不改 1262 原文。
- 零新带；results/ 只追加。
- 资源：内存 16.48GB（workers=4）、affinity=0xFFFF、BelowNormal、100.7s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；两带一致 P2
- [x] headline 不超证据：无拐点；errors 降必伴 width 增；权衡非技术最优
- [x] 日期真实；编号 1263 接续；gaps_considered 行首 none