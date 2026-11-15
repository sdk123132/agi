# docs/1024 — 预注册：给无证据格子一个随位置变化的先验（where 通道去退化，方向③）

- 日期：**2026-11-12**（真实本机时钟，落盘时刻 2026-11-12 深夜；结果文档 docs/1025 按其写入时刻真实日期，若已过午夜为 2026-11-13，两时刻都会注明）
- 线：算法穷举线方向③（rho 先验线，Agent B；owner 不在场，已授权自主决策，采纳类动作仍一律等 owner）
- 性质：**新机制**（不是 1021 的 flag 重跑）：给 `_rho_field()` 没有条目的格子一个**随位置变化**的先验，让 `field_cells` 排序键在全候选无证据的步里**不再退化成 `cells`**。
- 上游：docs/1021 §6.6.5（fallback 退化诊断：gf/ff 都给无证据格子同一个常数 ⇒ 全候选无证据时 `new_cells × 常数` 与 `new_cells` 严格同序 ⇒ 退化；**任何单常数 fallback 都修不了**）＋ docs/1021 §6.6.7（仍开着的杠杆 2：须**先证决策出口、再证低覆盖率世界剂量非零，两者缺一就不开跑**）＋ auto-state-agi.md「下一轮」方向③。
- 本文状态：**§0–§6 于任何新机制世界开跑前落盘**（预注册纪律；引擎 flag 已实现但默认关闭，且默认分支零漂移已对 docs/1021 阶段 A r3 存档逐位验证，见 §2.5）。
- 结果文档：docs/1025（待写）。

---

## 0. 判决词表（事前写死，事后不得增删）

| 判决词 | 触发条件 |
|---|---|
| `direction3_closed_G1` | G1 不过（决策出口不存在或不出口）⇒ 方向③关闭，不进 Stage B |
| `direction3_closed_G2` | G2 不过（目标世界剂量 < T）⇒ 方向③关闭，不进 Stage B，附机制诊断 |
| `apparatus_not_ready` | C0 或任一装置门不过 ⇒ 停手写审计，不判任何结果 |
| `action_refuted` | Stage B 跑了但 C1/C2 未过 |
| `history_repeats_vision_harm` | C3 触发（无论 C1/C2）⇒ 拒绝 |
| `mechanism_unexplained` | C1/C2 过但 C4 不过 ⇒ 按字面判，不编故事 |
| `non_discriminative` | C1/C2/C4 过但 C6 不过 ⇒ 反向量臂与正向臂一样好，「位置先验」不是起作用的东西 |
| `candidate_established_two_bands` | C0–C7 全过 ⇒ 候选成立，**仍不自动采纳**（硬规则 1，等 owner） |

**本文不构成采纳预注册。** 即使全门通过，`frontier_rho_prior` 也是默认关闭候选，v0.15 是否推主线由 owner 拍板。

---

## 1. 只读核实（已于本文落盘前完成，零新世界；docs/1020 教训的明文前置）

### 1.1 where 通道在 (plan=True, harvest_first=True) 下的活分支（G1 代码证明，读到比较行号）

**分支划分**（`scripts/curiosity_exploration.py`，行号为本文落盘时的真实行号）：

- `:1626-1628`：`_harvest_chain` 返回 `chain_first`；`front_value, front_target = 0.0, None`。
- `:1652`：`if _sweep_ok and self.frontier and self.rho_hat() > 0:` 进入候选循环（`:1703` `for (cx, cy) in _pts:`，候选 ≤ `TOP_K_FRONTIER=12`）。
- `:1751-1752`：`if self.frontier_pick != "value" and _cands:` 后按 `_m = self.frontier_pick` 选排序键；
  `:1759` `cells` ⇒ `max(_cands, key=c[2])`（纯 new_cells）；`:1761` `field_cells` ⇒ `max(_cands, key=c[2] × _rl(c[4], c[5]))`；`:1763` `field_cells_mirror` ⇒ 反号镜像。
- `:1793`：`front_value, front_target = _best[0], (_best[4], _best[5])` —— **排序键的输出写进 `front_target`**。
- `:1798`：`explore_reserve`（全部臂关闭，跳过）。
- `:1838`：`if self.harvest_first and chain_first is not None and front_target is not None:` ⇒ **压制**（`front_target=None`）。
  **这是杀死 whether 通道的那个分支（docs/1021 §6.6.4）：只在 `chain_first is not None` 时触发。**
