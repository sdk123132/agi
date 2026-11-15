# 1049 预注册（机制归因线 Agent H1）：sparse_8 捕获率三带递减的**纯离线因子分解**——把 `capture_rate_declining_trend_warning`（docs/1045 §6.5 / 1046 §5）分解到 rate_exposed / 触发命内每命收益 / 分母 D_q2 / 暴露份额四因子，判定「真实机制衰减 vs 带间异质性化妆」；判据、阈值、判决树全部事前冻结；零新世界、零带消耗、零引擎/flag/装置改动

- 日期：2026-11-13（08:1x 本机时钟，真实日期，硬规则 7；本文落盘于任何分解计算执行之前——
  §10 的可行性预检探针只查结构与量级，不产出任何判据数字）
- 线：**机制归因线（Agent H1，末轮）**——执行与结果写 docs/1050
- 授权链：owner 决定台账 D-2026-11-12-03；任务书（协调者 2026-11-13 早晨）指定本轮为
  **v0.16 采纳决策前的最后一块信息**，预算约束「最后一轮，约 15M token 内完成，收工即止」
- 轮型：**纯离线分析轮**（docs/1020 机制归因先例：measurement，不新增候选/flag/默认值）。
  **零新世界、零带消耗**（只读三带已落盘 per_life 产物）；零 src/ 改动、零引擎改动、
  零装置改动、既有脚本与产物一字不动（新文件仅：本文、docs/1050、
  `scripts/capdecl1049_decomp.py`、`scripts/capdecl1049_doccheck.py`、
  `results/capdecl1049_decomp.json`、`results/capdecl1049_judgement.json`、
  `inbox/night_20261112/agentH1_handoff.md`）。
- **被归因对象**：docs/1046 §5 判定的 sparse_8 捕获率跨带形态
  cap₁=0.5604（1039 带）→ cap₂=0.5064（盲带）→ cap₃=0.3856（第三带），
  严格单调递减且 cap₃ < 两带均值 − 两带极差 ⇒ `capture_rate_declining_trend_warning`
  （只记录不设门）。任务书问题：**这是「真实机制衰减」还是「带间异质性化妆」？**

## 0. 一句话

用三条独立带（1039 / blind1043 / arb1045）的 per_life 产物做**精确代数分解**：
capture_b = D_trig_b / D_q2_b，而（§3 恒等式，须逐位验证）D_trig_b = rate_exposed_b ×
exposure_b × B_fired_b（其中 exposure_b = 存活到步 101 的份额、B_fired_b = 触发命内
trigger−carry 条件存活收益），故 capture₁/capture₃ = 四因子比之积，取对数得**精确份额分解**
（和恒等于总对数降幅，浮点残差 ~1e−15 如实报）；再对每因子做 band1→band3 差的配对
bootstrap 可分离性检验，按 §6 冻结判决树产出四词之一：
`decline_driven_by_<因子>`｜`decline_is_band_heterogeneity`｜`decline_mixed_<两因子>`｜
`decomposition_underpowered`。**全部判据数字由 `scripts/capdecl1049_decomp.py` 产出，
本文不含任何待产出的结果数字**（§10 预检量级数字标注为「预检探针、非判据」）。

## 1. 原料与对账锚（只读，逐位对账是装置门）

| 产物 | 用途 |
|---|---|
| `results/multitrig1039_main.json` | 带 1（400 命/格）seed_rows |
| `results/blind1043_main.json` | 带 2（352 命/格）seed_rows |
| `results/arb1045_main.json` | 带 3（352 命/格）seed_rows |
| `results/multitrig1039_judgement.json` | 带 1 对账锚：`StageB`（D_trig mean/CI）、`Q2_replication_readout`、`capture_rate_trigger_over_reset`、`trigger_rates_stageB` |
| `results/blind1043_judgement.json` | 带 2 对账锚：`StageB_blind`、同上 |
| `results/arb1045_judgement.json` | 带 3 对账锚：`StageB_third_band`、`capture_rate_third_band`、`trigger_rates_thirdband` |

