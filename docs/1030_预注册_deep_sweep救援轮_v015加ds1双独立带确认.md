# docs/1030 — 预注册：deep_sweep 救援轮（主候选 v0.15+ds1，双独立带确认）

- 日期：2026-11-13 01:1x（本机真实时刻 `date` 查证；全文禁未来日期，硬规则 7）
- 线：算法穷举线 · deep_sweep 救援线（Agent A3 夜班，收工 06:30）
- 授权：owner 决定台账 D-2026-11-12-03（夜间自主推进 + 烧法指令「用算力强行破解没做到的难题或指标」）+ 协调者任务书（deep_sweep 救援轮：新预注册 + 双独立带确认）。
- 性质：**确认轮预注册**。零实现改动、零新 flag、不改任何默认值、不改 `src/`、不改既有脚本（`scripts/enum1026_*.py`、`enum1029_*.py`、`hf_adop1022_run.py` 等一字不动，只复制成新脚本再改）。
- 落盘前已验：`docs/1030_*`、`docs/1031_*`、`results/ds1030_*`、`scripts/ds1030_*` 均不存在（ls 为空）；+4400000 与 +5000000 两带（含 p_body 加宽延伸段 4400980–4401139 / 5000980–5001139）在 `results/` 内容层 grep 零命中，auto-state `band_algorithm` 行明记「4400000–4400979 + 4450000–4450079 空窗未占；下一未分配空窗：offset +5000000」。
- **防篡改锚**：本文 §0–§10（预注册部分）落盘后立即算 sha256 记入 §11 结果部分开头，再开跑；结果部分只增不改，预注册原文一字不改（硬规则 2/4）。

## 0. 一句话

枚举线（docs/1026/1027/1029）收口 = `enumeration_no_survivor`，留下的唯一稳定正信号是 **deep_sweep 边际 +13.5312 命/臂**（ds=True −9.625 vs False −23.1562，256 臂 × 240 种子单轴边际；docs/1027 §6b）。本轮把**主候选 = v0.15 + deep_sweep**（`mp1+cells+sc95+ds1`，harvest_first=True）在**两条全新独立带**（offset +4400000 与 +5000000）上做 7 世界 × 配对确认。确立门吸取 docs/1027（单带假阳性，CI 下界仅 1/80）与 docs/1029（5 盲带 G1 0/10）的教训：**两带各自过 + 两带合并过 + 两带 G2 全过**才判确立；任一门不过 ⇒ collapsed，如实写。副臂仅记录不判。

## 1. 臂（冻结）

| 臂名 | kwargs（除默认外全列） | 角色 |
|---|---|---|
| `fpcells_mp1_pl1_sc95_ds0`（REF） | `plan=True, marginal_pricing=True, frontier_pick="cells", sweep_cutoff=0.95, deep_sweep=False, harvest_first=True` | 参照臂 = v0.15 显式配置（docs/1023 采纳） |
| `fpcells_mp1_pl1_sc95_ds1`（MAIN） | 同 REF，`deep_sweep=True` | **主候选臂，唯一挂主判据** |
| `fpnearest_mp0_pl1_sc95_ds1`（SIDE1） | `plan=True, marginal_pricing=False, frontier_pick="nearest", sweep_cutoff=0.95, deep_sweep=True, harvest_first=True` | 副臂，仅记录 |
| `fprate_mp0_pl1_sc95_ds1`（SIDE2） | 同 SIDE1，`frontier_pick="rate"` | 副臂，仅记录 |
| `v014`（REC014） | `plan=True, marginal_pricing=True, frontier_pick="cells"`（无 harvest_first、无 ds） | 可选记录臂（任务书授权「若跑则记录不设门」），新带行为锚 |
| smoke 专用 ds0 孪生 `fpnearest_mp0_pl1_sc95_ds0` / `fprate_mp0_pl1_sc95_ds0` | 同 enum1029 §2 副臂配置 | 只在 smoke 跑（注册带 2 种子，零新带），供 SIDE 臂接线分流判定 |

- plan 全取 pl1：docs/1027 §6(a) 已证明 plan 轴在 `harvest_first=True` 下全网格零行为出口（30,720 对逐位同流），取 pl1 为代表并在此声明。
- `deep_sweep_mode` 固定 `"priced"`、`deep_sweep_h` 固定默认 12（docs/1026 §2.1 排除表：mode 的 random/matched_random/observed 是 docs/396/398/419 的安慰剂/判别模式，非候选；h 是数值轴不入本轮）。**零新拟合参数。**
- **多重比较诚实声明（预注册）**：MAIN 是事前指定的唯一候选（依据 = 枚举切片上 deep_sweep 是唯一稳定正边际 + docs/394/395/399 历史正描述性证据，选点在旧带上、本轮两带对其完全盲）；SIDE1/SIDE2 是「枚举幸存族（mp0+nearest/rate）加 ds1」的机制切片读数，**只记录、不参与任何判决**；若副臂读数好而 MAIN 不过，本轮**不把幸存判给副臂**，那须另立新预注册。REC014 不设门。

