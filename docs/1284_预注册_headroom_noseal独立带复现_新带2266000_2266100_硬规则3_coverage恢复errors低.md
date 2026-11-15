# docs/1284 — 预注册：headroom_noseal 独立带复现（新带 2266000/2266100，硬规则 3，coverage 恢复 + errors 低）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 23:0x）
- 线：chain（因果认证线）
- 上游：docs/1282（headroom_noseal 可行修复：Stage6/6b 两带 coverage 恢复 + errors 低 92%，但单装置须独立带复现）
- 性质：scripts 层实验（新带生成 Stage6 日志 + headroom/no_seal 三臂，src/ 未改），**新带 2266000/2266100**（grep 核空闲 hits=0）。
- 授权：owner 本会话直接「确认放权」+ 台账 D-2026-11-14-01（新种子带自主）。

## 1. 科学问题

1282 证 headroom_noseal（放弃 carve + headroom 精确谓词）在 Stage6/6b（2204700/2204900）coverage 完全恢复 + errors 低 92%。但硬规则 3：单种子带不算结论，须独立带复现。本轮用**两新独立带 2266000/2266100** 生成同装置（Stage6 global 臂）日志，复现 headroom_noseal 修复效果。

## 2. 装置（新带生成 Stage6 日志 + 三臂）

- 新带 2266000/2266100，各 FIT_N=60 / VAL_N=40，FAMS=sparse_8/sparse_short6，S 协议相位切换（同 Stage6）。
- 用 stage6_phase_local_chain 的 run_world 逻辑（global 臂 phase_local=False，CertAgent TTL=3）生成 fit/val 日志到新目录 logs/headroom_repl_{band}/global。
- **三臂**（同 1282）：headroom_seal（headroom 词汇 + 标准 seal）/ headroom_noseal（headroom + NoSealChain）/ full_noseal（full + NoSealChain）。
- 端点：forage_errors / forage_coverage / width。
- **判词树必检五项（1283 v3.4）**：①确认分支可达 ②ceiling 分支（stage6b 型 coverage 本就高）③口径（errors/coverage 绝对值 + 比值）④无差异分离 ⑤两带披露。

## 3. 判词树（冻结，两带均须满足）

- **R1_replicated**：两带均 headroom_noseal coverage ≥ headroom_seal coverage（恢复/保持）且 headroom_noseal errors ≤ 0.2 × full baseline errors（仍低 80%+）⇒ 1282 修复独立带复现成立。
- **R2_partial**：一带满足一带不满足 ⇒ 带依赖，不升级。
- **R3_not_replicated**：两带 headroom_noseal errors 高（>0.2 × full baseline）或 coverage 不恢复 ⇒ 1282 修复未复现。
- **R4_device_error**：日志生成失败 / full baseline errors 异常（与 Stage6 量级偏离 >50%）⇒ 装置问题。

**ceiling 分支**：若某带 headroom_seal coverage 已 ≥ 0.95 × full baseline coverage（无塌缩），则该带 coverage 恢复判据自动满足（ceiling），只看 errors。

## 4. 可行性三件套

1. **效应量与分辨率**：1282 stage6 headroom_noseal errors 174（full baseline 2164 的 8%）；新带预期同量级（errors ≤ 0.2 × full baseline）。分辨率=逐转移。
2. **地板效应**：full baseline errors>0；若新带 full baseline errors 极低（<100）则装置不同（R4）。
3. **先验与真值距离**：1282 两带一致 headroom_noseal 可行；先验新带复现（R1）。核心可证伪点：新带 headroom_noseal errors 是否仍低 80%+。

## 5. 制度补丁六条核对（含 1283 v3.4 五项）

- ①判词树确认分支可达：R1–R4 非空设；ceiling 分支已设。
- ②分母非零：full baseline errors>0。
- ③无恒保守扰动：no_seal 机制修复。
- ④口径无自加约束：同 Stage6 装置同 V015；新带仅换 seed。
- ⑤oracle 天花板：非 oracle。
- ⑥headline 不超证据：两新带本装置；复现 ≠ 采纳；errors 略升换 coverage 须同引。
- 1283 v3.4：口径标注 errors 绝对值 + 比值；两带披露；ceiling 分支。

## 6. 预期产物

- `scripts/headroom_noseal_replicate.py`（新带日志生成 + 三臂）。
- `logs/headroom_repl_2266000/global`、`logs/headroom_repl_2266100/global`（新带日志）。
- `results/headroom_noseal_replicate_20261114.json`。
- 结果文档 docs/1285。

## 7. 边界

- 不改 src/、不改默认值、不改 registered_*、不改 1282 原文。
- 新带 2266000/2266100（grep 空闲）登记 band_chain；results/ 只追加；logs/ 新带日志。
- 资源：内存 15.13GB ⇒ workers=4；affinity=0xFFFF（前 16 核，避让 GLM H2 进程）、BelowNormal；外部进程不碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。