# docs/1213 — 预注册：T4 RSI 闭环缺三环 scripts 层原型（epoch 域章 / 使用时检查 / 负条件边）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 14:0x；落盘前已验 `docs/1213_*` 唯一）
- 线：chain（因果认证线）
- 性质：**scripts 层可演示最小原型 + 冒烟自检**。谓词运行时注入 P.REGISTRY（W5 模式），**src/ 一字节不改**；不改基线、不改默认值、不跑新带（零新世界零新带，合成演示世界）。
- 授权：owner 本会话直接确认放权生效；本原型 scripts 层本就在既有授权内。T4 攻法明确「动 src/ 的件只写设计不执行」⇒ 本轮交付三环原型 + 冒烟记录 + 升格 src 改动清单（设计），不执行 src 改动。
- 前置：W5 原型 `inbox/glm_w5_prototype_stage3c_20261113.py`（[B] 负条件边演示）、攻坚任务书 `inbox/glm_attack_brief_20261114.md` T4、docs/1108（链旁路）、1114（决策层死锁）、1140（short6 holdout strong 失败 100% only_pos）、BB 反例卡 `inbox/glm_bb_veto_demo_20261114.py`。
- 装置：`scripts/t4_rsi_three_rings_proto.py`（新建）；产物 `results/t4_rsi_three_rings_proto_20261114.json`。

## 1. 缺三环的确切定义（T4 事实，W4/W5）

条件域 when 型 RSI 闭环缺三环：
1. **Ring 1 — epoch 域章不入链 claim**：当前 revocation 是**时间驱动**（TTL 过期）非 **epoch 驱动**（世界相位切换）。Claim 无 epoch 字段，Anchor 只有 (log, step, record_hash)。⇒ 世界换 epoch 后旧 claim 不自动按 epoch 作废。
2. **Ring 2 — 使用时检查缺环**：链是**旁路**（1108），predict 不门控 act；决策层死锁（1114）。⇒ 链预测与实际动作之间无「使用前验证」环节。
3. **Ring 3 — 负条件边机制缺失**：1140 short6 holdout 14 条 strong 失败 100% only_pos（链只学正条件边，学不出「某条件下动作有害」的负边）。

## 2. 三环原型设计（scripts 层，各做可演示最小件）

### Ring 1：epoch 域章入链（epoch 驱动作废）

- 运行时注入谓词 `epoch_is_k`（k=0,1,...）到 P.REGISTRY，per-step 上下文 `_EPOCH_CTX[obs.step]=k`（W5 认证谓词同模式）。
- claim 的 when 含 `epoch_is_0`；support 锚点来自 epoch 0。
- **epoch 切换演示**：喂 epoch 0 的 +24 support 建边 → 切 epoch 1（同位置同动作但收益变 0，因世界换了）→ 演示两条作废路径：
  - (a) **时间驱动（TTL）**：旧锚点 step 距当前 > TTL ⇒ 过期（现有机制，对照）。
  - (b) **epoch 驱动（新）**：当前 epoch ≠ claim.when 的 epoch ⇒ claim 不 applies（谓词 epoch_is_0 在 epoch 1 为 False）⇒ **立即作废，不等 TTL**。
- **冒烟判据 R1**：epoch 切换后 epoch_is_0 边 `applies(obs_epoch1)=False`（epoch 驱动立即生效），而时间驱动在 TTL 内仍 applies ⇒ 两路径可区分。

### Ring 2：使用时检查门（链入决策路径）

- 在 act 前插入 `use_time_check(obs, intended_action)`：调 `chain.predict(obs, action)`，若预测 energy_hi <= TOL（负边）⇒ 否决/替换；若预测与近期实测矛盾（contradictions）⇒ 标记待验证。
- **与旁路对照**：旁路模式 predict 结果不影响 act；use-check 模式 predict 门控 act。
- **冒烟判据 R2**：构造一条负边（Ring 3）+ 一个会触发该负边的 obs ⇒ use-check 模式 act 被改变（否决），旁路模式 act 不变 ⇒ 证明链入决策路径。

### Ring 3：负条件边（W5 [B] + BB 反例卡自检）

- 复用 W5 [B] 分裂驱动：认证 IN +24 support 建根边 → 认证 OUT 0 反例 → widen 被拒（宽>2.5）→ split 提议认证 OUT separator → validation 接受 ⇒ 长出 (认证OUT, forage)→[0,0] 负条件边。
- **BB 反例卡自检夹具**：用 BB demo 的反例卡逻辑（base 死→臂活的最大配对改善命）作为自检，确认负边在反例上预测正确。
- **冒烟判据 R3**：链长出 active 负条件边（when 非空、energy_hi<=TOL），且在认证 OUT obs 上 predict 返回该负边（energy_hi<=0），在认证 IN obs 上 predict 返回正边。

## 3. 判词树（先写死，执行前落盘；完全划分）

- **P1「三环全演示」**：R1 ∧ R2 ∧ R3 冒烟全过 ⇒ 三环原型成立，交付升格 src 改动清单。
- **P2「部分演示」**：1–2 环过 ⇒ 如实记哪环过哪环缺，交付已过环 + 缺环诊断。
- **P3「装置失败」**：0 环过或冒烟装置异常（谓词注入失败/链不学习）⇒ 停手查装置，不出原型结论。

**完全划分**：按过环数 3/1-2/0 必落 P1/P2/P3 之一。确认分支 P1 可达（W5 [B] 已证 Ring 3 机制可行，Ring 1/2 是谓词注入 + 门控 wrapper，机制明确）。

## 4. 可行性三件套 + 制度补丁六条自查

- **效应量与分辨率**：本轮是**机制可演示性验证**（非增益测量），判据是布尔冒烟（applies/predict/act 改变），分辨率=精确判定，无抽样噪声。
- **地板效应**：合成演示世界非空（有 support/反例），链有学习对象；若链不学习落 P3。
- **先验与真值距离**：零拟合；谓词是运行时注入的确定性函数；负边来自分裂驱动（W5 冻结机制）；不读世界真值喂代理。

**制度补丁六条**：
1. **确认分支可达**：P1 可达（Ring 3 已由 W5 [B] 实证，Ring 1/2 机制明确）。✓
2. **分母非零**：冒烟用具体 obs/claim，无除零。✓
3. **变异集无恒保守扰动**：epoch 切换/认证 OUT 是真实条件变化，非恒保守。✓
4. **口径无自加约束**：冒烟判据用链原生 applies/predict 语义，不偷加约束。✓
5. **oracle 天花板先核被支配**：本轮无 oracle 判据（机制演示非 headroom），不适用。✓
6. **headline 不超证据**：原型可演示 ≠ 可部署增益 ≠ 升格 src 已执行；三环演示是合成世界，真实世界效应须另测；升格 src 只写设计不执行。✓

## 5. 边界

- **不改 src/**（谓词运行时注入，W5 模式）、不改基线、不改默认值、不动 v0.11/v0.14/v0.15。
- **不改** W5/BB/1108/1114/1140 原文（硬规则 4）。
- **零新带零新世界**：合成演示，不消耗带。
- **升格 src 改动清单只写设计不执行**（T4 攻法明确；虽放权已生效可改 src，但本轮按 T4 交付定义只给设计，src 改动留待后续轮按硬规则 1 单独预注册）。
- 资源：内存 6.83GB（workers=2，但本轮单进程演示无需并行）、affinity=0xFFFF、BelowNormal；外部进程未碰。