**对账门（G0，先于一切分解）**：脚本重算的三带 D_trig.mean、D_q2.mean（4 位舍入）
与各自 judgement 产物逐位相等；cap 重算 = `round(round(Dt,4)/round(Dq,4), 4)`
（arb1045_judge.py 逐字口径）与 `capture_rate_*` 字段逐位相等；rate_exposed 重算
（Fraction `n_fired/n_exposed`，n_exposed = steps ≥ 101 口径）与各带 `trigger_rates_*`
的 `rate_exposed_fraction` 逐位相等。**任一不等 ⇒ 停手写审计，不产判决词**
（装置错误按硬规则 6 处理，非本轮词表内事件）。

## 2. 口径沿袭（与 arb1045_judge.py 逐位可对账）

- 配对差：`alive` 字段按 `int(bool(t)) − int(bool(c))`（judge `paired_vec` 逐字）；
  配对键：带 1 用 `seed`（0–399），带 2/3 用 `global_s`（0–351）。
- 暴露口径：`steps >= 101`（judge `STEPS_PER_PHASE + 1`）。
- 触发口径：`trig_fired_total > 0`（含 @100 早期火，沿 1040 §3.2 口径如实记豁免）。
- 分辨率线 1/25、Fraction 判、4 位舍入、B=10000、2000-rep 块、0-based round 百分位
  ——全部沿 docs/1045 §1 冻结惯例（本线的可分离性检验也用同一 bootstrap 惯例，§5）。

## 3. 分解恒等式（先冻结；§10 预检已证其成立性前提）

记 b ∈ {1,2,3}（带序按时间：1039 → blind → arb1045），n_b 为带内配对数（400/352/352），
S_b = Σ_配对 (alive_trig − alive_carry)，Dq_b = Σ_配对 (alive_reset − alive_carry)，
f_b = 触发命数（trig_fired_total > 0），e_b = 暴露命数（steps ≥ 101）。

- **恒等式（ID1）**：D_trig_b = S_b/n_b = (f_b/n_b) × (S_b/f_b) = rate_all_b × B_b，
  **当且仅当未触发命的 alive 差恒为 0**。§10 预检探针已查：三带两族
  **未触发命 alive 差违例 = 0/189, 0/174, 0/183（sparse_8）与 0/88, 0/100, 0/89（short6）**
  ——恒等式前提成立（L6r digest100 + 静界零火行为恒等的既证性质在存活终局层的体现）。
  正式分解器内建全量重查（G1 门）：任一带族违例数 > 0 ⇒ 记
  `nonfired_contribution_b = Σ_{未触发}(a_t−a_c)/n_b` 并报
  `impure_factorization` 标注；若 |nonfired_contribution| > 0.10（任一带）⇒
  判决词强制 `decomposition_underpowered`（分解不再精确）。
- **四因子乘积形式（ID2）**：capture_b = rate_exposed_b × exposure_b × B_b / Dq2_b，
  其中 rate_exposed_b = f_b/e_b、exposure_b = e_b/n_b、B_b = S_b/f_b（触发命内每命收益）、
  Dq2_b = Dq_b/n_b。rate_all_b = rate_exposed_b × exposure_b 是导出二分（并报）。
- 因子命名冻结：`rate_exposed`（触发率，暴露口径）、`fired_benefit`（触发命内每命收益）、
  `exposure_share`（暴露份额——活到首次切换的命占比）、`denominator_dq2`
  （D_q2 = reset−carry 分母，进入分解时取其**倒数比**）。
- **侧归属（冻结，判定用）**：机制侧 = {rate_exposed, fired_benefit}（触发装置自身的
  产出率与单次产出，装置常数三带不变——sha256 同锚——其变动只能来自「规则 × 世界」
  交互中被规则侧承接的部分）；世界侧 = {exposure_share, denominator_dq2}
  （exposure_share = 相位 0 世界致死性；D_q2 = 该带世界对携带信念的惩罚幅度——
  触发臂不进入其计算）。**注意方向**：D_q2 三带缓降（0.2275→0.2188→0.1989）⇒
  其对数份额预期为负（分母缩水反而**抬高**捕获率、抵消递减）——世界侧因子并不天然
  制造递减，这正是「化妆」假设可被证伪的地方。
