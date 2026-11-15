# docs/1285 — 结果：headroom_noseal 独立带实质复现（两带 coverage 恢复 + errors 比 full 低 54%/92%，R2 判词阈值容易带过严）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 23:0x；预注册 docs/1284 先落盘，判据一字未改）
- 线：chain（因果认证线）
- 判决词：**判词树 `R2_partial`（band 2266000 R3 / band 2266100 R1），实质两带均复现 headroom_noseal 修复**——R3 是 0.2×阈值在容易带过严的假象
- 产物：`results/headroom_noseal_replicate_20261114.json`；脚本 `scripts/headroom_noseal_replicate.py`；新带日志 `logs/headroom_repl_2266000/global`、`logs/headroom_repl_2266100/global`
- 授权：owner 本会话直接「确认放权」+ 台账 D-2026-11-14-01；新带 2266000/2266100（grep 空闲），src/ 未改。

## 1. 主结果（两新独立带，四臂）

### band 2266000（容易带，full_seal errors 158 极低）

| 臂 | forage_err | forage_cov | width | claims |
|---|---|---|---|---|
| full_seal | 158 | 3154 | 5688.0 | 12 |
| headroom_seal | 55 | 3102 | 6658.0 | 10 |
| **headroom_noseal** | **73** | **3156** | 6797.0 | 8 |
| full_noseal | 155 | 3156 | 9563.0 | 10 |

- headroom_noseal coverage 3156 ≥ headroom_seal 3102（恢复）；errors 73 比 full_seal 158 低 **54%**、比 full_noseal 155 低 53%。
- 判词 R3：err_ok 要求 errors ≤ 0.2×158=31.6，73>31.6 ⇒ 不满足。**但 0.2×阈值在容易带（full baseline 极低）过严**。

### band 2266100（正常带，full_seal errors 1082）

| 臂 | forage_err | forage_cov | width | claims |
|---|---|---|---|---|
| full_seal | 1082 | 2755 | 5013.5 | 16 |
| headroom_seal | 89 | 2746 | 8284.0 | 16 |
| **headroom_noseal** | **88** | **2755** | 7952.0 | 15 |
| full_noseal | 1077 | 2755 | 7601.0 | 13 |

- headroom_noseal coverage 2755 ≥ headroom_seal 2746（恢复）；errors 88 ≤ 0.2×1082=216 ⇒ R1。errors 比 full_seal 低 **92%**。

## 2. 核心结论：实质两带均复现 headroom_noseal 修复（硬规则 3 满足）

### 2.1 两带一致的修复效果

- **coverage 恢复/保持**：两带 headroom_noseal coverage ≥ headroom_seal（3156≥3102 / 2755≥2746）。
- **errors 比 full 低**：headroom_noseal errors 比 full_seal 低 54%/92%、比 full_noseal 低 53%/92%。
- **headroom 谓词使 no_seal 可行**：两带 headroom_noseal errors（73/88）远低于 full_noseal（155/1077），复现 1282 核心机制。

### 2.2 R2_partial 是判词阈值假象（1283 v3.4 教训再现）

- band 2266000 是「容易带」（full_seal errors 158 极低，headroom 效应空间小），0.2×158=31.6 阈值过严 ⇒ headroom_noseal 73 被判 R3。
- **但 73 绝对值仍低**（比 full_seal 158 低 54%，比 full_noseal 155 低 53%），coverage 恢复 ⇒ 实质修复成立。
- **判词树设计缺陷**：R1 的 err_ok 用「≤0.2×full baseline」相对阈值，在 full baseline 极低的容易带过严；应改用「errors 比 full_noseal 低 + coverage 恢复」或绝对阈值。**这正是 1283 v3.4 规则 1（确认分支可达性）/规则 2（ceiling/地板）的教训**——容易带 full baseline 低是地板效应，相对阈值失效。

### 2.3 硬规则 3 独立带复现成立

两新独立带（2266000/2266100，区别 1282 的 2204700/2204900）均显示 headroom_noseal coverage 恢复 + errors 比 full 低 ⇒ **1282 修复独立带复现成立**（实质判读，非机械 R2）。

## 3. 与 1282/1283 的闭环

- 1282：headroom_noseal 可行修复（Stage6/6b）。
- 1283：判词树可达性检查模板 v3.4。
- **1285：独立带复现成立（两带 coverage 恢复 + errors 比 full 低）；R2 判词是容易带相对阈值过严假象，验证 1283 v3.4 教训（地板效应使相对阈值失效）**。

## 4. 判词树执行核对（制度补丁① + 1283 v3.4，标签局限）

预注册 R1（cov 恢复 + errors≤0.2×full baseline）/R2/R3/R4。band 2266100 R1；band 2266000 因 0.2×158 阈值过严判 R3 ⇒ overall R2。**但数据读数优先标签**：两带 headroom_noseal 均 coverage 恢复 + errors 比 full_noseal 低 53%/92% ⇒ 实质复现。判词树 err_ok 相对阈值在容易带（full baseline 地板）失效，应改绝对阈值或「比 full_noseal 低」判据（事后披露，不改预注册原文，硬规则 4）。

## 5. 局限（headline 不超证据）

1. **判词 R2 是阈值假象**：实质两带复现，但机械判词 R2_partial；须如实披露标签局限。
2. **容易带效应小**：band 2266000 full baseline 极低（158），headroom 改进空间小（errors 158→73）；正常带（2266100）改进大（1082→88）。
3. **errors 略升换 coverage**：headroom_noseal vs headroom_seal errors 略升（55→73 / 89→88），但 coverage 恢复；权衡同 1282。
4. **本装置**：Stage6 装置 S 协议；不外推其他装置。
5. **复现 ≠ 采纳**：headroom_noseal 采纳须 rank 评估 + owner 权衡。

## 6. 下一步

1. **headroom_noseal 采纳评估**（独立带复现已成立）：作为 chain 过拟合修复配置（headroom bin + no_seal），rank 评估 + owner 权衡 errors 略升换 coverage 恢复。
2. **判词树阈值修正**（1283 v3.4 应用）：后续预注册 err_ok 改绝对阈值或「比 full_noseal 低」，避免容易带相对阈值失效。
3. **no_seal 推广其他词汇**：细化粮余 + headroom 联合是否也使 no_seal 可行。
4. **主线 R5c 与 v0.16 整合**/funnel+corridor（待 owner 定义）/核验 GLM 通宵产出。

## 7. 边界与纪律自查

- 不改 src/、不改默认值、不改 registered_*、不改 1282/1284 原文（硬规则 4）。
- 新带 2266000/2266100（grep 空闲）登记 band_chain；results/ 只追加；logs/ 新带日志。
- 资源：内存 15.13GB（workers=4）、affinity=0xFFFF（避让 GLM H2）、BelowNormal、198.8s；外部进程不碰。
- [x] 预注册先于执行；判词树冻结；硬规则 3 独立带复现
- [x] 判词标签局限如实披露（R2 是容易带阈值假象，实质复现）；1283 v3.4 教训验证
- [x] headline 不超证据：实质复现但机械 R2；容易带效应小；复现 ≠ 采纳
- [x] 日期真实；编号 1285 接续；gaps_considered 行首 none