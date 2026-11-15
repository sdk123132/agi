# docs/1214 — 结果：T4 RSI 闭环缺三环 scripts 层原型全演示（附 src 升格设计清单）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 14:0x；预注册 docs/1213 先落盘，判据一字未改）
- 线：chain（因果认证线）
- 判决词：**`P1_three_rings_demonstrated`**（R1∧R2∧R3 冒烟全过，3/3）
- 产物：`results/t4_rsi_three_rings_proto_20261114.json`；脚本 `scripts/t4_rsi_three_rings_proto.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层原型（谓词运行时注入，src/ 未改）；升格 src 只写设计不执行（T4 交付定义）。

## 1. 三环冒烟读数（全过）

### Ring 1 — epoch 域章入链（epoch 驱动作废）

| 量 | 读数 |
|---|---|
| epoch claim when | `["epoch_is_0"]` |
| applies(epoch0 obs) | **True** |
| applies(epoch1 obs) | **False**（epoch 驱动立即作废） |
| TTL-only claim applies(epoch1) | **True**（无 epoch 条件 ⇒ 仍生效，对照） |
| **R1** | **PASS** |

**机制实证**：claim 的 when 含 epoch_is_0 谓词时，世界切到 epoch 1 ⇒ 谓词 False ⇒ claim 立即不 applies，**不等 TTL 过期**。对照 TTL-only claim（when 空）在 epoch 1 仍 applies ⇒ 两路径可区分。**epoch 驱动作废比时间驱动更及时**（世界换相位即作废，而非等固定 TTL）。

### Ring 2 — 使用时检查门（链入决策路径）

| 量 | 读数 |
|---|---|
| 旁路模式 act | **forage**（predict 不门控） |
| use-check 模式 act | **rest**（负边否决） |
| chain_gates_decision | **True** |
| **R2** | **PASS** |

**机制实证**：同一个会触发负边的 obs，旁路模式链预测不影响动作（仍 forage），use-check 模式链预测门控动作（否决为 rest）⇒ **链从旁路进入决策路径**。

### Ring 3 — 负条件边（W5 [B] 分裂驱动）

| 量 | 读数 |
|---|---|
| 根边 support | 11 |
| 认证OUT 被提议 separator | True |
| revise accepts | 1 |
| active 负条件边 | **1**（when=`["认证OUT"]`） |
| predict(认证OUT obs).energy_hi | **0.0**（负边） |
| predict(认证IN obs).energy_hi | **24.0**（正边） |
| **R3** | **PASS** |

**机制实证**：认证 IN +24 support 建根边 → 认证 OUT 0 反例 → widen 被拒（宽>2.5）→ split 提议认证 OUT separator → validation 接受 ⇒ 长出 (认证OUT, forage)→[0,0] 负条件边。在认证 OUT obs 预测 0（有害），认证 IN obs 预测 24（有益）⇒ 负边区分正确。

## 2. 判词树执行核对（制度补丁①）

预注册 P1/P2/P3 按过环数 3/1-2/0 划分。本轮 3/3 ⇒ **P1**。确认分支 P1 可达且达到（Ring 3 由 W5 [B] 先证，Ring 1/2 本轮实证）。无恒假分支。

## 3. src 升格设计清单（只设计不执行，T4 交付）

### Ring 1（epoch 域章）
- `types.py`：Claim 增 optional epoch 字段，**或** when 含 epoch_is_k 谓词（本轮原型用后者，src 可不改字段）。
- `predicates.py`：epoch_is_k 谓词入 REGISTRY（需 epoch 上下文来源：env phase 或 agent 内部 epoch 计数）。
- `chain.py`：applies 已按 when 谓词判定，epoch 谓词注入后自动 epoch 驱动作废，**无需改 applies**。
- **关键缺口**：epoch 上下文须由 env/agent 提供（原型用 _EPOCH_CTX 注入；升格须接 env phase 信号）。

### Ring 2（使用时检查）
- agent `act()`：返回 action 前插 `use_time_check(obs, action)` 调 chain.predict 门控。
- **须默认关闭 flag**（use_time_check=False），默认分支逐位复现上一版。
- 与决策层否决（Stage12/1210）区别：use-check 是链入决策路径的通用门，非仅 energy_hi<=TOL 否决。
- **关键缺口（1210 教训）**：1210 已证 energy_hi<=TOL 否决误否率 97–99%；use-check 须更细判据（contradictions/置信度）**非简单负边否决**，否则重蹈决策层覆辙。

### Ring 3（负条件边）
- `chain/learn.py`：分裂驱动已能长负条件边（W5 [B]/本轮实证），**src 机制本身不缺**。
- **关键缺口（1140 教训）**：short6 holdout strong 失败 100% only_pos ⇒ 负边在 strong 留出泛化差，须测**负边泛化**非仅机制存在。
- 升格须配契约测试：负边在认证 OUT 预测正确 + 在认证 IN 不误伤。

### 纪律
src 改动须硬规则 1（默认关 flag + 契约测试 + 默认分支逐位复现 + 零漂移 + 落编号文档）；本轮只设计不执行。

## 4. 局限（headline 不超证据，制度补丁⑥）

1. **合成演示世界**：三环在合成 obs/claim 上演示，**非真实世界效应**；真实世界增益须另测（新预注册 + 新带）。
2. **原型可演示 ≠ 可部署**：Ring 1 epoch 上下文原型用注入，升格须接 env 信号；Ring 2 简单负边否决在真实世界误否率高（1210）；Ring 3 负边泛化未测（1140）。
3. **Ring 3 机制本身不缺**：src 分裂驱动已能长负边，缺的是泛化与真实世界有效性，不是机制存在。本轮证明「机制可演示」，不证明「机制在真实世界有用」。
4. **升格 src 未执行**：本轮按 T4 交付定义只给设计；src 改动留待后续轮单独预注册（虽放权已生效）。
5. **零新带零新世界**：不消耗带，不产生真实世界实验证据。

## 5. 意义与下一步

**意义**：T4 三环缺口此前是「事实陈述」（W4/W5 指出缺），本轮**首次把三环各做成可演示最小件并冒烟全过**，证明三环在 scripts 层机制上均可补齐。这为 RSI 闭环（因果推断与自迭代合流）的升格提供了可执行的设计基础。

**下一步（chain）**：
1. **Ring 2 真实世界 use-check 预注册**：用更细判据（非简单负边否决，避 1210 覆辙），测链入决策路径的真实存活效应（新带）。
2. **Ring 3 负边泛化测试**：在 short6 strong holdout 上测负边泛化（1140 缺口），新预注册。
3. **Ring 1 epoch 接 env 信号**：把 _EPOCH_CTX 注入换成 env phase 信号，测 epoch 驱动作废 vs TTL 的真实差异。
4. **src 升格**：若真实世界效应成立，按硬规则 1 单独预注册改 src（默认关 flag + 契约测试）。

## 6. 边界与纪律自查

- **不改 src/**（谓词运行时注入，W5 模式）、不改基线、不改默认值、不动 v0.11/v0.14/v0.15。
- **不改** W5/BB/1108/1114/1140/1213 原文（硬规则 4）。
- **零新带零新世界**：合成演示。
- 资源：内存 6.83GB、单进程演示、affinity=0xFFFF、BelowNormal、<1s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；三环冒烟全过如实记
- [x] headline 不超证据：合成演示 ≠ 真实增益；升格 src 只设计不执行；Ring 2/3 真实世界缺口（1210/1140）写明
- [x] 日期真实；编号 1214 接续；gaps_considered 行首 none