## 2. 种子与带（事前写死）

两条全新带，标准布局 + **p_body 加宽到 240**（镜像 docs/1020/1022 口径：`WIDE` 目标世界从 `SEED_BANDS` 基址起连续 240 个种子；hf_path_1020.py:45–48 先例——raw seed 数字与其它条件段的任何重叠无害，`perturbed_world` 按 `(cond, seed)` 双键生成世界）。

**Band A（offset +4400000）**

| 条件 | 种子 | n |
|---|---|---|
| clean | 4400000–4400079 | 80 |
| p_resource_layout | 4400500–4400579 | 80 |
| p_dynamics | 4400600–4400679 | 80 |
| p_vision | 4400700–4400779 | 80 |
| p_hazard | 4400800–4400879 | 80 |
| **p_body** | **4400900–4401139** | **240** |
| p_scarcity | 4450000–4450079 | 80 |

**Band B（offset +5000000）**：同布局（clean 5000000–5000079、layout 5000500–5000579、dynamics 5000600–5000679、vision 5000700–5000779、hazard 5000800–5000879、**p_body 5000900–5001139（240）**、scarcity 5050000–5050079）。

- p_body 加宽段超出名义窗 o+979 的部分（**4400980–4401139 / 5000980–5001139**）本轮消耗并登记；落盘前已核这些 (p_body, seed) 对无任何既有产物（grep 零命中）。
- 消耗段登记口径：A = 4400000–4400879 + 4400900–4401139 + 4450000–4450079；B = 5000000–5000879 + 5000900–5001139 + 5050000–5050079；带内剩余空隙 = 4400880–4400899 + 4401140–4401199（B 同）。精确 (cond, seed, arm) 台账进产物 `per_life`（docs/863/867 教训）。
- 开跑前已核 auto-state `band_algorithm`/`band_cursor` 行：两段零占用。

## 3. 装置

- 引擎逐行复制自 `scripts/enum1026_run.py`（谱系：hf_adop1022_run.py → enum1026_run.py，docs/1022 F0b 同源、docs/1026 smoke/C0 对 docs/1019 存档逐位验证过；enum1026_run.py 本身含 deep_sweep_cnt 计数），最小改：臂集固定（§1）、7 世界标准布局 + p_body WIDE 240、两带 offset 参数化、保留腿字段（cells/disc/moves by leg）与全部逐命字段。**原脚本一字不动。**
- 新脚本：`scripts/ds1030_run.py`（`--smoke` / `--c0` / `--main`）、`scripts/ds1030_judge.py`（判门 + 机制切片）、`scripts/ds1030_doccheck.py`。产物前缀 `results/ds1030_*`；`results/` 只追加。
- 逐命字段 = enum1026_run.py 全套：surv / death_step / end_energy / moves_total / moves_harvest / moves_explore / bites / gained / coverage_end / discovered / blocks / deep_sweep_cnt / headroom_violation / closure_cells / closure_disc / cells_by_leg / disc_by_leg / moves_by_leg。
- 归约：并行行按 `(cond, seed, arm)` 排序后累加（硬规则 5）。`Pool(3)`（S2 线在跑，workers 合计 ≤6）。

### 3.1 smoke（先于任何新带消耗，零新带）

- 臂集 = §1 全部 7 臂（5 正式臂 + 2 个 smoke 专用 ds0 孪生）× 7 世界 × 注册带 p_body 种子 {900, 901} = **98 命**。
- 门：(i) closure_cells/closure_disc 全真、headroom 违例 0；(ii) REF 臂 p_body 2 命 × 11 字段与 docs/1019 存档 `results/harvest_first_confirm_off0.json`（arm=harvest_first）逐位（float 容差 1e-12，int 严格相等）；(iii) **deep_sweep 接线门**（enum1026 smoke 口径）：3 个 ds1 臂（MAIN/SIDE1/SIDE2）各自在 14 命内至少满足「某命 `deep_sweep_cnt>0`」或「与自身 ds0 孪生臂（MAIN↔REF；SIDE1↔fpnearest_mp0_pl1_sc95_ds0；SIDE2↔fprate_mp0_pl1_sc95_ds0）在 (surv, death_step, moves_total) 上分流」。
- smoke 不过 ⇒ 判 `apparatus_not_ready`，停手写诊断，不消耗新带。

