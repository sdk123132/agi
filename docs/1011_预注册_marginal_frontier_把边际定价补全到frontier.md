# 1011 — 预注册：marginal_frontier（把边际定价补全到 frontier sweep）

日期：2026-11-12（本机时钟）
线：算法穷举线（owner「继续…遇见难题想方法解决…实在无法解决直接穷举…去 github 翻一翻别重复造轮子…赌就完了」）
取号：**1011**（落盘前验唯一：`docs/1010_结果_不变量候选按预注册关闭_…` 已被审计线占用 ⇒ 第九次撞号；按「先落盘者保号」惯例本文取下一空号 1011。1010 归审计线，本文不动它。）
状态：**已完成，否证（`action_refuted`）**。零漂移门 C0 过；C1/C2 失败、C3 负向复现（注册带 −.1375、独立带 −.2500，p_body 两带均 0）。marginal_frontier 不采纳，v0.14 基线不动，flag 保留默认关闭。机制：边际定价适用于确定收益的收割，不适用于不确定收益的探索（§8.5）。

---

## 1. 背景与瓶颈

v0.14（`marginal_pricing=True + frontier_pick="cells"`，显式配置）已采纳为主线推荐基线（docs/1009，7×80 带和 **3.5625**）。剩余最大空间是 **p_body**：v0.14 存活 **3/80=3.75%** vs oracle **25/80=31.25%**，oracle−dflt=27.5pp ≥ 5pp（硬规则 10「有空间」成立）。p_scarcity oracle 也 0%，无空间，本文不动。

docs/1008 已诊断 p_body：预算充足（idle 地板 650/1.5=433 步 > 300，可负担 ~100 移动步）；rest_gain=0 使休息纯亏；marginal_cells 把 43/80 死亡集中到 **[250,300)**「就差临门一脚」；发现率 0.90，漏 ~10% 资源 ≈ 缺口。13 个 frugality flag 变体（rest_floor/room_walk/plan_off/nearest/rate…）全失败，最好 3/80 ⇒ **flag 微调已触顶**。

## 2. 机制发现（本文杠杆，读代码所得，非新造算法）

**边际定价只应用了一半。** `marginal_pricing=True` 时：
- harvest chain（`curiosity_exploration.py:1307`）：`price = steps*move_energy_cost*price_scale`（边际）✓
- gamble 层（`:1754`）：同样边际 ✓
- **frontier sweep 价值（`:1577`）：`value = _gross*mult - steps*step_cost`（仍全价，忽略 marginal_pricing）✗**

后果：在高被动成本世界（p_body passive=1.5, move=2.0, step_cost=3.5），frontier 旅行被全价 3.5 高估成本（正确边际成本只是移动附加费 2.0，被动 1.5 无论动/休都付）⇒ 代理**系统性低估探索价值** ⇒ 偏向休息。census 实测 marginal_cells 在 p_body 上 rest_hold+rest ≈ 8366 步（~42%）。探索不足 → 漏资源 → 死在 [250,300)。

**这与已采纳的边际原理完全一致，只是补全被遗漏的分支**——不是新原理、不是新拟合参数，符合「别重复造轮子」（边际成本定价=经济学先验，docs/104）。GitHub 文献核查：重型 POMCP/MCTS（Silver & Veness 2010；CC-POMCP NeurIPS 2018）是部分可观测规划的标准方法，但本瓶颈是**已有世界模型内的一处定价不一致**，外科手术式补全比替换为重型规划器更高 EV、更低风险，故先赌这个。

## 3. 机制（默认关闭 flag）

新增 `marginal_frontier: bool = False`：
- `:1577` 改为 `_fprice = steps*move_energy_cost*price_scale if self.marginal_frontier else steps*step_cost; value = _gross*mult - _fprice`。
- **affordability 门（`:1578` `steps*step_cost < energy-0.5`）保持全价**——安全门用真实能量耗（移动确实付 passive+move），与 harvest/gamble 的安全门口径一致。
- plan 生命比较（`:1639`）的真实能量耗项保持全价；frontier 价值升高经 `front_eff` 自然传入 life_front。
- 默认 False ⇒ v0.11/v0.14 逐位不变（硬规则 1/5）。

候选 **v0.15 = `CuriosityAgent(plan=True, marginal_pricing=True, frontier_pick="cells", marginal_frontier=True)`**。

