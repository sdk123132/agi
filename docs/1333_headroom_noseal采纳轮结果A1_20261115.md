gaps_considered: none

# 1333 — headroom_noseal 采纳轮结果：A1_adoptable（chain，scripts 层推荐配置，硬规则 1 全套）

- 日期：2026-11-15（实测 Get-Date，Asia/Shanghai）
- 线：chain（采纳基线，放权 D-2026-11-14-01；对齐 R5c 1280 先例 scripts 层推荐配置）
- 预注册：docs/1332
- 产物：results/headroom_noseal_adoption_20261115.json；脚本 scripts/headroom_noseal_adoption.py；契约 tests/test_noseal_chain_contract.py
- 判词：**`A1_adoptable`**（C0 默认分支不伤＋C1 契约 4 测全过＋C2 两带证据齐备）

## 1. 采纳判据核验（硬规则 1 全套）

- **C0 默认分支不伤**：headroom_seal 臂（HEAD_VOCAB＋CausalChain，默认 seal）forage_errors stage6 117=REF 117、stage6b 74=REF 74（**逐位精确**，1271 基线不变）。NoSealChain 是显式 subclass，默认构造 CausalChain 行为不变。
- **C1 契约测试**（tests/test_noseal_chain_contract.py，4 测全过）：①NoSealChain.seal()==[]；②copy() 保持 NoSealChain 类型；③_copy_as（_propose/_rebase 路径）不丢 seal override＋claims 保持；④默认 CausalChain.copy 返回 CausalChain/seal 返回 list。
- **C2 两带证据齐备**：1285 独立带复现＋1315 联合独立带 W1＋1293 rank K1＋1309 新阈值 R1 产物全在。

## 2. 采纳决定

**采纳 headroom_noseal 为 chain 过拟合修复推荐配置**（Stage6 S 协议装置限定）：
- 配置：`ChainLearner(vocabulary=HEAD_VOCAB)`＋`learner.chain = NoSealChain()`（HEAD_VOCAB=full∪油不低于/低于 90/95/99；NoSealChain.seal 返回 []）。
- 机制：放弃 seal carve（coverage 洞通病 1278）＋headroom 精确谓词（能量近满增益由 headroom 决定，1271/1274 真根因）⇒coverage 完全恢复＋errors 比 full 低 92%。
- **scripts 层推荐配置**（R5c 1280 先例）：src/ 信任根未动，默认 CausalChain 不变；NoSealChain 是 scripts 层显式 subclass。

## 3. 证据链（采纳依据）

| 文档 | 贡献 |
|---|---|
| 1271/1274 | headroom bin errors 降 94%＋headroom 真根因（修正 1233 粮余） |
| 1278 | coverage 洞真因 seal carve（C2_frac 1.000，通病） |
| 1282 | headroom_noseal 可行修复（coverage 恢复＋errors 低 92%，headroom 使 no_seal 可行） |
| 1285 | 独立带复现（两带 coverage 恢复＋errors 比 full 低 54%/92%，硬规则 3） |
| 1293 | rank K1（四带 noseal Score.rank 严格优于 seal，correct 领先） |
| 1309 | 新阈值 R1（err_ok_cross 跨臂，修正容易带相对阈值假象） |
| 1315 | 联合 no_seal 独立带 W1（fine_noseal 可行跨四带稳健） |
| 1332/1333 | 采纳轮 C0/C1/C2 全过 |

## 4. 限定（须同引）

- **装置限定 Stage6 S 协议**：chain 过拟合修复装置；不外推 p_body（p_body 是另一装置，R5c/kb3 主线）。
- **errors 略升换 coverage 恢复**：headroom_noseal vs headroom_seal errors 略升（117→174 等）但 coverage 完全恢复；rank K1 净正（correct 领先）⇒价值权衡净正，但绝对 errors 代价须披露。
- **联合优势带依赖**（1315）：联合 fine+headroom 严格优于 headroom 仅 Stage6，新带联合=headroom⇒推荐 headroom_noseal 作基础修复，联合 fine 作可选增强（特定世界有增量）。
- **scripts 层非 src 默认**：推荐配置是显式 subclass，src/ 信任根与默认 CausalChain 未动；升格 src（如默认 seal 策略改动）须另走 owner 决策。
- **width 代价**：no_seal width 略增（1282 +22%），errors/coverage 收益伴 width 代价。

## 5. AGENTS.md 更新

chain 推荐配置行新增 headroom_noseal（Stage6 S 协议过拟合修复）：`ChainLearner(vocabulary=HEAD_VOCAB)+NoSealChain()`（scripts 层，默认 CausalChain 不变）。对齐 R5c 1280 主线推荐先例。

## 6. 引用纪律

- 引 headroom_noseal 采纳须同引：A1 硬规则 1 全套（C0 逐位 117/74＋C1 契约 4 测＋C2 证据）＋装置限定 Stage6 S 协议＋errors 略升换 coverage 恢复（rank K1 净正）＋联合优势带依赖＋scripts 层非 src 默认＋width 代价。
- headline 不超证据：headroom_noseal 采纳为 Stage6 过拟合修复推荐配置（scripts 层），非 src 默认改动，非 p_body 基线。

## 7. 判词树可达性检查（1283 v3.4 五项）

①A1 可达（C0/C1/C2 全过）；②ceiling/地板：C0 逐位精确 117/74＋REF 非零；③口径：C0 headroom_seal vs REF 默认不伤＋scripts 推荐配置非 src 默认；④无差异分离：C0 逐位默认不伤非 seal 无效；⑤混合披露：装置限定＋errors/coverage 权衡＋联合带依赖＋width 代价。