- `:1846-1847`：`front_eff = front_value × alpha("frontier")`；`:1864-1869` plan 分支：`front_target is not None` ⇒ 算 `life_front`、`prefer_chain`。
- `:1949-1951`：`take_chain`；**`if chain_first is not None and take_chain:`** —— `chain_first is None` 时此分支**无论 take_chain 取值都不触发**。
- `:1961-1969`：**`if front_target is not None: ... return self._move_toward(pos, front_target[0], front_target[1])` —— 这是出口。**

**⇒ 活分支 = `chain_first is None` 的步**（代理没有可吃的已知食物）：此时
(a) `:1838` 的压制**不触发**（要求 `chain_first is not None`）；
(b) `:1951` 的 chain 分支**不触发**（同一条件）；
(c) `front_target` 由 `:1793` 直接给出，并在 `:1969` 变成移动方向。
**排序键（`:1761`）→ `_best`（`:1793`）→ `front_target`（`:1969` 的 `move_toward`）就是 where 通道的决策出口，逐行可核。**

1021 已证 **with-chain 分支死亡**（`:1838` 压制）；mirror 在 layout 14/20 命与 hf 不同（docs/1021 §6.6.5）是活分支有剂量的旁证——mirror 只改排序键，它动了 14/20 命，说明这条出口确实在搬运决策。

**已知的截断风险（事前写明，不隐藏）**：
- `:1924-1947`：`chain_first is None` 且油箱接近满（`energy > max_energy − meal`）且存在值得等的有生食物 ⇒ rest_hold / room_walk 分支，**绕过 `front_target`**。这是出口的一个合法旁路，只在近满油箱时活跃；剂量在真实动作序列上测（G1/G2），该旁路自动被计入。
- `:1652` 的三个前置（`_sweep_ok` / `self.frontier` 非空 / `rho_hat()>0`）不满足的步无候选循环 ⇒ 无出口。同样由真实动作序列的剂量自动覆盖。

### 1.2 现有密度装置：写者活、读者死、1021 的 flag、先验接在哪一行

| 部件 | 位置（当前行号） | 状态 |
|---|---|---|
| `KERNEL_SIGMA = 1.5` | `:71`（注释「~= cluster ring radius 1.2」） | 活（`_deposit` 读） |
| `FIELD_SHRINK = 0.8` | `:72` | 只被 `_rho_field`/`_s_eff` 读 |
| `FIELD_RATIO_CAP = 5.0` | `:73` | 只被死读者读；**不得重测**（1021 证明读它的函数死，换世界族无效） |
| `_deposit(x, y)` | `:824-837`，调用点 `:745` | **活**：每条命每次发现都写 `self.field[(i,j)] += exp(-d²/2σ²)`（发现点周围 3σ，格心 `(i+0.5, j+0.5)`） |
| `_rho_field()` | `:839-870` | **死读者**（docs/1021：全库 0 调用点；1021 把它接到了 `:1655-1661`，仅 `field_cells*` 键与 `frontier_rho_field` 读） |
| `_s_eff()` | `:872-889`（本轮新增） | `_rho_field` 判别器的**逐字副本**，供先验复用；死函数本体一字未改 |
| 1021 的 fallback | `:1659-1661`：`_fb = rho_g（gf）或 min(_fld.values())（ff）`；`_rl = _fld.get(cell, _fb)` | **先验接在这里**：`_rl` 的 no-entry 分支从常数 `_fb` 换成随位置变化的 `_pos_prior(cx, cy)` |

**⇒ 本轮不新写密度模型。** 「本仓库已有这套 KDE 实现（`_deposit` + `_rho_field`）」（docs/1021 §1.6）的确切含义是：
**写侧（`_deposit` 逐命写 `self.field`）是活的、判别器（`s_eff`）是现成的、读侧（`_rl` 的 fallback）是退化点**。
本轮只把读侧的无证据分支从「常数」换成「随位置的核值」，写侧与判别器逐字复用。

### 1.3 全库 grep：无既有「位置先验」实现（防重复造轮子 + 防第五个死旋钮）