### 3.2 C0（装置门，先于主跑）

- **C0a**：REF 臂 p_body 900–979（80 命）vs `results/harvest_first_confirm_off0.json`（arm=harvest_first, cond=p_body）11 字段逐命逐位。mismatch 必须 = 0。
- **C0b**：REF 臂 p_body 4100900–4100979 vs 今晚存档 `results/hf_adop1022_band_r1.json`（arm=v015）逐位（= enum1026_c0 口径镜像）。mismatch 必须 = 0。
- 任一不过 ⇒ `apparatus_not_ready`，停手。

## 4. 主跑

- 5 正式臂 × 7 世界 × (80 或 240) × 2 带 = 每臂每带 560+160 = 720 命，共 **7,200 命**（smoke/C0 的 258 命不占新带：smoke 用注册带 900/901、C0 用注册带与今晚已消耗带）。
- `--main` 一次跑完两带全部臂；零漂移不适用（无默认分支新跑——REF 臂的零漂移由 C0a/C0b 承担）。

## 5. 门（事前写死；阈值门一律 `fractions.Fraction` 判，同时记录浮点读数，判决只用有理数）

### 5.1 G1（主判据，只挂 MAIN）

MAIN 对 REF 的 p_body 配对差（同种子，240 种子/带）：

- **G1-A**：Band A 配对 bootstrap 95% CI 下界 > 0；
- **G1-B**：Band B 同；
- **G1-P**：两带合并（按 (band, seed) 确定性拼接：Band A diff 向量按种子升序 + Band B diff 向量按种子升序 = 480 对）bootstrap 95% CI 下界 > 0。

bootstrap 惯例 = docs/1022 §5 / docs/1026 §6.2 / docs/1029 §4 同款：**B=10000、`random.Random(20261113)`（每次 CI 计算独立新实例）、按种子配对重抽、百分位 `sorted[int(round(q*(B-1)))]`（0-based）**；每次重抽的差为 `Fraction(s, n)`，端点用 `Fraction` 判与记录。

### 5.2 G2（每带，无全局回归）

- **G2-A / G2-B**：MAIN 臂带和 ≥ REF 臂带和 − `Fraction(1, 10)`（即不低于 REF − 0.1000）。带和 = Σ_c surv_c/n_c（n_body=240、其余 80，有理数；镜像 docs/1020 加宽带口径：加宽世界的率按 240 种子算进带和）。
- REF 带和由本轮 REF 臂行直接算出（同 240 口径，配对可比）。

### 5.3 确立条件

**确立 ⇔ G1-A ∧ G1-B ∧ G1-P ∧ G2-A ∧ G2-B 全过。** 附加记录（非门）：p_body McNemar 精确两尾 p（Fraction 组合数计算，min(b,c) 二项尾 ×2 封顶 1）；逐带配对 up/down；逐世界配对差；MAIN/SIDE 臂 deep_sweep_cnt 剂量读数。

### 5.4 副臂与记录臂

- SIDE1/SIDE2：逐带记录 p_body 配对差 / bootstrap CI / 带和 / G1G2 布尔读数（同公式同惯例，bootstrap seed 同 20261113），**不参与判决、不触发任何采纳**。
- REC014：只记录逐世界存活列与带和。

## 6. 判决词（预先定义，不许事后新造）

| 条件 | 判决词 |
|---|---|
| smoke / C0 任一不过 | `apparatus_not_ready`（停手写诊断，不消耗新带） |
| §5.3 五门全过 | `survivor_confirmed_two_bands`（仍不自动采纳，硬规则 1，等 owner） |
| §5.3 任一门不过 | `confirmation_collapsed`（如实写哪条带哪条门败；**一过一不过也记 collapsed，不许合并报喜**） |

## 7. 可行性三件套（硬规则 2）

