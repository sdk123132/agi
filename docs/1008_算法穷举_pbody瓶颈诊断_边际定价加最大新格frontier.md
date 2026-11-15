# 1008 — 算法穷举：p_body 瓶颈的诊断与「边际定价 + 最大新格 frontier」组合

日期：2026-11-12（本机时钟）
线：算法穷举线（owner「赌就完了」指示：先创造算法出成果，后研究原理）
取号：**1008**（原取 1007，落盘后发现审计线 `1007_预注册_不变量锚定因果链候选_…` 先于本文 32 秒落盘（18:33:54 vs 18:34:26）⇒ 第八次撞号；按「先落盘者保号」惯例本文让号移 1008，1008 落盘前已验唯一。1003–1006 亦被审计线占用，本线 1003/1004 撞号见 auto-state docs_reserved）
状态：**已完成**。§1–§3 诊断 + 探索性枚举；§4 预注册（先于执行落盘）；§5 注册带 +.550 / 独立带 +.575 复现 + 增益分解；§6 原理与局限。**marginal_cells 为 v0.12 候选，等 owner 拍板，未改基线。**

---

## 0. 背景与动机

chain 线（确定性因果链）已穷举关闭（docs/998–1001；审计线 docs/1004–1006 把关闭证据降级为 `not_established`，但不在本文裁决范围）。owner 指示转向「创造算法穷举破解瓶颈」。

v0.11 正式基线（`results/curiosity_v011_formal.json`，带和 3.0125）的瓶颈：
- **p_body：curiosity 1.25%（1/80）vs oracle 31.25%（25/80）** —— 25× 差距，oracle−dflt=30pp ≥ 5pp，**有空间**（硬规则 10 满足）。
- p_scarcity：curiosity 0% vs oracle 0% —— 无空间（oracle 也 0），本文不动。

前两次从零造的 bandit 算法（Thompson docs/1003、UCB docs/1004）在 clean 上 0%（Curiosity 100%），证明问题不是多臂 bandit，世界模型才是关键。**结论：不替换 CuriosityAgent，而是在其已有机制空间里穷举。**

## 1. 诊断（已测，`results/pbody_death_diag.json`）

p_body 能量预算（`perturbed_world("p_body", 900)`）：
- initial=50, max=100, forage_gain=25, **rest_gain=0**, passive=1.5, move=2.0, 24 资源, supply=650。
- **idle 地板 = 650/1.5 = 433 步 > 300**：若吃光全部资源且不动，轻松存活。预算充足。
- 300 步生命可负担移动步数 = (650 − 300×1.5)/2.0 = **100 步**。

死亡步分布（80 种子）：

| 桶 | baseline | marginal |
|---|---|---|
| <100 | 7 | 6 |
| 100–199 | 16 | 6 |
| 200–249 | 21 | 23 |
| **250–299** | **35** | **43** |
| 300 存活 | 1 | 2 |

**关键发现：**
1. **休息是致命的**：rest_gain=0 ⇒ 休息纯亏（每步 −1.5，零回收）。rest_floor / frugal_combo 把平均寿命砸到 125–147 步（baseline 216）。代理必须觅食，不能学 oracle「没事就休息」——oracle 知道全部资源位置，Curiosity 不知道，休息=饿死。
2. **marginal_pricing 是唯一正向结构杠杆**：1→2/80，平均寿命 238.1（**超过 oracle 224.7**），觅食 2865 vs 2013。
3. **marginal 把 43/80 死亡集中到 [250,300)**——就差临门一脚。
4. marginal 发现率 0.86（漏 ~3 资源 = 75 能量 = 50 被动步），恰好等于 [250,300) 的缺口。

## 2. 原理（先出成果后研究原理 —— 这里原理已清楚）

**边际定价是理性决策规则。** 被动成本每步必付（无论移动还是休息），所以决定「是否移动到食物」时，相关的边际成本只是移动附加费 move_energy_cost，而非 full step_cost。用 full step_cost 给旅行定价**重复计算了被动成本**，使代理过度保守、过度休息、饿死。`marginal_pricing=True` 把旅行定价改成 move_energy_cost（`_harvest_chain:1307`、gamble 层 `:1754`），是经济学上正确的边际规则。