- `grep -rln "rho_prior_pos|pos_prior|position_prior|prior_pos|distance_prior|nearest_disc"`（scripts/ src/ tests/）⇒ **0 文件**。
- `field_cells` 只出现在引擎本体与 1021 的两个脚本（`rho1021_stageb.py` / `rho1021_dose.py`）。
- 1021 §1.1 已核 `frontier_pick` 八个取值无「按已知资源邻近度选前沿」；`rate` 的 `rho_hat()` 是全局标量在 argmax 里被约掉（不含空间信息）。
**⇒ 方向③未被既有实现覆盖，允许开轮；且新 flag 必须接进 `:1761` 的排序键才有出口（§1.1），不会重演「旋钮没接线」。**

### 1.4 带空窗核实

`auto-state-agi.md` `band_algorithm` 的占用记录到 **4000000/4050000（docs/1021）** 为止，并写「下一空窗 +4100000」。
协调者分配给本轮的是 **offset +4200000**（段 4200000–4200979 + 4250000–4250079，其中 4250000–4250079 = p_scarcity 基址 50000 平移）——已核实该两段**无任何登记占用**（state file 与 results/ 均无该 offset 的带产物）。**不占用 +4100000（留给协调者/并行线调度）。**

### 1.5 防线确认（开工前逐条）

- 不动 W2（1020 F4 账本残差 0.0，已关闭）。
- 不重测 `field_ratio_cap`（1021 证明读它的函数死，换任何世界族无效）。
- 不改 `curiosity_exploration.py` 任何既有默认值；不改 src/；`results/` 只追加；日期真实。

---

## 2. 机制：`frontier_rho_prior="pos"`（零新拟合常数）

### 2.1 唯一改动点

引擎新增**一个默认关闭参数**（`scripts/curiosity_exploration.py`）：

```python
frontier_rho_prior: str = "none"    # :141（构造签名，默认关闭）
```

以及候选循环内的一段（`:1674-1690`，全部包在 `if self.frontier_rho_prior == "pos" and _fld and self.ents:` 里）：
把 `_rl` 的 no-entry fallback 从常数 `_fb` 换成 `_pos_prior(cx, cy)`。**默认 `"none"` 时这段一行都不执行，`_rl` 与 1021 落盘版逐字节相同。**

### 2.2 先验定义（映射写死，零新常数）

对**没有 field 条目**的候选（格心 `(cx, cy) = (i+0.5, j+0.5)`）：

```
K(cell)  = max over 发现实体 m of  exp( -((cx−m.x)² + (cy−m.y)²) / (2·KERNEL_SIGMA²) )
prior(cx, cy) = rho_g × ( (1 − s_eff) + s_eff × K(cell) )
rho_g = self.rho_value()            # 既有全局密度（含 rho_prior_counts=3/50 先验）
s_eff = self._s_eff()               # 既有判别器，公式逐字取自 _rho_field（:919-934）
```

- `KERNEL_SIGMA = 1.5`（`:71`，`_deposit` 的核宽）——**先验核与写侧核是同一个核**，`_deposit` 用格心距 `(i+0.5−x, j+0.5−y)`，先验用格心到实体 EWMA 位置 `(m["x"], m["y"])` 的距离，同一形状。
- `s_eff` 的公式逐字复用：`d_nn` = 已发现实体平均最近邻距离，`d_exp = 0.5·sqrt(400/n)`（400 = GRID_N²），`s_eff = FIELD_SHRINK × min(1, max(0, d_exp/max(d_nn,1e-9) − 1)) × min(1, n/6)`。
- **max 不是 sum**：无证据格子的先验 ≤ rho_g（K ≤ 1）；有证据格子走 field 条目，ratio 可达 `FIELD_RATIO_CAP=5` ⇒ 排序「有证据 > 近发现的无证据 > 远的无证据」是结构性的，先验永远不会盖过真实证据。
- **实体集合 = `self.ents.values()`（含已耗尽的）**，与 `_rho_field`/判别器用同一个总体；field 条目也从不衰减，语义一致。
- **零新常数清单**：KERNEL_SIGMA、FIELD_SHRINK、400（=GRID_N²）、n/6、1e-9、rho_prior_counts=3/50、FIELD_RATIO_CAP——全部既有冻结值。新代码里唯一的数字字面量是高斯核定义自带的 `2.0`（与 `_deposit` 的 `2*sig*sig` 同源）。**无任何需要调的参数。**

### 2.3 行为边界（事前写死）