- **交换性备注（冻结进判定语境）**：三带是同族同装置的不同种子块（可交换块）。
  在可交换零假设下，三块呈现「严格单调递减」这一特定排序的先验概率为 1/6——
  趋势警示词本身是序型规则，其「趋势」解读恰是本轮要检验的对象。若所有因子的
  band1→band3 移动都不可分离，诚实读法是「递减与带级抽样变异相容」。

## 4. Q1 判定输入：精确份额分解（无随机成分）

- 总降幅 L = ln(cap₁/cap₃)（cap 取 §2 对账后的 4 位值）；各因子份额
  s_f = L_f / L，L_f = ln(v₁/v₃)（denominator_dq2 取 ln(Dq2₃/Dq2₁)）。
  精确性：比值一律先用 `Fraction`（由整数计数构造，非舍入值）再转 float 取对数；
  残差 s_resid = 1 − Σs_f（预期 |s_resid| < 1e−9，如实报）。
- 分段分解（band1→2、band2→3）同式并报（定位递减发生在哪一段）。
- 派生读数：机制侧合计 M = s_rate + s_benefit，世界侧合计 H = s_exposure + s_denom。

## 5. Q1 可分离性检验（冻结；判定树 §6 的输入）

对每个因子 f 的 band1−band3 差做配对 bootstrap 95% CI：

- **重抽样单位**：fired_benefit 在触发命集合内重抽（差值向量 = 触发命 (a_t−a_c)）；
  rate_exposed 在暴露命集合内重抽（指示量 = 是否触发）；exposure_share 在全部命上重抽
  （指示量 = steps ≥ 101）；denominator_dq2 在全部命上重抽（alive_reset − alive_carry）。
- **惯例**（逐字沿 docs/1045 §1）：B=10000、2000-rep 块、0-based round 百分位、
  端点 4 位舍入后 `Fraction` 判 0；**每带独立 rng 实例，种子冻结**：
  band1 = `default_rng(20261113)`、band2 = `default_rng(20261114)`、
  band3 = `default_rng(20261115)`；两带差分布 = 逐元素相减（带间样本独立）。
- 「因子移动真实」（real movement）⇔ 该因子 band1−band3 差的 95% CI 不含 0。
- **条件收益声明（诚实边界，冻结）**：B_b 是**以触发为条件**的量（post-treatment
  conditioning）——它用于**记账分解**（恒等式 ID1/ID2 要求），**不构成因果断言**；
  因果断言只属于 D_trig 本身（docs/1020 SACE 口径的分账纪律）。

## 6. Q1 判决树（事前冻结；阈值全部 `Fraction`；执行顺序即下述顺序）

- **G0 对账门 / G1 恒等式门**失败（§1/§3）⇒ 停手审计，不产判决词（非词表事件）。
- **步骤 1（driver 认定）**：driver = 正份额因子中 s_f 最大者（s_f > 0 的因子；
  denominator_dq2 份额为负时自然出局——抵消方向不构成「驱动」）。
- **步骤 2（driver 可分离性）**：driver 的 band1→band3 CI 含 0 ⇒
  - 若任一世界侧因子（exposure_share / denominator_dq2）s_f ≥ 1/4 且其 CI 不含 0
    ⇒ **`decline_is_band_heterogeneity`**（递减骑在世界侧因子的真实移动上）；
  - 否则 ⇒ **`decomposition_underpowered`**（主因子移动在噪声内且无可指认的世界侧
    真实移动；note 如实记「严格单调排序与带级抽样变异相容（可交换零假设下概率 1/6）」）。
- **步骤 3（driver 真实时）**：second = 其余正份额因子中 s_f 次大者。
  - s_driver ≥ 3/5 且（second 不存在或 s_second < 1/4）⇒
    - driver ∈ {rate_exposed, fired_benefit} ⇒ **`decline_driven_by_<driver>`**
      （真实机制衰减，指认主因子）；
    - driver ∈ {exposure_share, denominator_dq2} ⇒ **`decline_is_band_heterogeneity`**。
  - s_driver ≥ 1/4 且 s_second ≥ 1/4 ⇒ **`decline_mixed_<driver>_<second>`**（两因子）。
  - 其余情形 ⇒ **`decomposition_underpowered`**（穷尽兜底）。
