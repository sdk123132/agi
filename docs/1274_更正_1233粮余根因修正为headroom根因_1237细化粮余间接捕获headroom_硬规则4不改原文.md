# docs/1274 — 更正：1233 粮余根因修正为 headroom 根因，1237 细化粮余是间接捕获 headroom（硬规则 4，不改原文）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 21:0x）
- 线：chain（因果认证线）
- 类型：**更正文档**（硬规则 4：撤回/更正不改原文，另写新文档记修正）
- 被更正文档：docs/1233（1095 真根因深化：粮余 bin 粗 99.45% 无分离力）、docs/1237（细化粮余 bin errors 大降 79%/57%）
- 更正依据：docs/1267（forage 增益 headroom 主导 94%）、docs/1271（headroom bin errors 降 94% 远超粮余 79%/57%，width 不增）
- 授权：owner 本会话直接确认放权（D-2026-11-14-01）后推进。

## 1. 被更正的原主张（保留原文，不改）

### docs/1233 原主张
「1095 真根因 = 粮余 bin 粗（仅 10/20 两档）：高错误 claim 反例 97% 被丢弃（无候选），粮余 cut=0 占 99.45% 无分离力 ⇒ 链固化错误区间。」

### docs/1237 原主张
「细化粮余 bin（cut 5/15/30/45/60）⇒ forage errors 大降 79%/57% ⇒ 1095 方向 A 对症有效，粮余 bin 粗是根因。」

## 2. 更正内容（新证据）

### 2.1 forage 增益由 headroom 决定，非资源剩余（docs/1267）

1267 量化 Stage6/6b forage 转移（7443/7752）增益结构：
- **fixed_meal=0、remaining_limited=0、headroom_limited 94.14%/94.89%**。
- gain 中位=1.0、headroom 中位=1.0、remaining 中位 41/42（充足）。
- **机制**：agent 几乎总能量近满（99/100）时 forage 吃 1 单位补满 ⇒ gained=headroom（100−energy），**资源剩余不决定增益**（remaining 充足≥25）。

### 2.2 headroom bin 比细化粮余更对症（docs/1271）

1271 三臂对照（baseline/headroom_bin/fine_liang）：
- **headroom_bin errors 降 94.6%/93.9%**（2164→117 / 1203→74）。
- **fine_liang errors 降 78.9%/56.5%**（2164→457 / 1203→523）。
- headroom_bin 比细化粮余 errors 降更多，且 **width 不增**（stage6 8807→7786）。
- head_claims 6/5（链真用 headroom 谓词分裂）。

## 3. 修正后的根因表述

**真根因 = 条件词汇缺 headroom bin**（非粮余 bin 粗）：
- agent 能量近满时 forage 增益由 headroom 决定；现有油量谓词仅 40/70/80 bin，无法区分能量 99（headroom 1）vs 95（headroom 5）⇒ 链无法精确预测增益 ⇒ 高 errors。
- 加 headroom bin（油不低于 90/95/99）⇒ 链区分 headroom ⇒ errors 降 94%。

**1233 粮余 bin 粗是表象/相关因素，非真根因**：
- 粮余与 headroom 可能相关（资源剩余多的区域 agent 能量状态不同），细化粮余 bin 间接捕获了部分 headroom 相关结构 ⇒ errors 降 79%/57%（部分有效）。
- 但 headroom bin 直接捕获真根因 ⇒ errors 降 94%（更对症）。

**1237 细化粮余 errors 大降是实测有效，但机制解释须修正**：
- 原解释「粮余 bin 粗是根因，细化对症」修正为「细化粮余间接捕获 headroom 结构，部分有效；headroom bin 才是直接对症」。
- 1237 的 errors 数值（79%/57%）保留有效，机制归因修正。

## 4. 保留有效的部分（不撤回）

- 1233 的「97% 反例无候选被丢弃」「粮余 cut=0 占 99.45%」是实测现象，保留有效（描述链更新失败机制）。
- 1237 的「细化粮余 errors 降 79%/57%」「coverage 塌带依赖」是实测，保留有效。
- **修正的是根因归因**（粮余→headroom），非撤回实测数据。

## 5. 对后续的影响

- chain 过拟合改进方向：headroom bin（1271）比细化粮余（1237）更对症，应优先 headroom bin。
- 1237 细化粮余采纳评估须重审：若 headroom bin 更优，细化粮余可能非必需（或联合）。
- 1095 方向 A（细化粮余）修正为方向 D（headroom bin）；方向 B（资源剩余函数）已 1267 否证。

## 6. 纪律自查

- [x] 硬规则 4：不改 1233/1237 原文，另写更正文档
- [x] 更正有新证据（1267/1271 实测），非主观推翻
- [x] 保留有效实测数据，只修正根因归因
- [x] 日期真实；编号 1274 接续；gaps_considered 行首 none
- [x] 纯文档更正，零新带零 src，不触及硬边界