- **冷启动安全**：`_fld` 为空（尚无发现）⇒ 先验段不进入，`_rl = 常数 rho_g` ⇒ 键退化为 cells——此时**本来就没有任何位置信息**，退化是正确的。契约测试单测覆盖（1021 `_rl` lambda bug 教训：默认分支零漂移抓不到新臂的空场 bug，新臂自带 smoke）。
- **n < 2**：`s_eff = 0` ⇒ 先验 ≡ rho_g（常数）⇒ 键退化回 cells。与 field 的判别器同一步调：不到 2 个发现不信任任何形状。
- **均匀信念**：s_eff → 0 ⇒ 先验 → rho_g 常数 ⇒ 退化回 cells。**这正是想要的安全方向**：先验只在信念侧判出「聚簇」时才非退化（layout 信念侧 s_eff 中位 0.8000，docs/1021 A2）。
- **whether 通道不触碰**：`front_value`（`:1734-1736` 的 `_gross`）仍用 `rho_value()`，与 `_rl` 无关（`frontier_rho_field=False`）⇒ 先验只通过 `:1761/:1763` 的排序键生效。**通道隔离与 1021 相同：where 只动 where。**
- **镜像臂**：`field_cells_mirror` 键为 `new_cells × max(0, 2·rho_g − _rl(cell))`，pos 模式下 `_rl` 已含先验 ⇒ 镜像自动是**完整 pos 键的反号**，零额外参数。

### 2.4 臂（Stage A 用前三个，Stage B 全表见 §5.2）

| 臂 | 配置 | 角色 |
|---|---|---|
| `hf` | v0.14 + harvest_first=True | **参照臂**（当前最强候选；注册带 20 种子须与 docs/1021 阶段 A r3 存档逐位） |
| `hf_pos` | hf + frontier_pick="field_cells" + frontier_rho_prior="pos" | **主候选** |
| `hf_pos_mirror` | hf + frontier_pick="field_cells_mirror" + frontier_rho_prior="pos" | **反向臂**（C6 判别力） |

`hf_pos_gf`/`hf_pos_ff` **不再设立**：pos 模式替换的正是 fallback 本身，gf/ff 的分叉（常数取高或取低）在 pos 下不存在——有证据格子走 field 条目（与 gf/ff 相同），无证据格子走先验（唯一新分支）。

### 2.5 实现状态与默认分支零漂移（本节在跑任何新臂世界之前写就）

- 引擎已实现（4 处：`:141` 签名、`:163-170` 存属性、`:872-889` `_s_eff`、`:1674-1690` 先验段），`git diff --numstat` = **234 插入 / 6 删除**（其中 177/6 是 docs/1008–1021 累积的既有未提交插入，1021 §5.10 声明的开工前状态；本轮新增 **57 行**，全部默认关闭路径）。
- **默认分支零漂移已验证**：hf 臂 clean seed 0 的动作序列 SHA256 = `9571181641ce940d…`，与 `results/rho1021_stageA_r3.json` 存档逐位相同（完整 60 命核对在 Stage A 装置门 D1 做）。
- **新臂 smoke 已预跑**（3 命，装置验证非判据）：clean seed 0 pos 与 hf 逐位相同（clean 上先验不改变该命决策）；layout seed 500 与 p_vision seed 700 pos 与 hf 不同。**这些是装置读数，不是 G1/G2 判据；判据只由 §4 的正式 Stage A 跑出。**

---

## 3. 可行性预检三件套（引用 docs/1021 §2 的既有计算，不重跑；本轮零新引擎世界之前完成）

### 3.1 效应量与分辨率（硬规则 10「有空间」前置）

参照臂 hf、天花板 fullinfo，三条已存带（0/3700000/3800000）逐命配对合并（docs/1021 §2.1 表）：
**目标世界 p_resource_layout：fullinfo − hf = +0.0792，95% CI [+0.0125, +0.1458]，3/3 带为正** ⇒ ≥5pp ✓ 且 CI 下界 > 0 ✓。
**声明偏离硬规则 10 字面口径（继承 docs/1021 §2.1 的事前声明，原样重申）**：字面要求 oracle − dflt ≥ 5pp；oracle−hf 在 layout 为 −0.3417（短视 oracle 被代理支配，docs/1012），本线自 docs/1012 起用 fullinfo 作天花板。合并规则只用于「有空间」前置，**绝不用于任何效应主张**（效应主张按硬规则 3 逐带独立判）。
**分辨率**：C1 门槛 +0.05 带和 = 每带 4 命（80 种子带 1 命 = 1.25pp）；独立带 layout 加宽 240（1 命 = 0.417pp），配对 bootstrap 能分辨 docs/1021 §2.1 量级的缺口。