- 退化条款：任一带 B_b ≤ 0 或 Dq2_b ≤ 0 ⇒ 对数分解失效 ⇒
  **`decomposition_underpowered`** + 原始计数如实全报。
- **判决词表（冻结，不许事后新造）**：`decline_driven_by_rate_exposed`｜
  `decline_driven_by_fired_benefit`｜`decline_is_band_heterogeneity`｜
  `decline_mixed_rate_exposed_fired_benefit`｜`decline_mixed_rate_exposed_exposure_share`｜
  `decline_mixed_fired_benefit_exposure_share`｜`decomposition_underpowered`。
  （mixed 词只列两因子组合的穷举；denominator_dq2 份额预期为负，若其进入 mixed 组合
  属计划外语境，按 `decomposition_underpowered` 兜底并如实报份额表。）
- 判决词只对 **sparse_8** 产出（任务书对象）；short6 跑**同一套分解器**作对照（Q3），
  其份额表与因子移动如实全报，但**不产判决词**（short6 的带间形态已被 1045 §6.5 冻结
  规则判为 `capture_rate_fluctuation`，非本轮归因对象；对照价值 = 同一分解口径下
  两族因子结构差异定位）。

## 7. Q2 相位/时机定位（读数层，无门；「可失败的读数」预注册）

- **相位切片**：触发命按首火相位分（`first_fire_step // 100` ∈ {1, 2}），每带每族报
  B|phase1 与 B|phase2；**可失败读数**：比较 Δ₁ = B₁|p1 − B₃|p1 与
  Δ₂ = B₁|p2 − B₃|p2——若收益衰减只集中在一个相位，写明（如「衰减集中于相位 1 火」）；
  两相位 Δ 同号且同量级 ⇒ 记「衰减不区分相位」。
