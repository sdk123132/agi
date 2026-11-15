gaps_considered: none

# 1332 — headroom_noseal 采纳轮预注册（chain，scripts 层推荐配置，契约+默认分支+两带证据，零新带）

- 日期：2026-11-15（实测 Get-Date 03:10，Asia/Shanghai）
- 线：chain（采纳基线，放权 D-2026-11-14-01 明确允许自主采纳；对齐 R5c 1280 先例 scripts 层推荐配置）
- 性质：**采纳轮**（硬规则 1 全套）。headroom_noseal（HEAD_VOCAB＋NoSealChain，放弃 seal carve＋headroom 精确谓词）证据链齐备：1282 可行修复＋1285 独立带复现＋1315 联合独立带 W1＋1293 rank K1（四带 noseal 优于 seal）＋1309 新阈值 R1。本轮 C0 默认分支不伤＋C1 契约测试＋C2 两带证据核验，过门则采纳 headroom_noseal 为 chain 过拟合修复推荐配置（Stage6 S 协议装置限定）。**不动 src/ 信任根**（NoSealChain 是 scripts 层显式配置 subclass，默认构造仍 CausalChain）。
- 层级：scripts 层（契约测试 tests/test_noseal_chain_contract.py＋默认分支验证；src/ 未改、results/ 只追加、零新带）。

## 1. 背景（证据链齐备）

- 1282：headroom_noseal 可行修复（coverage 完全恢复＋errors 比 full 低 92%，headroom 谓词使 no_seal 可行）。
- 1285：独立带复现（两带 coverage 恢复＋errors 比 full 低 54%/92%，硬规则 3）。
- 1315：联合 no_seal 独立带 W1（fine_noseal 可行跨四带稳健）。
- 1293：rank K1（四带 headroom_noseal Score.rank 严格优于 headroom_seal，correct 领先）。
- 1309：新阈值 R1（err_ok_cross 跨臂，修正容易带相对阈值假象）。
- NoSealChain（seal_repair_experiment）：seal 返回 []、copy 保持 subclass（_copy_as，1245 教训）。

## 2. 采纳判据（硬规则 1 全套，冻结）

- **C0 默认分支不伤**：默认构造 CausalChain（seal 正常）行为不变——headroom_seal 臂（HEAD_VOCAB＋CausalChain）forage_errors vs REF{stage6:117, stage6b:74}（1271）逐位（容差≤10%，1282 selfcheck 口径）。NoSealChain 是显式 subclass，不改默认 CausalChain。
- **C1 契约测试**（tests/test_noseal_chain_contract.py）：①NoSealChain.seal()==[]；②copy() 返回 NoSealChain（类型保持）；③_propose/_rebase 经 copy 不丢 seal override（candidate.chain 仍 NoSealChain，seal 仍 []）；④默认 CausalChain.seal() 非空（有 carve 时）/copy 返回 CausalChain。
- **C2 两带证据**：1285/1315 四带复现产物存在＋1293 rank K1 产物存在＋1309 新阈值 R1 产物存在（引用核验，不重跑）。
- **采纳判词**：C0＋C1＋C2 全过⇒`A1_adoptable`（采纳 headroom_noseal 为 chain 过拟合修复推荐配置）；任一不过⇒`A2_blocked`（须诊断）。

## 3. 判词树（冻结；可达性检查 1283 v3.4 五项）

- `A1_adoptable`：C0 默认分支逐位（容差内）＋C1 契约 4 测全过＋C2 证据产物齐备。
- `A2_blocked`：C0/C1/C2 任一不过（须诊断，不采纳）。
- **可达性**：A1/A2 互斥覆盖。**ceiling/地板**：C0 容差≤10%（1282 selfcheck 口径，非逐位严格——headroom_seal 臂重跑可能有浮点微差）；C1 契约精确。**口径**：C0 是 headroom_seal（默认 seal）vs REF，非 noseal vs seal；采纳是 scripts 层推荐配置非 src 默认值改动。**无差异分离**：C0 容差内是默认分支不伤非「seal 无效」。**混合披露**：装置限定 Stage6 S 协议＋errors 略升换 coverage 恢复权衡＋联合优势带依赖（1315）须同引。

## 4. 可行性预检三件套

- **效应量与分辨率**：C0 forage_errors 精确计数（容差≤10%）；C1 契约布尔；分辨率足够。
- **地板效应**：REF 117/74 非零；C0 容差口径（1282 已验 selfcheck）。
- **先验与真值距离**：1282 selfcheck 已验 headroom_seal vs REF 容差内，本轮重跑确认；C1 契约 NoSealChain 实现已读码（seal []/copy 保持）。

## 5. 资源与纪律

workers=4（内存 12.46GB）；affinity=0xFFFF 前 16 核；BelowNormal；零新带（复用 Stage6/6b）；src/ 未改（NoSealChain scripts 层）；results/ 只追加（headroom_noseal_adoption_20261115.json）；契约测试 tests/ 新增。**采纳后更新 AGENTS.md chain 推荐配置行**（对齐 R5c 1280 先例）＋auto-state。装置限定 Stage6 S 协议；errors 略升换 coverage 恢复是价值权衡（rank K1 净正）。

## 6. 判词树可达性检查（1283 v3.4 五项）

①A1/A2 互斥覆盖；②ceiling/地板：C0 容差≤10%＋REF 非零；③口径：C0 headroom_seal vs REF 非 noseal vs seal＋scripts 推荐配置非 src 默认改动；④无差异分离：C0 容差内默认不伤非 seal 无效；⑤混合披露：装置限定＋errors/coverage 权衡＋联合优势带依赖。