### 3.2 地板效应

- **p_scarcity**：全臂全 0（供给 < 需求，数学地板）⇒ 不参与任何判决。
- **clean**：hf 0.9625，fullinfo 缺口 +0.0250 且 CI 下界 = 0 ⇒ 天花板，不作主张世界。
- ⇒ **主张世界只有 p_resource_layout**（1021 实测 fallback 退化世界，场覆盖率中位 0.3125）。其余世界照跑（C1 带和需要、C3 需要），但增益主张只认 layout 与带和。

### 3.3 先验与真值距离

- 核宽 `KERNEL_SIGMA = 1.5` vs 真实簇环半径 `CLUSTER_RING_RADIUS = 1.2`（`perturbations.py:85`）⇒ 核比簇宽 25%，是既有选择。
- 先验吃的是**代理自己的 EWMA 发现位置**（带噪声、只覆盖已发现部分），不是真值；真值侧 s_eff 表（docs/1021 §2.3：layout 100% 世界开到 0.8 上限、其余六世界 ~0）是**信念侧可达性的上界，不是预测**。
- **已知的迟到问题（docs/1021 §6.4，事前带风险）**：判别器早期每世界都判「聚簇」（发现全挤在路径与传感盘里），n=18–24 后均匀世界才归零。⇒ **先验在均匀世界的早期生命是活跃的，v0.2 的 p_vision 伤害通道（0.613→0.300）结构上存在** ⇒ **C3 伤害门照搬 1021，Fraction 判，不得放宽**。
- 先验单调于「到最近发现的距离」：layout 是 3 簇 × 8 资源的构造事实，簇内未发现资源到已发现资源的距离系统性小于簇外 ⇒ **先验的方向在目标世界有世界构造层面的依据**（不是「碰运气」）；均匀世界里先验会把候选拉向已发现点的方向——这正是历史上造成 p_vision 伤害的机制，由 C3 裁决。

---

## 4. Stage A：探针 + 剂量（两道预门，缺一不开 Stage B；必须可失败）

**装置**：`scripts/rhoprior1024_probe.py`（smoke + 装置门）与 `scripts/rhoprior1024_dose.py`（目标世界剂量深查）。臂 = hf / hf_pos / hf_pos_mirror；条件 = clean / p_resource_layout / p_vision，各注册带**前 20 种子**（SEED_BANDS 基址 + i，i=0..19），**共 180 命 × 3 臂，不消耗新带**（同 1021 阶段 A 口径）。本机 `Pool(3)`（协调者约束：与并行线合计 workers ≤6）。行按 `(cond, seed, arm)` 排序归约；产物带 per-life `seed_rows`。

### 4.1 装置门（不是结果；全过才有资格谈 G1/G2）

| 门 | 量 | 通过条件 |
|---|---|---|
| **D1 存档零漂移** | hf 臂 60 命 vs `results/rho1021_stageA_r3.json` 的 `seed_rows` | surv / n_actions / end_energy / action_digest 逐位相同（60/60） |
| **D2 场分支执行** | pos 臂 20 命（layout）`_rho_field()` 调用计数（包一层计数器，只读不改值） | **> 0**（1021 教训⑤：装置与结果分开写——「分支执行」是装置，「改变决策」才是结果） |
| **D3 先验非恒等** | pos 臂在 layout 的 `_rl` no-entry 分支：同一候选集上 pos 键 argmax ≠ cells 键 argmax 的步数（反事实、状态固定） | **≥ 1 步**（装置层证明先验真的非常数；若为 0，说明先验在实测轨迹上从未区分候选 ⇒ 直接判 `direction3_closed_G2`，机制诊断必附） |
| **D4 空场 smoke** | 每命前几步 field 为空（无发现）时 pos 臂不崩（`_rl` lambda 三元 bug 类，1021 教训④） | 全部 180 命无异常 ⇒ 隐式覆盖；另在契约测试单测空场构造 |
| **D5 先验值域** | pos 先验输出 ∈ (0, rho_g]，有证据格子走 field 条目 | 抽样核对（装置合理性的算术检查） |