**gamble 层的 value>0 门是理性的，不该破。** rest_gain=0 时，一次「负价值」旅行（gain < steps×step_cost）后接休息会**缩短**寿命（净差 (25−steps×3.5)/1.5 < 0）。所以「垂死挣扎式觅食」反射不会帮忙——本文不造它。真正的杠杆是**发现效率**（漏掉的 14% 资源）+ 边际定价。

## 3. 探索性枚举（已跑，非确认性）

 round 1（`results/pbody_frugal_enum_full.json`，80 种子）：

| 变体 | 存活 | 平均步 | 发现率 |
|---|---|---|---|
| oracle | 25/80=.312 | 224.7 | — |
| baseline | 1/80=.013 | 216.5 | .81 |
| **marginal** | **2/80=.025** | 238.1 | .86 |
| plan_off | 0/80 | 198.9 | .89 |
| plan_off_marginal | 0/80 | 233.4 | .90 |
| marginal_room | 0/80 | 233.8 | .88 |
| rest_floor | 1/80 | 146.7 | .53 |
| room_walk | 0/80 | 218.5 | .85 |

round 2（`results/pbody_frugal_enum2_full.json`，marginal × frontier_pick）：

| 变体 | 存活 | 平均步 | 发现率 |
|---|---|---|---|
| marginal | 2/80=.025 | 238.1 | .86 |
| marginal_rate | 1/80 | 246.5 | .91 |
| **marginal_cells** | **3/80=.037** | 245.5 | .90 |
| marginal_nearest | 1/80 | 251.3 | .91 |
| marginal_rate_rt | 1/80 | 239.4 | .88 |

**marginal_cells（边际定价 + 选「揭示最多新格」的 frontier）= 3/80 = 3.75%**，是 baseline 的 3×。发现率 0.90。注意：marginal_nearest 寿命最长（251.3）却只活 1/80 ⇒ **活得久 ≠ 活到 300**，分布尾部 matters。

## 4. 预注册：7 世界确认性比较（执行前落盘）

**假设 H1**：marginal_cells 在 p_body 上优于 baseline，且**不回归其他 6 世界**（7 世界带和 ≥ 3.0125）。

**判据（先写死）**：
- C1（p_body 增益）：marginal_cells 的 p_body 存活数 > baseline（配对，同 80 种子）。
- C2（无回归，硬规则 1）：7 世界带和 ≥ baseline 3.0125。**若任一世界显著下降导致带和 < 3.0125，则 marginal_cells 不可用作全局改进**，只能记为 p_body 专属候选。
- C3（统计谨慎，硬规则 3）：3/80 vs 1/80 的存活计数极小，**单带不算结论**。本文只报点估计 + 配对翻转数，不宣称显著；需独立带复现才算确立。

**可行性三件套（硬规则 2）**：
- 效应量与分辨率：p_body 1→3/80，绝对 +2.5pp；80 种子下 3 个存活者的 Wilson 95% CI 约 [0.8%, 10.5%]，与 baseline 1/80 的 CI 大幅重叠 ⇒ **分辨率不足以判显著**，本文定位为「方向性正结果 + 机制」，非「确立的改进」。
- 地板效应：p_body oracle 31.25% ⇒ 头顶有 30pp 空间，非地板；但 curiosity 侧 1.25% 接近地板，增益的绝对量天然小。
- 先验与真值距离：marginal_pricing 用 config 真值 move_energy_cost（baseline 本就读取真值，estimate_costs=False），不引入新拟合参数；frontier_pick="cells" 是结构离散选择，零拟合参数。

**装置**：`scripts/pbody_variant_7world.py`，7 条件 × 80 种子 × 300 步，baseline 与 marginal_cells 同脚本同种子配对。零漂移：baseline 列须复现 `curiosity_v011_formal.json` 逐位（硬规则 5）。

## 5. 结果（已执行）

### 5.1 注册带 7 世界（`results/pbody_7world_marginal_cells.json`）

| 条件 | baseline | marginal_cells | Δ | 存活数 |
|---|---|---|---|---|
| clean | .975 | .975 | +.000 | 78→78 |
| p_resource_layout | .500 | .512 | +.012 | 40→41 |
| **p_dynamics** | .475 | **.800** | **+.325** | 38→64 |
| **p_vision** | .675 | **.850** | **+.175** | 54→68 |
| p_hazard | .375 | .388 | +.013 | 30→31 |
| p_body | .013 | .037 | +.025 | 1→3 |
| p_scarcity | .000 | .000 | +.000 | 0→0 |
| **带和** | **3.0125** | **3.5625** | **+.5500** | |

