# docs/1255 — 结果：per-obs fallback 安全条件永不满足（no_effect 实质），第三静态条件否证，seal 修复需放弃 carve 或新机制

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 19:4x；预注册 docs/1254 先落盘，判据一字未改）
- 线：chain（因果认证线）
- 判决词：**判词树机械 `V1_perobs_repairs`（cov_ratio=1.0/err_ratio=1.0），但实质 `no_effect`（perobs≡baseline，coverage 未恢复）**——标签局限如实披露
- 产物：`results/seal_perobs_20261114.json`；脚本 `scripts/seal_perobs_experiment.py`；诊断 `scripts/_diag_perobs.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层 subclass（src/ 未改），零新带。

## 1. 主结果（三臂 fine 词汇，两带）

| 带 | 臂 | forage_err | forage_cov | carves | cov_ratio | err_ratio |
|---|---|---|---|---|---|---|
| **stage6** | baseline | 457 | 2368 | 55 | — | — |
| **stage6** | perobs_fallback | **457** | **2368** | 55 | **1.0** | **1.0** |
| **stage6** | no_seal | 617 | 3616 | 0 | — | — |
| **stage6b** | baseline | 523 | 3073 | 44 | — | — |
| **stage6b** | perobs_fallback | **523** | **3073** | 44 | **1.0** | **1.0** |
| **stage6b** | no_seal | 384 | 3091 | 0 | — | — |

**perobs_fallback 与 baseline 逐字段全同**（两带）⇒ fallback 从未生效，coverage 未恢复。

## 2. 核心发现：per-obs 安全条件永不满足（第三静态条件否证）

### 2.1 诊断（_diag_perobs.py，装置自检）

- subclass 生效：perobs carves=55/44（=baseline），chain type=SafeFallbackChain ⇒ 装置正确。
- stage6 **matching 空＋carved parents 的 obs = 1248 个**（洞区域），但 **safe = 0**（无一个满足安全 fallback 条件）。
- lost（base≠None, perobs=None）= 0 ⇒ perobs 与 baseline 预测完全一致。

### 2.2 机制

SafeFallbackChain 的安全条件：父边 p.then.contains 某 **applicable 子边** c.then（c.when 全 holds）。但洞区域的本质是「父边被 carve、**子边 when 也不满足**」（1241：子边更 specific，多其他条件）⇒ 洞区域**无 applicable 子边** ⇒ 无安全参照 ⇒ 安全条件永不满足 ⇒ fallback 不触发 ⇒ perobs≡baseline。

**这是第三个失败的静态条件**：
- 1245 when 蕴含 guard（region_contains(a.when,b.when)）：子边 when 不蕴含父边 ⇒ 退化 no_seal。
- 1249 effect 包含 guard（a.then.contains(b.then)）：区间不可比 carve ⇒ 更糟。
- **1255 per-obs 安全 fallback（父 contains applicable 子）：洞区域无 applicable 子 ⇒ 永不满足 ⇒ no_effect**。

### 2.3 结论

**seal carve 的 coverage 洞无法用「静态/per-obs 安全条件回退父边」修复**——因为洞区域子边也不覆盖，没有安全参照可证明父边兜底正确。三个方向均否证 ⇒ **seal 修复须放弃 carve（no_seal，接受 errors 代价）或引入全新机制**（如 fit 时确保证据覆盖、或子边 when 设计覆盖父边区域），而非在 predict/seal 时加安全条件。

## 3. 判词树执行核对（制度补丁①，标签局限）

预注册 V1 定义「cov_ratio≥0.95 且 err_ratio≤1.1」。perobs cov_ratio=1.0/err_ratio=1.0 机械满足 V1。**但这是判词树设计缺陷**：V1 未排除「perobs≡baseline（no_effect）」情形——cov_ratio=1.0 既可能是「修复保持」也可能是「无效未变」。

**如实修正读法**：数据读数优先于标签（学习教训）。perobs coverage 未恢复（2368 非 3616），与 baseline 无差异 ⇒ **实质 no_effect，非真正修复**。判词树应增「perobs≡baseline ⇒ V_no_effect」分支（本轮事后披露，不改预注册原文，硬规则 4）。**headline 不写「per-obs 修复成立」**。

## 4. 与 1241/1245/1249 的闭环

- 1241：coverage 塌 = seal carve 副作用（定位）。
- 1245：no_seal 恢复 coverage 但 errors 带依赖；when guard 失效。
- 1249：effect guard 更糟。
- **1255：per-obs 安全 fallback 永不满足（no_effect）；三静态条件均否证 ⇒ seal 修复须放弃 carve 或新机制**。

**seal 张力定论**：carve 保 accuracy 伤 coverage，且 coverage 洞无法用安全回退修复（子边不覆盖洞区域）。这是 seal 设计的内在限制，非参数可调。

## 5. 局限（headline 不超证据）

1. **no_effect 实质**：perobs≡baseline，coverage 未恢复；判词 V1 标签是设计缺陷，不主张修复成立。
2. **三静态条件否证是本装置读数**：不推广「所有 seal 修复不可能」；但本装置三方向均失败是强信号。
3. **no_seal 代价带依赖**（1245）：放弃 carve 的 errors 代价 stage6 升/stage6b 降，须权衡。
4. **诊断非采纳**：seal 修复未解决，细化 bin 采纳暂缓。

## 6. 下一步

1. **seal 修复方向收口评估**：三静态条件否证 ⇒ 建议收口「安全条件修 seal」方向；若需 coverage，接受 no_seal 代价（stage6 errors+35% 换 coverage+53%）或细化 bin 采纳时权衡。须 owner 决定方向。
2. **新机制探索**（若继续）：fit 时确保证据覆盖（子边 when 设计覆盖父边区域），或 chain 结构改（carve 时保留安全兜底边）——比 predict 安全条件更根本。
3. **细化 bin 采纳权衡**：errors 大降 79%/57%（1237）是主收益，coverage 塌是副作用；若 owner 接受 coverage 代价，细化 bin 可采纳（须两带 errors 稳健）。
4. **forage 增益建模（1095 方向 B）**：比 bin/seal 更根本（备选）。

## 7. 边界与纪律自查

- 不改 src/（subclass 覆写 predict/copy）、不改基线、不改默认值、不改 1254 原文（硬规则 4）。
- 零新带；results/ 只追加。
- 资源：内存 10.83GB（workers=4）、affinity=0xFFFF、BelowNormal、98.1s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；装置自检（subclass 生效 + safe=0 诊断）
- [x] 判词标签局限如实披露：V1 机械满足但实质 no_effect，不主张修复成立
- [x] 第三静态条件否证如实记；headline 不超证据
- [x] 日期真实；编号 1255 接续；gaps_considered 行首 none