## 4. 预注册判据（先写死，执行前落盘）

**假设 H1**：marginal_frontier 提高 p_body 发现率与存活（更多探索→更少漏资源→活过 250），且不回归其他 6 世界。

- **C0（零漂移，已过）**：默认构造逐条件复现 `curiosity_v011_formal.json`=3.0125；v0.14 配置复现 `curiosity_v014_formal.json`=3.5625。产物 `results/mf_zero_drift.json`，`all_match=True`，pytest exit 0。
- **C1（p_body 增益）**：v0.15 的 p_body 存活数 > v0.14（配对，同 80 种子）。报 up/down 翻转数。
- **C2（无回归，硬规则 1）**：7 世界带和 v0.15 ≥ v0.14 **3.5625**。若任一世界下降使带和 < 3.5625，则 v0.15 **不可用作全局改进**，只能记 p_body 专属候选或负结果。
- **C3（独立带复现，硬规则 3）**：offset **+3200000** 独立带上方向复现（p_body 增益方向 + 带和 ≥ 该带 v0.14）。单带不算结论。

**判决规则**：C1+C2+C3 全过 ⇒ v0.15 候选，等 owner 拍板采纳（不静默改基线）。C2 失败 ⇒ 记回归，p_body 专属或负。C1 失败 ⇒ 负结果 + 机制诊断（探索增多但是否浪费能量）。

## 5. 可行性三件套（硬规则 2）

- **效应量与分辨率**：p_body v0.14=3/80，Wilson 95% CI ≈ [0.8%, 10.5%]。即便 v0.15 翻倍到 6/80（CI ≈ [2.8%, 14.7%]）仍大幅重叠 ⇒ **p_body 单项在 80 种子下分辨率不足以判显著**，只作方向性正结果。确认性权重放在 **7 世界带和**（p_dynamics/p_vision 大计数）+ **跨独立带复现**。本文不宣称 p_body 单项显著。
- **地板效应**：p_body oracle 31.25% ⇒ 头顶有空间，非地板；但 curiosity 侧 3.75% 近地板，增益绝对量天然小。p_scarcity 双方 0，无空间，不计。
- **先验与真值距离**：**零新拟合参数**。marginal_frontier 用 config 真值 `move_energy_cost`（与 marginal_pricing 同源，baseline 本就读取真值，estimate_costs=False）；是结构离散选择（全价 vs 边际价），无阈值可调。

## 6. 装置与种子带

- `scripts/mf_variant_7world.py`：Pool(6)，按 (cond,seed,arm) 确定性归约（硬规则 5）；臂 v014/v015（可选 v015_value 分解）；收存活/平均步/发现率/census/配对翻转。`--only p_body` 做 smoke，`--offset 3200000` 做独立带。
- `scripts/_mf_zero_drift.py`：零漂移门（已跑，C0 过）。
- 注册带：SEED_BANDS 原带（clean 0–79 等）。独立带：offset +3200000 ⇒ **3200000–3200979 + 3250000–3250079**（p_scarcity 50000+3200000），执行后登记入 auto-state band_algorithm。3100000 带已消耗（docs/1008），不复用。

## 7. 诚实边界

- 这是**补全已有原理的一处遗漏**，不是新算法发现；若有效，原理早已清楚（边际定价），贡献是「发现并修复 frontier 分支的不一致」。
- 方向不确定：更多探索也可能在高体价下浪费能量反而早死。C1 可能失败，本文接受负结果。
- p_body 小计数，单项不判显著；任何采纳都须 C2 无回归 + C3 跨带。
- 不改 CuriosityAgent 默认、不改 J0 锚点、不改信任根（硬规则 1）。

## 8. 结果（已执行）——**否证：marginal_frontier 是净负，两带复现**

### 8.1 零漂移 C0 ✓
`results/mf_zero_drift.json`：默认构造 7×80 逐条件复现 v0.11=**3.0125**，v0.14 配置复现 **3.5625**，`all_match=True`；pytest exit 0。7 世界跑里 v014 列注册带 SUM=3.5625 再次逐位复现（硬规则 5）。

### 8.2 p_body smoke（探索性，`results/mf_7world_off0_p_body.json`）——**C1 失败**