### 4.2 G1 决策出口门

- **代码证明**：§1.1 的行号路径（`:1751-1793 → :1838 跳过 → :1951 跳过 → :1961-1969`），本文落盘时已写死。
- **注册带 smoke**：60 命（3 条件 × 20 种子）真实跑 hf_pos vs hf，**逐动作步比较**（不只 digest）：**至少 1 命有 ≥1 步动作差异**。
- **不过 ⇒ `direction3_closed_G1`**，机制诊断必附（出口被什么截断：rest_hold 近满油箱旁路？sweep 门？`rho_hat()≤0`？）。

### 4.3 G2 目标世界剂量门（T = 8，事前写死）

- **量**：p_resource_layout 注册带前 20 种子上，hf_pos 与 hf **动作序列不同的命数 ≥ T = 8**（每命 ≥1 步差异即算「不同」；用真实臂跑，不用反事实步翻转计数——1021 教训②：反事实翻转率不是剂量，除非出口已证，出口由 G1 单独证）。
- **T=8 的依据（低于 8 就是同一种退化的化妆版）**：
  1. 单常数 fallback 家族在同一世界、同 20 种子的实测剂量是 **gf 1/20、ff 5/20**（docs/1021 §6.6.5）。它们与 cells 的差异只来自「部分候选有证据」的步里那个常数的水平——是**退化的化妆版**。一个「随位置」先验若其位置分量弱到翻不动全无证据步的 argmax，它的命数会落在 1–5 带内，与 ff 在种类上不可区分 ⇒ 那不是位置先验，是又一个常数。
  2. **mirror（对同一候选集真正随位置变化的键，方向相反）实测 14/20**——这是「非退化键」在该世界的天然尺度。T=8 = 常数家族上限（5）+3，并要求先验搬动 ≥40% 的命（≥ mirror 的一半）。
  3. 8/20 的失败判据仍可失败：若先验的方向性被传感盘支配（候选 new_cells 差异远大于先验差异），命数会显著低于 8 ⇒ 正确地关门。
- **同时记录（描述，非门）**：clean / p_vision 的不同命数（伤害风险预览）、每命首差异步、差异步数分布。
- **不过 ⇒ `direction3_closed_G2`**，机制诊断必附（先验为什么没剂量：太平（s_eff 被稀释）？被传感盘支配（new_cells 主导排序）？被 chain 分支截断（活分支步数不足）？被 rest_hold 旁路？被 mirror 反证（若 mirror 剂量同样塌到 <8，说明该世界此出口本身低剂量，而非先验弱）？）。

### 4.4 Stage A 判决规则

- D1–D5 任一不过 ⇒ `apparatus_not_ready`，停手写审计。
- G1、G2 **双过** ⇒ 进 Stage B（§5）。任一不过 ⇒ 方向③关闭，**不消耗 +4200000 带**，写机制诊断。

---

## 5. Stage B（条件性：仅当 G1、G2 双过）

### 5.1 带

- **注册带**：SEED_BANDS 原带（clean 0–79、layout 500–579、dynamics 600–679、vision 700–779、hazard 800–879、body 900–979、scarcity 50000–50079）。
- **独立带**：offset **+4200000**（§1.4 已核空窗）；**p_resource_layout 加宽到 240 种子**（4200500–4200739），其余 80，**事前声明**（镜像 docs/1020/1021 口径）。p_scarcity 基址平移到 4250000–4250079。
- 归约按 `(cond, seed, arm)` 排序（硬规则 5）；产物带 per-life `seed_rows`；`results/` 只追加；本机 `Pool(3)`，AC922 不调用，禁装依赖。

### 5.2 臂（7）

| 臂 | 配置 | 角色 |
|---|---|---|
| `v014` | plan + marginal_pricing + frontier_pick="cells" | 锚点，注册带逐位 3.5625 |
| `hf` | v0.14 + harvest_first | **参照臂**，注册带对 docs/1019 存档逐位 |
| `hf_pos` | hf + field_cells + pos | **主候选** |
| `hf_pos_mirror` | hf + field_cells_mirror + pos | 反向臂（C6） |
| `fullinfo` | v0.14 + inject_fullinfo | 天花板（诊断作弊，不进基线） |
| `fullinfo_pos` | fullinfo + field_cells + pos | **恒等安慰剂**（frontier 永久空 ⇒ 键可证永不执行 ⇒ 逐位相同） |
| `v011` | CuriosityAgent 默认构造 | J0 锚点，只跑注册带，逐位 3.0125 |

