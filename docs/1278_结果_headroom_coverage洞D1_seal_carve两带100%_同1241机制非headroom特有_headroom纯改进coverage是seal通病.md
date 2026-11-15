# docs/1278 — 结果：headroom coverage 洞 D1 seal carve 两带 100%（同 1241 机制，非 headroom 特有），headroom 纯改进 coverage 是 seal 通病

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 21:2x；预注册 docs/1277 先落盘，判据一字未改）
- 线：chain（因果认证线）
- 判决词：**`D1_seal_carve_dominant`（两带 C2_frac=1.000）**
- 产物：`results/headroom_coverage_diag_20261114.json`；脚本 `scripts/headroom_coverage_diag.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层离线诊断（src/ 未改），零新带。

## 1. 主结果（headroom bin lost forage 转移分类，两带）

| 带 | base forage_err | n_lost | C1 headroom 超界 | C2 seal carve | C3 其他缺失 | C4 异常 | head_excs |
|---|---|---|---|---|---|---|---|
| stage6 | 2164 | 1079 | 0 | **1079（100%）** | 0 | 0 | 25 |
| stage6b | 1203 | 51 | 0 | **51（100%）** | 0 | 0 | 11 |

- carve_blocked_gt0：stage6=1079/1079、stage6b=51/51（每个 lost 转移都有 claim when 全真但被 carve）。
- headroom claims exceptions：stage6=25、stage6b=11（headroom 子边 carve 父边留下的 exception 区域）。

## 2. 核心结论：headroom coverage 洞同 1241 机制（seal carve），非 headroom 特有

### 2.1 与 1241 完全一致

1241 fine 粮余 coverage 塌 100% seal carve；**1278 headroom bin coverage 塌也 100% seal carve**（C2_frac=1.0，C1/C3/C4=0）。机制相同：
- headroom 子边（更 specific）carve 父边（seal）。
- 子边 when 不覆盖父边被 carve 的全部区域 ⇒ 洞 ⇒ predict=None ⇒ coverage 塌。

### 2.2 headroom bin 是纯改进，coverage 塌是 seal 通病

- **C1_headroom_out_of_bin=0**：headroom bin 覆盖完整（能量全落 90/95/99 bin），无 headroom 特有覆盖问题。
- **headroom bin 不引入新 coverage 问题**：coverage 塌完全是 seal carve 通病（任何 specific 子边都会 carve 父边留洞）。
- **headroom bin 的价值确认**：errors 降 94%（1271）是纯改进，coverage 塌不是 headroom bin 的缺陷，是 seal 机制的固有问题。

### 2.3 修复方向明确

- **修复 seal 张力惠及所有 specific 子边改进**（headroom bin + 细化粮余 + 未来词汇扩展）。
- 1255 三静态条件修 seal 否证 ⇒ 须新机制（如 fit 时确保证据覆盖、或子边 when 设计覆盖父边区域、或接受 no_seal 代价）。
- **headroom bin 采纳决策**：若接受 seal coverage 代价（stage6 −30%），headroom bin errors 降 94% 是主收益；若修复 seal，headroom bin + coverage 保持两全。

## 3. 与 1271/1241/1255 的闭环

- 1271：headroom bin errors 降 94%（重大正结果），coverage 塌带依赖。
- 1241：fine 粮余 coverage 塌 100% seal carve。
- 1255：seal 修复三静态条件否证。
- **1278：headroom coverage 塌 100% seal carve（同 1241），headroom 纯改进，coverage 是 seal 通病 ⇒ 修复 seal 惠及所有词汇扩展**。

## 4. 判词树执行核对（制度补丁①）

预注册 D1–D5。baseline 自检两带偏差 0 ⇒ 非 D5。C2_frac=1.0≥0.5 ⇒ D1（两带）。C1=0 否证 D2，C3=0 否证 D3。确认分支可达且达到。

## 5. 局限（headline 不超证据）

1. **两带本装置**：Stage6/6b；seal carve 机制是 CausalChain 通用逻辑，洞规模带依赖。
2. **stage6b 小样本**：n_lost=51，机制方向一致但规模结论须标小样本。
3. **诊断非修复**：本轮定位机制，seal 修复须另实验（1255 三静态条件否证）。
4. **headroom 纯改进是本装置**：errors 降 94% + coverage 塌是 seal 通病，其他装置须验。

## 6. 下一步

1. **seal 修复新机制**（最高价值，惠及 headroom bin + 所有词汇扩展）：fit 时确保证据覆盖 / 子边 when 设计覆盖父边区域 / 接受 no_seal 代价权衡。1255 三静态条件否证后须新思路。
2. **headroom bin 采纳评估**：errors 降 94% 主收益 + coverage 塌 seal 通病（非 headroom 缺陷），owner 权衡是否接受 coverage 代价或等 seal 修复。
3. **headroom bin 独立带复现**（硬规则 3）：1271 是 Stage6/6b 两带，须新独立带复现 errors 降 94%。
4. **主线 owner 决策 regs_Z 硬门**（六旗 R5c）/新发现机制（1265）。

## 7. 边界与纪律自查

- 不改 src/、不改默认值、不改 registered_*、不改 1271/1241/1277 原文。
- 零新带（复用 Stage6/6b 日志）；results/ 只追加。
- 资源：内存 15.67GB（workers=4）、affinity=0xFFFF、BelowNormal、56.2s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；两带 100% seal carve 如实记
- [x] headline 不超证据：headroom 纯改进 coverage 是 seal 通病；诊断非修复
- [x] 日期真实；编号 1278 接续；gaps_considered 行首 none