| 臂 | 存活 | 平均步 | 发现率 | forage | rest+rest_hold | target_frontier | plan_frontier |
|---|---|---|---|---|---|---|---|
| v014 | **3/80** | 245.5 | .902 | 3127 | 8366 | 2152 | 3707 |
| v015 | **0/80** | 235.6 | .898 | 2880 | 7721 | 2430 | 4224 |

配对翻转 **up 0 / down 3**（3 个存活者全死）。机制假设方向**反了**：marginal_frontier 确实增加探索（target_frontier +278、plan_frontier +517），但 **forage −247、发现率反降（.902→.898）、寿命缩短（245.5→235.6）**。 tight-budget 世界里更便宜的探索只是把能量浪费在无效 sweep 上，而非收割已知食物。

### 8.3 7 世界注册带（`results/mf_7world_off0.json`）——**C2 失败（回归）**

| 条件 | v014 | v015 | Δ |
|---|---|---|---|
| clean | .975 | .938 | −.037 |
| p_resource_layout | .512 | .550 | +.038 |
| p_dynamics | .800 | .738 | −.062 |
| p_vision | .850 | .863 | +.013 |
| p_hazard | .388 | .338 | −.050 |
| p_body | .037 | .000 | −.037 |
| p_scarcity | .000 | .000 | .000 |
| **带和** | **3.5625** | **3.4250** | **−.1375** |

### 8.4 独立带 offset +3200000（`results/mf_7world_off3200000.json`）——**C3 负向复现**

| 条件 | v014 | v015 | Δ |
|---|---|---|---|
| clean | .975 | .925 | −.050 |
| p_resource_layout | .475 | .438 | −.037 |
| p_dynamics | .775 | .700 | −.075 |
| p_vision | .900 | .850 | −.050 |
| p_hazard | .287 | .312 | +.025 |
| p_body | .062 | .000 | −.062 |
| p_scarcity | .000 | .000 | .000 |
| **带和** | **3.4750** | **3.2250** | **−.2500** |

p_body 两带均 0（注册带杀 3、独立带杀 5）。回归方向跨两独立带一致（−.1375 / −.2500），**非单带侥幸**。

### 8.5 判决与机制诊断

**C1 失败、C2 失败、C3 负向复现 ⇒ marginal_frontier 作为全局改进被否证（`action_refuted`）。** 不采纳，v0.14 基线不动。flag 保留默认关闭（硬规则 1，零漂移已证）。

**机制（为什么边际定价对 harvest 有益、对 frontier 有害——原理的作用域边界）**：
- harvest 的目标是**已知资源、确定 payoff**（一口 25）。被动成本沉没，旅行只计移动附加费是正确的边际规则，避免过度保守 ⇒ +0.250（docs/1008）。
- frontier 的目标是**不确定 payoff**：`_gross = new_cells × rho_value × meal` 本就是一个**乐观的期望估计**（docs/527 实测高估 2.2–3.8×）。全价 step_cost 定价是一股**有益的保守**，恰好对冲这份乐观。把 frontier 也改成边际价 ⇒ 撤掉保守 ⇒ 相对确定收割**系统性高估不确定探索** ⇒ 过度探索、浪费能量、早死。
- ⇒ **「frontier 用全价、harvest 用边际价」不是 bug，是特征**：定价口径必须匹配 payoff 的确定性。边际原理的作用域是**确定收益的收割**，不是**不确定收益的探索**。本文最初把这处不一致读成「遗漏」，实测证明它是不对称的理性设计。

### 8.6 对 p_body 瓶颈的意义

p_body 3.75% vs oracle 31.25% 的缺口**不是定价口径问题**。13 个 frugality 变体（docs/1008）+ 本文 marginal_frontier 全失败，确认**贪心 chain-vs-frontier 架构内的 flag 空间已穷举触顶**。剩余缺口是**部分可观测下探索成本的结构性困难**（oracle 有全信息、代理没有）。要在架构层面闭合，需换规划器（rollout/MCTS 等部分可观测规划，Silver & Veness 2010 / CC-POMCP NeurIPS 2018），属重型架构变更，另议。

### 8.7 种子带登记
独立带 offset +3200000 ⇒ **3200000–3200979 + 3250000–3250079** 已消耗，登记入 auto-state band_algorithm。