### 5.3 门（门槛事前写死；阈值一律 `fractions.Fraction` 有理数判，同时记录浮点读数——1021 教训③）

| 门 | 内容 | 门槛 |
|---|---|---|
| **C0 零漂移** | v014 注册带带和 = **3.5625** 逐位；v011 = **3.0125** 逐位；hf/v014/fullinfo 注册带每命 10 存储字段对 docs/1019 存档（`harvest_first_confirm_off0.json`）mismatch=0；同带重跑全字段（含 action_digest）逐位；pytest exit 0；spawn 腿 ≤64；闭合检查按臂类分写（注入臂：增量全 0 ∧ coverage 1.0 ∧ discovered==len(cfg.resources)；非注入臂：三腿 delta 闭合）；**新臂 smoke**：layout 前 20 种子 hf_pos 与 hf 的差异命数 == Stage A 探针读数（确定性复现） | 全部 True，任一 False ⇒ 停手写审计 `apparatus_not_ready` |
| **C1 全局采纳门** | hf_pos − hf 的 7 世界带和 | **≥ +1/20（0.05）于两带**，且配对 bootstrap **CI 下界 > 0 于两带**（B=10000、seed=20261112、带内按世界分层重抽，宽带不三倍加权） |
| **C2 目标世界**（在协调者五门之上额外加严，事前声明） | p_resource_layout 存活 − hf | **≥ +1/20 于两带** 且 CI 下界 > 0 两带。理由：方向③的目标世界就是 layout；只涨别处不涨目标世界的候选关闭不了「where 退化」这个故事（协调者门表没点名 C2，本文把 1021 的 C2 补回，属加严不加宽） |
| **C3 伤害门** | p_vision 存活 − hf | **任一帯 < −1/40（−0.025）⇒ `history_repeats_vision_harm` 拒绝**（无论 C1/C2）；另：任何世界**两带都** < −1/20 ⇒ 拒绝 |
| **C4 机制门（盲带=独立带）** | layout 探索腿：disc/move 比之比（hf_pos ÷ hf，带内平均 disc ÷ 平均 move）、探索移动减少（hf 平均 − hf_pos 平均）、发现损失（hf 平均发现 − hf_pos 平均发现） | 比 **≥ 1.25**、移动减少 **≥ 10.0 步**、发现损失 **≤ 2.0**（阈值继承 docs/1021 C4 / docs/1020 F2 形状，**声明为继承**；参照读数 hf 探索腿 0.1188/0.1022 vs 收割腿 0.3558/0.3921） |
| **C6 判别力门** | hf_pos_mirror 在 layout 相对 hf | **至少一帯 ≤ −1/20**；若镜像臂 ≥ hf 于两带 ⇒ C6 失败 ⇒ `non_discriminative`（判别量是「反方向策略的存活差」，docs/1018 教训，不选覆盖率） |
| **C7 恒等安慰剂** | `fullinfo_pos` vs `fullinfo` | 全部命逐位相同（action_digest/surv/n_actions/end_energy；结构性，非统计） |

**判决优先级（事前写死）**：C0 不过 ⇒ 停手审计；C3 触发 ⇒ `history_repeats_vision_harm`；C1 或 C2 不过 ⇒ `action_refuted`；C1/C2 过而 C4 不过 ⇒ `mechanism_unexplained`；C1/C2/C4 过而 C6 不过 ⇒ `non_discriminative`；全过 ⇒ `candidate_established_two_bands`（仍不采纳，等 owner）。

### 5.4 算力与产出

- 注册带 7 臂 × 560 命 = 3920；独立带 6 臂 × 720 = 4320；零漂移重跑 3920。Pool(3)。
- 产物：`results/rhoprior1024_probe.json`（Stage A 探针）、`rhoprior1024_dose.json`（Stage A 剂量）、
  `rhoprior1024_stageb_off0.json` + `_off4200000.json` + `_off0_rerun.json`、`rhoprior1024_judgement.json`。
