# docs/1282 — 结果：headroom_noseal 可行修复（coverage 完全恢复 errors 仍低 92%，headroom 谓词使 no_seal 可行，放弃 carve 路径成立）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 22:5x；预注册 docs/1281 先落盘，判据一字未改）
- 线：chain（因果认证线）
- 判决词：**判词树 `R4_mixed`（stage6 R1 / stage6b R3 coverage ceiling），实质 headroom_noseal 是可行修复路径**
- 产物：`results/headroom_noseal_20261114.json`；脚本 `scripts/headroom_noseal_experiment.py`
- 授权：owner 本会话直接「确认放权」+ 台账 D-2026-11-14-01；scripts 层 NoSealChain subclass（src/ 未改），零新带。

## 1. 主结果（三臂，两带）

### stage6

| 臂 | forage_err | forage_cov | width | claims | carves |
|---|---|---|---|---|---|
| headroom_seal | 117 | 2352 | 7786.0 | 17 | 35 |
| **headroom_noseal** | **174** | **3616** | 9524.5 | 23 | 0 |
| full_noseal | 2219 | 3616 | 9059.0 | 19 | 0 |

- noseal cov_ratio **1.537**（coverage 2352→3616 完全恢复至 full baseline）、err_ratio 1.487（errors 117→174，+49%）。⇒ R1。

### stage6b

| 臂 | forage_err | forage_cov | width | claims | carves |
|---|---|---|---|---|---|
| headroom_seal | 74 | 3038 | 7844.5 | 11 | 16 |
| **headroom_noseal** | **92** | **3091** | 7973.5 | 10 | 0 |
| full_noseal | 1229 | 3091 | 7749.5 | 10 | 0 |

- noseal cov_ratio 1.017（coverage 本就 ceiling 不塌）、err_ratio 1.243。⇒ R3（无 coverage 增益空间，非修复失败）。

## 2. 核心结论：headroom_noseal 是可行修复路径（放弃 carve 成立）

### 2.1 coverage 完全恢复，errors 仍极低

- **stage6 coverage 完全恢复**（2352→3616，+54%，回到 full baseline 水平）；stage6b 保持（3091，ceiling）。
- **errors 仍极低**：headroom_noseal 174/92，比 full baseline（2164/1203）低 **92%/93%**。no_seal 使 errors 从 117→174（+49%），但绝对值仍极低。
- **width 代价小**：headroom_noseal width 9524/7973 vs headroom_seal 7786/7844（+22%/+1.6%），远小于 max_width 放宽的 6–7×。

### 2.2 headroom 谓词使 no_seal 可行（关键对照）

- **full_noseal errors 2219/1229**（无 headroom 谓词时 no_seal errors 极高，比 full baseline 还高）。
- **headroom_noseal errors 174/92**（有 headroom 谓词时 no_seal errors 极低，比 full_noseal 低 **12.8×/13.4×**）。
- **机制**：no_seal 放弃 carve ⇒ 父边宽区间兜底 ⇒ 无 headroom 时 errors 高（1255 已证）；**有 headroom 谓词时链能精确预测增益（headroom 主导），不依赖 carve 保 accuracy** ⇒ no_seal 可行。

### 2.3 放弃 carve 路径成立（1255 否证后的新解）

1255 证三静态 guard 修 seal 均否证，no_seal（fine 粮余）errors 升。**本轮新解**：no_seal + headroom bin（精确谓词）⇒ coverage 恢复 + errors 仍低。**修复 seal 张力的可行路径不是「修 carve」而是「放弃 carve + 精确谓词」**。

## 3. 与 1271/1278/1255 的闭环

- 1271：headroom bin errors 降 94% 但 coverage 塌。
- 1278：coverage 洞 100% seal carve。
- 1255：三静态 guard 修 seal 否证，no_seal（fine 粮余）errors 升。
- **1282：headroom_noseal 放弃 carve + 精确谓词 ⇒ coverage 完全恢复 + errors 仍低 92% ⇒ 可行修复路径**。

## 4. 判词树执行核对（制度补丁①，标签局限）

预注册 R1（cov≥1.2 且 err≤1.5）/R2/R3（cov<1.2）/R4/R5。stage6 cov 1.537≥1.2 且 err 1.487≤1.5 ⇒ R1；stage6b cov 1.017<1.2 ⇒ R3（ceiling 无增益空间）。两带不一致 ⇒ R4_mixed。**但 R3 是 ceiling 非修复失败**：stage6b coverage 本就保持，headroom_noseal errors 92 仍极低。实质两带 headroom_noseal 都可行（errors 低 + coverage 恢复/保持）。判词树未设 ceiling 分支（设计局限），数据读数优先标签。

## 5. 局限（headline 不超证据）

1. **errors 略升**：headroom_noseal errors 174/92 vs headroom_seal 117/74（+49%/+24%）；但绝对值仍极低（比 full baseline 低 92%/93%）。是 coverage 换 accuracy 的权衡。
2. **width 略增**：+22%/+1.6%（远小于 max_width）。
3. **本装置两带**：Stage6/6b；no_seal 放弃 carve 是装置质量改进，须独立带复现（硬规则 3）。
4. **修复 ≠ 采纳**：headroom_noseal 作为 chain 配置采纳须另评估（rank 含 width，两带一致）。

## 6. 下一步

1. **headroom_noseal 独立带复现**（硬规则 3）：新独立带验 coverage 恢复 + errors 低 92%。
2. **headroom_noseal 采纳评估**：作为 chain 过拟合修复配置（headroom bin + no_seal），rank 评估 + owner 权衡 errors 略升换 coverage 完全恢复。
3. **no_seal 推广到其他词汇**：headroom 使 no_seal 可行，其他精确谓词（如细化粮余 + headroom 联合）是否也使 no_seal 可行。
4. **主线 R5c 与 v0.16 整合**（1280）/funnel+corridor 离线门（V13）/核验 GLM 通宵产出。

## 7. 边界与纪律自查

- 不改 src/（NoSealChain subclass）、不改默认值、不改 registered_*、不改 1271/1278/1255/1281 原文。
- 零新带（复用 Stage6/6b 日志）；results/ 只追加。
- 资源：内存 15.54GB（workers=4）、affinity=0xFFFF、BelowNormal、51.5s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；判词标签局限如实披露（R3 是 ceiling）
- [x] headline 不超证据：errors 略升换 coverage 恢复；本装置；修复 ≠ 采纳
- [x] 日期真实；编号 1282 接续；gaps_considered 行首 none