- **时机切片**：首火滞后 lag = first_fire_step − (first_fire_step//100)×100，分箱冻结：
  {0–2（快火）, 3–9（中火）, ≥10（慢火）}；每带每族报 B|bin 与 bin 占比；同式比较
  带间衰减的箱位分布。早期火（@100，phase 0 记账为 fire_step=100）按 1040 §3.2 口径
  单列，不入 lag 分箱。
- 全部读数 descriptive；**不设门、不回头改 §6 判决**。

## 8. Q3 带间异质性对照（读数层，无门）

- **带难度表（分母效应检验）**：每带每族，v015_S（carry）/ v015r_S（reset）/ v015_T
  （静界孪生，零切换）三格在三个边界的存活率——steps≥101 / steps≥201 / alive——
  加 meals_per_phase 均值。T 格是**无切换世界难度计**：T 的三边界存活跨带比较
  直接量化「第三带的世界本身更难/更易」；carry S 格 − T 格同边界差 = 切换代价。
- **污染量化**：exposure_share 的份额 s_exposure 即「暴露端污染」的精确度量；
  D_q2 的份额 s_denom 即「分母端污染」的精确度量（负号 = 抵消方向）。
- **两族对照**：short6 跑同一套分解（§3–§5 全同），逐项并列两族份额表与因子
  可分离性——定位「short6 为什么稳定」（其 cap 非单调、判 fluctuation）在因子结构上
  对应什么差异（预期读法：short6 分母 D_q2 跨带上升 0.0825→0.108→0.1165、分子非单调，
  与 sparse_8 的「分子速降 + 分母缓降」结构相反——以脚本产出为准）。

## 9. Q4 诚实外推（纯描述；公式事前冻结；**明确标注不是预测**）

- **公式（冻结）**：对三点 (t, y_t) = (1, D_trig₁), (2, D_trig₂), (3, D_trig₃)
  （4 位舍入值）做最小二乘直线 ŷ = a + b·t（b = (y₃−y₁)/2，a = ȳ − 2b，脚本算），
  令 ŷ = 0 解 t₀ = −a/b；sparse_8 产出；capture 率三点同式附报（次级）。
  t₀ 报小数 2 位 +「第 ⌈t₀⌉ 带降到 0」的整数读法。
- **有效性声明（冻结文本，docs/1050 原样引用）**：三点外推**不受任何机制支持**——
  三带是可交换种子块，D_trig 无跨带漂移机制；本外推**不是预测、不进判决、不构成
  采纳/缓采纳依据**，仅量化「若趋势按最机械的直线延续，还剩几带余量」的账面数字。
  外推有效性不受保证；t₀ 附近 CI 未算（三点无法支撑置信带，如实声明）。

## 10. 可行性预检三件套（硬规则 2；预检探针于本文落盘前执行、只查结构与量级）

1. **效应量与分辨率**：对象效应量级大——捕获率三带 0.5604→0.3856（相对降幅 ~31%，
   绝对 −17.5pp）；但**因子层的可分离性是真实风险**：预检探针显示主候选因子
   fired_benefit 三带量级 0.2417→0.2191→0.1598（带 1→3 差 ≈ 0.082），而每带
   B 的二值差均值 CI 半宽 ≈ 0.055–0.06（n_fired = 211/178/169）⇒ **带 1→3 差
   是否排 0 属于边界情形**——`decomposition_underpowered` 分支必须保留且是
   大概率着陆点之一（如实预注册，不因追求判词而放宽阈值）。
2. **地板效应**：三带全 (格, 族) 最低存活 0.2983 ≈ 6.0 倍地板 1/20（docs/1046 §1 已核）；
   分解层粒度：触发命 169–312/带、暴露命 227–360/带、非触发命 88–189/带，无空层。
3. **先验与真值距离**：零新机制、零新常数、零拟合——分解是精确代数恒等式
   （ID1/ID2，前提已由预检探针证实：未触发命 alive 差违例全 0）；设计迭代次数 = 0；
   唯一「自由度」是 §6 阈值（3/5、1/4）与 §5 种子，全部事前冻结于本文。

## 11. 执行清单（本文落盘后按序）

1. `scripts/capdecl1049_decomp.py`（新建；**不改任何既有脚本**）实现 §1–§9 全部口径
   与判决树；输出 `results/capdecl1049_decomp.json`（全部分解明细：因子表、份额、
   分段、Q2/Q3 读数、外推）+ `results/capdecl1049_judgement.json`（对账门结果、
   恒等式门结果、可分离性 CI、判决词 + note）。refuse-overwrite。
2. docs/1050（结果）：全部数字由产物引用；doccheck 全部小数
   （`scripts/capdecl1049_doccheck.py`，新建，对两个产物 + 三带 judgement 产物核对）。
3. 交接 `inbox/night_20261112/agentH1_handoff.md`：判决词、因子分解表、两族对照、
   外推数字、拟议状态行、**S2 = 对 v0.16 采纳决策的三行建议**（递减是真 →
   建议缓采纳 + 追因；是异质性 → 建议可进采纳流程；混合 → 给条件；只建议不决定）。
4. S1 自审计（交接内）：判词与冻结树逐条对账、本文日期/落盘序（本文 mtime 早于
   两产物）、既有文件零改动核对（git status 新增文件清单）。
5. 不更新 auto-state-agi.md（多代理并行写冲突，拟议状态行放交接，由协调者收口）。

## 12. 边界（本轮不主张什么）

- 本轮**不改变** `confirmed_three_bands`（docs/1046）与捕获率趋势警示词的任何记录；
  判决词是**归因层读数**，不进任何门、不构成撤回/降格依据（1045 §6.5 纪律延伸）。
- 本轮**不采纳、不拒绝 v0.16**；对采纳决策只输出三行建议（交接 S2，只建议不决定）。
- 不外推 7 世界带、衰减装置、补货装置；Q4 外推仅限任务书指定的 sparse_8 D_trig
  （capture 率外推为次级描述）；不外推 short6。
- 条件收益（B）是记账量非因果量（§5 声明）；不检验最优记忆策略；
  不对触发时机代价定价（1039/1044/1046 均声明为遗留，本轮不接管）。
- `decomposition_underpowered` 的语义：per_life 粒度不足以把递减指认到单一因子
  ——**不是**「装置故障」也**不是**「趋势被证伪」；趋势警示词保持原样。