baseline 列逐位复现 `curiosity_v011_formal.json`（零漂移，硬规则 5 满足）。

### 5.2 独立带复现（offset +3,100,000，`results/pbody_7world_marginal_cells_off3100000.json`）

| 条件 | baseline | marginal_cells | Δ |
|---|---|---|---|
| clean | .963 | .963 | +.000 |
| p_resource_layout | .450 | .388 | **−.062** |
| **p_dynamics** | .325 | **.738** | **+.413** |
| **p_vision** | .725 | **.925** | **+.200** |
| p_hazard | .163 | .175 | +.012 |
| p_body | .037 | .050 | +.013 |
| p_scarcity | .000 | .000 | +.000 |
| **带和** | **2.6625** | **3.2375** | **+.5750** |

**主效应跨两独立带复现**（硬规则 3 满足）：p_dynamics +.325/+.413，p_vision +.175/+.200，带和 +.550/+.575。增益由大计数驱动（p_dynamics 注册带 38→64、独立带 26→59），非小样本侥幸。

### 5.3 增益分解（注册带，`results/pbody_7world_marginal_off0.json`）

| 变体 | 带和 | Δvs baseline | 主要来源 |
|---|---|---|---|
| baseline | 3.0125 | — | |
| marginal（仅边际定价，frontier_pick=value） | 3.2625 | +.250 | p_dynamics +.162、p_hazard +.112 |
| marginal_cells（边际定价 + cells） | 3.5625 | +.550 | 在 marginal 基础上 p_vision −.013→+.175、p_dynamics +.162→+.325 |

**两个 flag 各自有贡献且协同**：边际定价 +.250（理性决策杠杆），cells frontier 再 +.300（信息增益杠杆）。cells 把 p_hazard 的 +.112 回吐到 +.013，但 p_vision/p_dynamics 的增益远超补偿。

### 5.4 判据核对

- **C1（p_body 增益）**：注册带 1→3/80 ✓，独立带 3→4/80 ✓（两带均正）。
- **C2（无回归）**：注册带和 3.5625 ≥ 3.0125 ✓，独立带和 3.2375 ≥ 2.6625 ✓。**但 p_resource_layout 独立带 −.062（注册带 +.012）**——围绕零的小波动，须诚实记录（见 §6）。
- **C3（统计谨慎）**：p_body 计数仍小（3/80），但**总增益不依赖 p_body**，由 p_dynamics/p_vision 的大计数驱动，跨带复现 ⇒ 主效应确立；p_body 单项仍只作方向性正结果。

## 6. 原理、局限与下一步

**原理（成果已出，原理清楚）**：
1. **边际定价**：被动成本是沉没的（每步必付），旅行决策只该计移动附加费。baseline 用 full step_cost 重复计价 ⇒ 过度保守。这是经济学正确的边际规则，零拟合参数。
2. **最大新格 frontier（cells）**：选「揭示最多未观测格」的方向 = 最大化信息增益。在**发现受限**的世界（p_vision 限视野、p_dynamics 资源移动使密度估计 rho_hat 过期）里，纯信息增益比 rho 加权的「value」更稳健——value 依赖可能过期的密度估计，cells 不依赖。

**局限（不许过度解读）**：
- p_resource_layout 独立带 −.062：cells 在该族略亏，净效应仍正但不是全族单调改进。
- p_body 3.75%/5.0% 仍远低于 oracle 31.25%：**发现式代理在高体价下的探索成本是结构性困难**，本文未闭合，只是改善。
- p_scarcity 仍 0%（oracle 也 0，无空间）。
- **这是默认关闭的候选组合，不是基线变更**（硬规则 1）。baseline 仍 v0.11（带和 3.0125）。

**下一步（等 owner 拍板）**：
- 若采纳：marginal_cells 作为 **v0.12 候选**，需正式复验 + 更新 `registered_artifacts.json` 冻结 + 新预注册确立带和 3.5625。本文不静默改基线。
- 可继续穷举：cells 在 p_hazard 的回吐提示「按世界自适应选 frontier 规则」可能有额外增益，但那会引入条件依赖（违背零调参理想），须谨慎。
- 独立带 3100000–3100979 / 3150000–3150079 已消耗，登记入 auto-state band_cursor。