- 脚本：`scripts/rhoprior1024_probe.py` / `rhoprior1024_dose.py` / `rhoprior1024_stageb.py` / `rhoprior1024_judge.py` / `rhoprior1024_doccheck.py`。
- 契约测试 `tests/test_rhoprior1024_contract.py`（默认 "none"、默认分支行为、空场不崩、先验值域、`_s_eff` 与 `_rho_field` 判别器一致性、退化恒等）。

---

## 6. 纪律与边界

1. **不改基线**：默认值一字不改（`frontier_rho_prior` 默认 `"none"`）；v0.14 = 3.5625、v0.11 = 3.0125 须逐位复现。
2. **不采纳**：本文不是采纳预注册；即使 `candidate_established_two_bands`，v0.15 是否推主线由 owner 拍板（硬规则 1）。
3. **不事后改判据**：本文没预料到的情形按字面判并如实报，另写新文档（硬规则 4）。
4. **装置与结果分开写**（1021 教训⑤）：D2（分支执行）是装置，「多少命不同」是结果；一个真实的 no-op 不得被判成装置失败。
5. **新臂自带 smoke**（1021 教训④）：空场路径、n=1、n=2 都在契约测试里单测。
6. **阈值 Fraction**（1021 教训③）：所有阈值门用有理数，同时记录浮点读数。
7. **剂量≠效应**：Stage A 通过只说明「会动」，不预示方向（§4.2/§4.3 的门测的是剂量与出口，不是收益）。
8. **不重跑已关闭路线**：1019/1020/1021 的确认、归因与关闭不重跑；W2 不重开；`field_ratio_cap` 不重测。
9. **日期诚实**：本文落盘 2026-11-12；docs/1025 按写入时刻真实日期；禁止未来日期。
10. **工作区状态如实报**：`curiosity_exploration.py` 相对 HEAD 有 **234 插入 / 6 删除**（含既有 177/6）；本轮新增 57 行全部默认关闭；不提交（提交由 owner 决定）。
11. **r1→r2 自查预案**：发现仪表错就走修、重跑、逐命证明修正纯描述性、r1 留痕引用 r2（docs/1020/1021 先例）。

---

## 7. 落盘后更正（Stage B 开跑前，G1/G2 未受影响）

- **2026-11-12 深夜（Stage A 已跑完并双过之后、Stage B 开跑之前）**：§5.3 C4 的「发现损失」原写为
  「hf 发现 ÷ hf_pos 发现 ≤ 2.0（比值版）」，与声明的继承来源（docs/1021 judge 的实现：
  `mean_discovered(hf) − mean_discovered(arm) ≤ 2.0`，绝对差版）不一致。**已改为绝对差版**，
  与 docs/1021 judge 逐字一致。G1/G2（§4）与此无关，Stage A 判决不受影响。
  更正在 Stage B 开跑前做出，无任何 Stage B 数据存在。
- **2026-11-13 晨（自审计轮，S2）**：§1.2/§2.1/§2.5 的四处引擎行号引用原写
  `:143 / :165-171 / :919-934 / :1663-1690`（落盘时凭预审计读数估计，未逐一 grep），
  已逐一核对改为实际行号 `:141 / :163-170 / :872-889 / :1674-1690`；
  §1.2 表中 `_deposit` `:871-884, 调用 :785` → `:824-837, 调用 :745`、
  `_rho_field` `:886-917` → `:839-870`。**§1.1 的决策路径行号（:1626–:1969 十一处）逐一
  grep 复核全部原本正确，无需改动**；行号更正不影响任何判据与判决
  （G1 出口路径的行号自始正确）。

## 8. 参考

- docs/1021 §6.6.5：fallback 退化机制（本机制的直接上游）
- docs/1021 §6.6.4：whether 通道恒等证明（为什么本轮不设 whether 臂）
- docs/1018 C6：判别量 = 反方向策略对照（镜像臂设计来源）
- docs/1020 F2：探索腿 disc/move 装置与参照读数（C4 继承来源）
- docs/1012：fullinfo 天花板口径与「重规划器路线证据关闭」
- Kernel density / informative path planning 先验艺术：docs/1021 §1.6 与 §参考（density-based frontier search、GP-IPP、UCB+KDE 均为既有工作；本仓库已有 KDE 实现，本轮只接读侧）
