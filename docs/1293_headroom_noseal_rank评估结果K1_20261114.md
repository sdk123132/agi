gaps_considered: none

# 1293 — headroom_noseal rank 评估结果：K1_noseal_rank_better（chain，离线四带，零新带零 src）

- 日期：2026-11-14（实测 Get-Date，Asia/Shanghai）
- 线：chain（因果认证线；零新带，离线复用 1282/1285 产物）
- 预注册：docs/1292
- 产物：results/headroom_noseal_rank_20261114.json；脚本 scripts/headroom_noseal_rank.py
- 判词：**`K1_noseal_rank_better`**（四带 headroom_noseal rank 均严格优于 headroom_seal）

## 1. 核心结论

按 ChainLearner 正式 Score.rank=(-correct, errors, width)（correct=coverage-errors 领先，lower better），**headroom_noseal 在四带均严格优于 headroom_seal**（forage 口径；1282 两带全局口径同结论）：

| 带 | noseal correct | seal correct | Δcorrect | noseal err | seal err | noseal width | seal width | rank 优 |
|---|---|---|---|---|---|---|---|---|
| stage6 | 3442 | 2235 | **+1207** | 174 | 117 | 9524.5 | 7786.0 | noseal |
| stage6b | 2999 | 2964 | +35 | 92 | 74 | 7973.5 | 7844.5 | noseal |
| 2266000 | 3083 | 3047 | +36 | 73 | 55 | 6797.0 | 6658.0 | noseal |
| 2266100 | 2667 | 2657 | +10 | 88 | 89 | 7952.0 | 8284.0 | noseal |

**关键洞察**：coverage 恢复带来的 correct 增益（+1207/+35/+36/+10）超过 errors 略升的代价⇒按正式 rank（correct 领先 deliberate，避免沉默奖励），headroom_noseal 是更优配置。band2266100 noseal 甚至 errors 更低（88<89）＋width 更紧（7952<8284）⇒全面优。

## 2. 口径与权衡披露

- **forage 口径主**（1282/1285 都有 forage_coverage/forage_errors）；**全局口径对照**（1282 stage6/stage6b 有全局 errors/coverage）：两口径同结论 noseal_better。
- **errors 略升是真实代价**：stage6 117→174（+57）、stage6b 74→92（+18）、band2266000 55→73（+18）；但 correct 领先使 rank 仍 noseal 优。**rank 口径下「errors 略升换 coverage 恢复」净值为正**（correct 增益>errors 代价）。
- **width 代价**：stage6 noseal width 9524>seal 7786（+22%），但 correct 领先（rank 第一分量）使 width 劣势不影响排序。
- **容易带效应小**：band2266000 Δcorrect 仅 36（full baseline 极低），rank 差异小但方向一致。

## 3. 采纳评估（技术证据齐备，采纳须 owner）

**rank 评估为 owner 采纳决策提供强技术证据**：
- 独立带复现已成立（1285 硬规则 3）＋正式 rank 四带 noseal 优（本轮 K1）⇒headroom_noseal 作为 chain 过拟合修复配置（headroom bin＋no_seal）的技术依据充分。
- **但采纳仍须 owner 价值权衡**（1285 §5.5）：①errors 略升虽 rank 净正但是绝对代价（owner 可能偏好低 errors）；②装置限定（Stage6 S 协议，不外推）；③no_seal 放弃 carve 是机制选择（1255 三静态 guard 否证后的新解）。
- **本轮不自主采纳**：rank 评估是技术前置，采纳决策（尤其 errors 绝对代价的价值权衡）须 owner 拍板。放权允许自主采纳基线，但 1282/1285 引用纪律明确此为 owner 价值权衡项，本轮尊重该标注。

## 4. 引用纪律

- 引 headroom_noseal rank 须同引：K1 四带 noseal rank 优（correct 领先）＋errors 略升是真实绝对代价（rank 净正但 owner 可能偏好低 errors）＋装置限定 Stage6 S 协议＋采纳须 owner 权衡＋forage/全局两口径同结论。
- headline 不超证据：rank 口径 noseal 优是技术结论，非「已采纳」；复现≠采纳≠rank 优自动采纳。

## 5. 判词树可达性检查（1283 v3.4 五项）

①K1 可达（四带 noseal_better）；②ceiling/地板：容易带 Δcorrect 36 小但方向一致须披露；③口径：forage 主＋全局对照同结论＋rank 元组 correct 领先；④无差异分离：无 no_diff（四带均严格优）；⑤混合披露：无 K4 带依赖（四带方向一致）。