- **效应量与分辨率**：效应先验 = 枚举切片 deep_sweep 边际 +13.5312 命/臂（240 种子口径 ≈ 5.6pp）与 docs/395/399 的 9/9 块正描述性证据（T−C +3.0pp、T−M +1.48pp）。分辨率 = p_body 240 种子/带配对 + 两带合并 480 对配对 bootstrap（docs/1019 实测 80 种子配对 CI 宽 ~0.3 量级，480 对更窄），对 5pp 量级效应充足。**已知风险如实声明**：枚举切片同时显示 ds1 与 best 前沿选择轻度互斥（ds1 best +11 vs ds0 best +18，docs/1027 §6c），MAIN 的真实效应可能小于边际均值甚至为负——这正是本轮用「两带各自 + 合并」三重门的原因；若 MAIN 不过而副臂读数好，如实记 collapsed，不追认副臂（§1 诚实声明）。
- **地板效应**：p_body 非地板（v0.15 五带 19–32/80）；p_scarcity 结构性地板（两臂恒 0）只报不计门分异（docs/1026 §6.2 口径）。
- **先验与真值距离**：**零新拟合参数**——deep_sweep 是结构开关，mode=priced 零常数，h=12 与其余全部取构造器默认；无任何新估计量。先验 = docs/1027 §6 边际表 + docs/394/395/399；真值 = 本轮两带配对差。

## 8. 纪律

1. 本文落盘后才许跑 smoke/C0/主跑（硬规则 2）；预注册部分 sha256 锚定先于执行。
2. 阈值门全部 Fraction，浮点读数并记，判决用有理数（docs/1021 教训③）。
3. `results/` 只追加，产物前缀 `results/ds1030_*`；新脚本前缀 `scripts/ds1030_*`；`curiosity_exploration.py`/`src/`/全部既有脚本一字不动。
4. `Pool(3)`，workers 合计 ≤6；不装依赖；GPU 不需要；本机跑；AC922 不调用（auto-state resources 行）。
5. docs/1031 全部数字由脚本产出并注明产物路径；落盘后跑 `scripts/ds1030_doccheck.py` 程序核对全部小数（enum1029_doccheck 模式）。禁止心算。
6. **零实现改动**（全部用既有 flag，引擎为已验证装置的复制）⇒ 无需新契约测试，**pytest 不跑**（docs/1026 §9.5 先例声明）；若执行中发现需要，先在 docs/1031 声明再补。
7. 全零警觉（docs/848–850）：ds1 臂若 `deep_sweep_cnt` 整排 0，先查装置再下结论（本预注册 smoke 门(iii)已前置拦截）；任何整排 0.0000 先查装置。
8. 不得重跑：docs/1026/1027/1029 的网格、确认带与 5 盲带；docs/1019–1023 的确认/归因/关闭/恒等安慰剂。本轮与其只共享存档读取与锚点复验（C0）。
9. **机制切片（结果必做）**：ds1 对 p_body 的作用路径——`deep_sweep_cnt` 剂量、腿拆分（explore vs harvest 的 cells/disc/moves）、「多扫到了什么、省了什么」，另做**结构恒等检查**：deep_sweep 只在兜底分支（branch 5）触发，MAIN 中 `deep_sweep_cnt==0` 的命按代码结构必须与 REF 同种子命逐位相同（预期 0 差异；任何差异 = 装置事故）。写进 docs/1031 附录。

## 9. 次级队列（主轮收口后继续，收工 06:30）

- **S1（若 collapsed）**：把 deep_sweep 的「为何粗筛有效、独立带不复现」写成机制诊断（对齐 docs/1029 教训结构），并入 docs/1031 与交接——服务「p_body 突破必须换机制」的定性。
- **S2（若 confirmed）**：给出「v0.16 = v0.15 + deep_sweep」的采纳预注册**草案**（只草案，不执行、不采纳——采纳等 owner 追认流程），放交接。
- **S3**：自审计轮（逐节对产物、查引用），错配当场修并披露。

## 10. 执行清单（预注册落盘后按序）

1. sha256 锚定 §0–§10 → 2. smoke（98 命，零新带）→ 3. C0a + C0b（160 命，注册带 + 今晚带复用）→ 4. 主跑 7,200 命（两带）→ 5. `ds1030_judge.py` 判门（G1-A/G1-B/G1-P/G2-A/G2-B + 副臂记录）→ 6. 机制切片（含结构恒等检查）→ 7. docs/1031（全部数字 + 产物路径）→ 8. doccheck → 9. S1/S2/S3 → 10. 交接 `inbox/night_20261112/agentA3_handoff.md`（判决、两带数字、机制切片、消耗种子段、拟议状态文件行文本、遗留）。

## 11. 结果（执行后追加）

- **预注册 sha256（§0–§10 落盘即算，先于任何执行）**：`fde431e3d9443d2b17be117cda9d935b898257e086be101cc05cb16952fac862`（执行中本节以下内容只增，预注册原文与该哈希对应状态一字未改）。

