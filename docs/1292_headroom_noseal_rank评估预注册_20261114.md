gaps_considered: none

# 1292 — headroom_noseal rank 评估预注册（chain，离线用 1282/1285 产物，零新带零 src）

- 日期：2026-11-14（实测 Get-Date 23:55，Asia/Shanghai）
- 线：chain（因果认证线；band_chain 轴，本轮零新带，离线复用 1282/1285 已消耗带产物）
- 性质：**采纳评估的技术前置（rank 评估），非采纳**。docs/1285 §5.5 明确「复现≠采纳：headroom_noseal 采纳须 rank 评估＋owner 权衡」。本轮用 ChainLearner 的 Score.rank 正式量化 headroom_noseal vs headroom_seal vs full_seal/full_noseal 的 errors/coverage/width 权衡，为 owner 采纳决策提供技术证据。**采纳本身须 owner 价值权衡**（errors 略升换 coverage 恢复，1282/1285 引用纪律明确这是 owner 价值权衡非技术最优解），本轮不自主采纳。
- 层级：scripts 层（离线读 results/headroom_noseal_20261114.json[1282 Stage6/6b]＋results/headroom_noseal_replicate_20261114.json[1285 band 2266000/2266100]，import Score；src/ 未改、results/ 只追加、零新带）。

## 1. 背景（已读码核实）

- Score.rank=(-correct, errors, width)，correct=coverage-errors，lower better（learn.py:Score）。correct 领先 deliberate（避免沉默奖励：abstain 几乎无 errors 但 correct 低）。
- headroom_noseal 独立带复现已成立（1285 两带 coverage 恢复＋errors 比 full 低 54%/92%，硬规则 3 满足）。
- 权衡：headroom_noseal vs headroom_seal errors 略升（stage6 117→174 / stage6b 74→92 / band2266000 55→73 / band2266100 89→88）但 coverage 恢复（forage_cov 2352→3616 / 3038→3091 / 3102→3156 / 2746→2755）。

## 2. 评估方法（离线 rank，统一 forage 口径）

- 数据：1282 产物（stage6/stage6b，含 forage_errors/forage_coverage/width）＋1285 产物（band2266000/2266100，含 forage_errors/forage_coverage/width）。
- **口径**：用 forage 口径（forage_coverage/forage_errors）算 correct=forage_coverage-forage_errors，rank=(-correct, forage_errors, width)。两产物都有 forage 字段，统一可比。width 是全局 width（产物唯一 width 字段）。**披露**：1282 另有全局 errors/coverage，本轮用 forage 口径（与 1285 一致）；全局口径 rank 另算作对照（1282 有全局字段）。
- 每带比较四臂（headroom_seal/headroom_noseal/full_noseal/full_seal[1285 有]）rank 排序；重点 headroom_noseal vs headroom_seal。
- **不采纳**：rank 评估只量化权衡，采纳须 owner 拍板（价值权衡）。

## 3. 判词树（冻结；可达性检查 1283 v3.4 五项）

- `K1_noseal_rank_better`：所有带 headroom_noseal rank 严格优于 headroom_seal（correct 更高或 errors 更低或 width 更紧，按 rank 元组字典序）。
- `K2_tradeoff`：headroom_noseal 与 headroom_seal rank 互有优劣（如 correct 高但 errors 也高）⇒须 owner 权衡（预期最可能：coverage 恢复使 correct 升但 errors 略升）。
- `K3_seal_better`：所有带 headroom_seal rank 严格优于 headroom_noseal。
- `K4_mixed_band`：带间方向不一致（某带 noseal 优某带 seal 优）⇒带依赖须披露。
- **可达性**：K1/K2/K3/K4 互斥覆盖。**ceiling/地板**：容易带（band2266000 full baseline 极低）correct 差异小，rank 差异可能由 width 主导须披露。**口径**：forage 口径 vs 全局口径须分别算并披露（1282 有全局字段）；rank 元组字典序 correct 领先。**无差异分离**：rank 相等（correct/errors/width 全同）须单独标 no_diff 非 K1/K3。**混合披露**：K4 带依赖不得池化掩盖。

## 4. 可行性预检三件套

- **效应量与分辨率**：rank 是精确元组比较（correct/errors 整数＋width 浮点），分辨率足够；correct=forage_cov-forage_err 精确计数。
- **地板效应**：容易带 band2266000 forage baseline 极低（158），correct 差异小（headroom_seal correct=3102-55=3047 vs noseal 3156-73=3083，差 36）；正常带差异大。rank 差异可能 width 主导须披露。
- **先验与真值距离**：先验 headroom_noseal coverage 恢复使 correct 升但 errors 略升⇒K2_tradeoff 最可能（rank correct 领先可能 noseal 优，但 errors 升是代价）。**「有空间」前置**：本轮是 rank 评估非增益实验，不需 oracle−dflt≥5pp；采纳须 owner 权衡。

## 5. 资源与纪律

workers=1（离线读产物，轻量）；零新带；src/ 未改；results/ 只追加（headroom_noseal_rank_20261114.json）。**不自主采纳**（owner 价值权衡）；不改 1282/1285 原文（硬规则 4）。

## 6. 判词树可达性检查（1283 v3.4 五项）

①K1/K2/K3/K4 互斥覆盖＋no_diff 单独标；②ceiling/地板：容易带 correct 差异小 width 可能主导须披露；③口径：forage vs 全局分别算＋rank 元组字典序 correct 领先；④无差异分离：rank 全同标 no_diff；⑤混合披露：K4 带依赖不池化。