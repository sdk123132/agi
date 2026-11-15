# docs/1026 — 预注册：既有 flag 空间全枚举，猎杀 p_body 存活天花板（Stage 1 粗筛 + Stage 2 独立带确认）

- 日期：2026-11-13 00:1x（本机真实时刻；预注册落盘于跨午夜后的 2026-11-13 凌晨。上游 docs/1022/1023 落盘于 2026-11-12 23:2x–23:4x。全文禁止未来日期，硬规则 7。）
- 线：算法穷举线 · 枚举线（Agent A2；夜班 2026-11-12 → 11-13，收工 06:30）
- 授权：owner 决定台账 D-2026-11-12-03（夜班自主决策授权）+ 追加烧法指令「烧 token 的作用是用算力强行破解没做到的难题或指标」。
- 性质：**探索性枚举预注册**。不新增 flag、不改 `CuriosityAgent` 任何默认值、不改 `src/`、不改任何既有脚本（`scripts/hf_adop1022_run.py` 等一字不动，只复制成新脚本再改）。
- 结果写 **docs/1027**（执行后落盘）；本文判据落盘后一字不改（硬规则 4）。
- 落盘前已验 `docs/1026_*`、`docs/1027_*`、`results/enum1026_*`、`scripts/enum1026_*` 均不存在（ls 为空）；+4300000/+4350000 段在 `results/` 无任何带产物（grep 无命中）。

## 0. 一句话

目标指标 = **p_body 存活天花板**：v0.14 3/80（3.75%）→ v0.15 23–32/80（29–40%，五带），oracle 25/19/24/80，全信息 37/30/33/80（docs/1012：信息—能量绑定，规划器路线已证据关闭）。本枚举把 **`CuriosityAgent` 构造器既有布尔/枚举旋钮**的笛卡尔积（`harvest_first=True` 固定，v0.15 为参照臂）在 **p_body 单世界 240 种子**上做 Stage 1 粗筛，幸存者进 **7 世界 × 80 独立带** Stage 2 确认。判决词四选一（§7）。这是纯算力强攻：除 `sweep_cutoff` 离散集外全部旋钮零拟合。

## 1. 动机

- v0.15 = `CuriosityAgent(plan=True, marginal_pricing=True, frontier_pick="cells", harvest_first=True)` 已采纳为主线推荐基线（docs/1023，五带 3.8500/3.8625/3.9375/3.9792/3.9333，p_body 23/26/29/32/26 每 80）。
- p_body 仍是七世界最大缺口：到 fullinfo 的信息缺口注册带 +0.1750（另两带 CI 跨 0，docs/1019 D3）；oracle 25/19/24/80 显示头上仍有空间，但 fullinfo 37/30/33/80 表明免费全信息也只到 ~0.40–0.46（可行性残差，docs/1012 §3）。
- docs/1012 关闭了规划器路线（plan_gap 处处 ≤0）；docs/1011/1021 关闭了「探索更便宜」「往哪探索·密度场」；docs/1018–1023 把「要不要探索」的零参数极限（harvest_first）做成了基线。**尚未做过的事**：把既有 flag 空间作为一个整体做组合枚举，检验 v0.15 是否已是该空间内 p_body 的最优配置。答案无论正负都收口一个战略问题（若有幸存者：新候选；若无：v0.15 是既有 flag 空间的 p_body 局部最优，天花板突破须新机制）。

## 2. 枚举轴构造规则（落盘后冻结）

轴来源 = `scripts/curiosity_exploration.py` `CuriosityAgent.__init__` 签名（工作区 HEAD+未提交 flag 版，即 docs/1022 C2 审过的 66+9 参数版）的**全部参数**，逐一分类。`config`/`carry` 两位置参数不属旋钮。

### 2.1 入网格（5 轴，4 变 1 定；网格 = 笛卡尔积 8×2×2×4×2 = **256 臂**）

| 轴 | 取值 | 依据 |
|---|---|---|
| `frontier_pick` | value, nearest, farthest, cells, lanes, lanes_nearest, rate, rate_rt（全部 8 个实现取值） | 任务强制包含。docs/1021 §1 只读核实：实现取值全集共 8 个命名值 + `else` 兜底分支（`_best = max(_cands, key=c[3])`）+ `field_cells`/`field_cells_mirror`（docs/1021 已关闭臂）；`else` 不是命名取值、`field_*` 属已关闭路线，均不入。 |
| `marginal_pricing` | True, False | 任务强制包含。 |
| `plan` | True, False | 任务强制包含。docs/1008 先例 `plan_off` 臂。`plan=False` 直传构造器（模块级 `_PLAN` 只服务 CLI `make_agent`，与直传 kwargs 无关）。 |
| `sweep_cutoff` | 0.95, 0.85, 0.75, 0.65（离散集合，落盘冻结，不许改） | 任务强制包含。0.95 = v0.11/v0.15 默认（docs/103）；更低 = 更早停止探索。 |
| `deep_sweep` | True, False | 唯一追加轴。理由：①docs/394 登记的候选机制（兜底 rest 分支的 8 向定价扫描）；②docs/395/399 有**正描述性证据**（+3.0pp、9/9 块同号；匹配安慰剂判别 T−M=+0.0148 CI[+0.0042,+0.0253] ⇒ 增益一半来自「朝信息最深处走」的方向性，不是单纯「在兜底点动」）；③从未被判负（G2 是装置门未过，判「仅描述性」，路线未关闭）；④从未在当前 7 条件族、p_body 或 harvest_first 组合下测过；⑤默认 `deep_sweep_mode="priced"` 零拟合常数（random/matched_random/observed 是 docs/396/398/419 的安慰剂/判别模式，非候选，固定不动）。 |
| `harvest_first` | **True（固定）** | 任务强制：v0.15 已采纳（docs/1023）。 |

- **参照臂** = `frontier_pick="cells", marginal_pricing=True, plan=True, sweep_cutoff=0.95, deep_sweep=False, harvest_first=True` = v0.15 显式配置，网格内编号 `fp_cells_mp1_pl1_sc95_ds0`。
- 臂命名规则：`fp{pick}_mp{0|1}_pl{0|1}_sc{95|85|75|65}_ds{0|1}`；完整 256 臂清单由 `scripts/enum1026_grid.py` 程序生成落盘 `results/enum1026_grid.json`（含每臂完整 kwargs dict，产物即台账）；本节轴表 + 笛卡尔积规则唯一确定该清单。
- 其余固定不变：`harvest_first=True`、`deep_sweep_mode="priced"`、一切未列参数取构造器默认值。**不新增任何 flag、不改任何默认值。**

### 2.2 排除表（其余全部参数，逐一给理由）

**A. 已关闭/已否证路线（重跑=违禁或重复已测负结果，不得重跑）**

| 参数 | 理由 |
|---|---|
| `frontier_rho_field`, `rho_field_fallback` | docs/1021 七世界两带关闭（action_refuted），任务强制排除，重跑=违禁。 |
| `explore_first` | docs/1018 反向臂 p_body 0/80 两带、带和塌到 1.2000/1.1125；任务指定只可作已知负对照臂按需收录，不入网格。 |
| `marginal_frontier` | docs/1011 两带否证（−0.1375/−0.2500，p_body 两带均 0）；构造器注释自录该判决。 |
| `room_walk` | docs/1015 §6.6：room_walk 早已否证（104/452/1008），不得重跑。 |
| `explore_reserve` | docs/1016 否证（self_fulfilling_infeasibility，80 命全同、带和 2.5625/2.4375、p_body 0/80）。 |
| `rest_floor` | docs/1008 §3 已枚举：1/80、平均寿命 146.7（baseline 216.5）；机制封闭——p_body `rest_gain=0` ⇒ rest 纯亏，不可能翻正。 |
| `oracle_depart` | docs/457 预注册结果：显著更差（存活 0.341 vs 基线 0.446，15 块、覆盖率 0.574 装置门过）⇒ 已测负结果。 |
| `stuck_escape`（连 `escape_k`） | docs/392 结果：卡住逃逸有害 ⇒ 已测负结果。 |

**B. 无独立决策出口（代码可证 no-op 或寄生于已否证宿主）**

| 参数 | 理由 |
|---|---|
| `reserve_requires_chain` | 唯一消费点在 `explore_reserve` 分支内（curiosity_exploration.py `if self.explore_reserve and ... or not self.reserve_requires_chain`）；`explore_reserve=False` 时恒不执行 ⇒ 可证 no-op，宿主已否证（docs/1016）。 |

**C. 在线估计/拟合协议或需配套拟合常数（违反本轮零拟合前提）**

| 参数 | 理由 |
|---|---|
| `estimate_costs` | docs/117/122：启用即用自估常数替代 config 真值定价 = 在线拟合。 |
| `self_calibrate`, `probe_deplete`, `probe_all`, `probe_step`, `reach_mode` | docs/126–128 族：reach 自校准探测协议 = 在线估计体常数。 |
| `cal_stride`, `stride_prior` | docs/130：stride 在线自校准（起点即先验常数）。 |
| `cal_sense`, `sense_prior`, `sense_mode`, `sense_freeze` | docs/135+：sensor 半径在线估计族。 |
| `body_sensor` | docs/135： planning 侧相信的感知半径覆盖 = 等价改 sensor 语义的任务参数（任务强制排除类）+ 需先验常数。 |
| `frontier_value_v2` | docs/528：用在线测得的 gain-EMA × sweep-hit-EMA 替换定价公式 = 在线估计器（`_meal_gain_ema`/`_sweep_hit_ema` 机制）。 |
| `frontier_value_w` | docs/535：**拟合**权重向量。 |
| `meal_prior`, `cost_prior`, `theta`, `rho_prior_counts`, `couple_bonus`, `rho_bonus` | 全部是显式先验/拟合常数入口（docs/104–136、567；rho_bonus 拆分臂系 docs/567-568 已否证同形病理）。 |
| `mark_mode`, `mark_floor`, `mark_cap_prior`, `mark_density_gate`, `mark_gate_rho`, `mark_gate_min_cells`, `mark_ratio`, `mark_ratio_dense`, `mark_ratio_sparse`, `mark_ratio_split`, `mark_extra_near`, `plan_min_lo`, `plan_gate`, `plan_full_lo`, `stride_free_lo`, `reach_free_lo`, `gate_after_frac`, `life_horizon` | docs/136–162 记录半径/体常数推断机制族：启用需阈值/先验常数配套（mark_floor、plan_gate、mark_ratio、life_horizon 等），属在线推断协议 + 数值轴，违反零拟合前提；该族从未以零参数形式在当前 7 条件族登记过。 |

**D. 纯仪表（无决策效应，代码注释自证）**

| 参数 | 理由 |
|---|---|
| `gate_trace` | 构造器注释：「It never changes」决策，只 append `self.gate_trace`（curiosity_exploration.py docs/1021 记录段）。 |

**E. 并行线正在跑的空间（避撞）**

| 参数 | 理由 |
|---|---|
| `frontier_rho_prior` | docs/1024（rhoprior 线）预注册的候选轴，另一代理正在 +4200000 带上跑；本轮排除避免重复与撞线。 |

**F. 旧线候选枚举/数值轴，无 p_body 直指正证据、未入任务强制清单**

| 参数 | 理由 |
|---|---|
| `tie_mode`（docs/553 近等带 tie-break）, `frontier_gate`（docs/573 规则语言，需 `gate_theta` 配套）, `commit_steps`, `pick_margin`, `price_scale`, `frontier_horizon_mult`, `entity_rem_buckets`, `miss_cooldown`, `deep_sweep_h`, `deep_sweep_mode`（固定 "priced"） | docs/5xx–6xx 旧线候选或数值轴：或需配套常数、或为连续数值轴（枚举无自然有限取值集）、或无任何在当前 7 条件族的正证据。如实声明：**它们不在本轮网格内**；「flag 空间扫完」的主张以 §2.1+§2.2 分类表为口径，不夸大到「每个布尔都入过网格」。若 owner 要补扫，须新预注册。 |

## 3. 种子与带（事前写死）

### Stage 1（p_body 单世界粗筛，240 种子/臂 × 256 臂 = 61,440 命）

| 段 | 种子 | n | 性质 |
|---|---|---|---|
| p_body 注册带 | **900–979** | 80 | 复用（注册带复用合法，docs/1008 先例）；同时是 C0 比对集 |
| p_body 加宽 | **4300000–4300159** | 160 | 新占（本线带 offset +4300000） |

- 并行带核实：+4100000 已被 docs/1022/1023 消耗；+4200000 已被 docs/1024（rhoprior 线）登记占用；4400000 附近归 S2 线，本轮不碰。+4300000 段（4300000–4300979 + 4350000–4350079）落盘前核实为空窗（`results/` grep 无命中、auto-state 无登记）。
- 分批跑允许（纪律：并行行按 `(cond, seed, arm)` 排序后累加，硬规则 5）。`Pool(3)`（另有 rhoprior 线代理在跑，workers 合计 ≤6）。

### Stage 2（仅幸存者：7 世界 × 80 独立带，幸存臂 + v0.15 参照臂两臂配对）

| 条件 | 种子（+4300000 带剩余段） |
|---|---|
| clean | 4300200–4300279 |
| p_resource_layout | 4300300–4300379 |
| p_dynamics | 4300400–4300479 |
| p_vision | 4300500–4300579 |
| p_hazard | 4300600–4300679 |
| p_body | 4300700–4300779 |
| p_scarcity | 4350000–4350079 |

- 每幸存臂 560 命 + 参照臂 560 命（参照臂只跑一次，与全部幸存臂共享）。
- raw seed 重叠声明：各条件种子段互不重叠；`perturbed_world(cond, seed)` 以 (cond, seed) 双键生成世界，与 Stage 1 的 p_body 4300000–4300159 也不构成同一世界（不同 cond 或不同 seed）。精确 (cond, seed, arm) 台账进产物 `seed_rows`（docs/863/867 教训）。
- p_scarcity 基址 50000 平移惯例（docs/1012/1020/1022 同口径）⇒ 4350000–4350079。

## 4. 装置

- **引擎复用，不重造**：`scripts/enum1026_run.py` 引擎逐行取自 `scripts/hf_adop1022_run.py`（docs/1022 已验证、F0b 同源、smoke 逐位命中 docs/1019 存档），最小改：臂 kwargs 由 `enum1026_grid.py` 生成、加 `deep_sweep` 计数字段（`census["deep_sweep"]`）。**原脚本一字不动。**
- 逐命字段（与 hf_adop1022_run.py 相同的 11 字段 + deep_sweep 计数）：surv / death_step / end_energy / moves_total / moves_harvest / moves_explore / bites / gained / coverage_end / discovered / blocks / deep_sweep_cnt；另记 closure_cells / closure_disc / headroom_violation。
- 归约：并行行按 `(cond, seed, arm)` 排序后累加（硬规则 5）。
- **smoke（先于任何新带消耗）**：256 臂 × 注册带前 2 种子（p_body 900, 901）= 512 命，零新带消耗。门：(i) 全部臂无异常、closure_cells/closure_disc 全真、headroom_violation=0；(ii) 参照臂 2 命 × 11 字段与 docs/1019 存档 `harvest_first_confirm_off0.json` p_body harvest_first 行逐位一致；(iii) **deep_sweep 接线门**（docs/1021 教训④）：`ds=1` 臂中至少一命 `deep_sweep_cnt>0` 且其 `blocks`/存活流不与自身 `ds=0` 对应臂逐位全同的臂数 > 0（若 512 命内无任何剂量读数，先查装置再开新带）。smoke 不过 ⇒ 判 `apparatus_not_ready`，停手。
- 接线证据分工（docs/1021 教训④⑤，装置与结果分开写）：mandated 四轴的接线由既往轮次契约背书（plan/marginal_pricing=docs/1008 plan_off/marginal 臂存档、frontier_pick 八值=docs/1014/1021 存档、sweep_cutoff=docs/103 登记）；`deep_sweep` 由本轮 smoke census 门验证；`sweep_cutoff` 的剂量在 240 种子尺度以 `sc=0.65 vs sc=0.95` 同臂 mean moves_explore 差异读数验证（judge 阶段记录，非门）。
- 产物命名：`results/enum1026_*.json`；`results/` 只追加；重跑一律新文件名。

## 5. C0（装置门，先于 Stage 1）

- **C0a**：参照臂（v0.15 配置）在 p_body 注册带 80 种子（900–979）上与 docs/1019 存档 `results/harvest_first_confirm_off0.json`（arm=`harvest_first`, cond=`p_body`）的 11 字段逐命逐位一致（float 容差 1e-12，int 严格相等）。mismatched 必须 = 0。
- **C0b**：参照臂配置在今晚存档带 `results/hf_adop1022_band_r1.json` 的 p_body 种子（4100900–4100979，arm=`v015`）上重跑 80 命逐位一致。mismatched = 0。
- 任一不过 ⇒ 判 `apparatus_not_ready`，停手写诊断，不许硬跑。

## 6. 门（事前写死；阈值门一律 `fractions.Fraction` 判，同时记录浮点读数，判决只用有理数）

### 6.1 Stage 1 幸存门（256 臂逐臂判）

- 配对（同 240 种子）：`diff = surv_arm − surv_ref`（ref = 参照臂同 240 种子）。
- **幸存 ⇔ `Fraction(diff, 240) >= Fraction(5, 100)`**（等价 diff ≥ 12/240；240×1/20=12 整除，无舍入歧义）。
- 每臂同时记录浮点读数 `diff/240` 与有理读数。

### 6.2 Stage 2 确认门（仅幸存者，两门同时过才算确立）

- **G1（p_body 配对差）**：幸存臂 vs v0.15 参照臂在 p_body 4300700–4300779 的 80 种子配对差，配对 bootstrap 95% CI 下界 **> 0**。bootstrap 惯例 = docs/1022 §5 同款：**B=10000、`random.Random(20261112)`、按种子配对重抽、百分位 `sorted[int(round(q*(B-1)))]`（0-based）**；每次重抽的差为有理数（计数/80），端点用 `Fraction` 判与记录。
- **G2（无全局回归）**：幸存臂 7 世界带和（Σ_c surv_c/80，有理数）**≥** 参照臂同带带和 − `Fraction(1, 10)`（即不低于 v0.15 − 0.1000）。参照臂带和由本轮 Stage 2 参照臂行直接算出。
- 附加记录（非门）：p_body McNemar 精确两尾 p（docs/1019/1023 同公式）；逐世界配对 up/down；全部 7 世界逐世界差。
- p_scarcity 结构性地板（两臂恒 0）只报不计门分异；clean Δ=0 属真实配对抵消（docs/1023 §6.3 口径）。

### 6.3 多重比较诚实声明（预注册，防事后洗白）

- Stage 1 是**探索性**多重比较（256 臂同时与参照臂比，无校正）：**幸存门通过本身不确立任何结论**。
- 一切「超过 hf」的主张只能由 Stage 2 独立带（+4300000 新种子段、7 世界）的 G1∧G2 确立（硬规则 3：单带不算结论）。判决词按此措辞。

## 7. 判决词（预先定义，不许事后新造）

| 条件 | 判决词 |
|---|---|
| C0/smoke 任一不过 | `apparatus_not_ready`（停手写诊断，不消耗新带） |
| 256 臂无一过幸存门 | `enumeration_no_survivor`（诚实负结果：既有 flag 空间（§2 口径）内天花板未破，v0.15 为该空间 p_body 最优配置的证据） |
| ≥1 幸存者过 Stage 1 但 G1 或 G2 不过 | `survivor_failed_confirmation` |
| ≥1 幸存者过 G1 ∧ G2 | `survivor_confirmed_independent_band`（仍不自动采纳，硬规则 1，等 owner） |

## 8. 可行性三件套（硬规则 2）

- **效应量与分辨率**：参照系效应 = hf 对 v0.14 在 p_body 是 +20~+29/80（docs/1018–1023 五带）。幸存门定在 5/100（240 种子上 12 命）远小于该效应量，分辨率充足：240 种子下 12+ 命的配对差对 5pp 门有充足功效；Stage 2 用 80 种子 × 配对 bootstrap（docs/1019 实测 80 种子配对 CI 宽 ~0.3 量级，对 p_body 大效应可判）。已知风险如实声明：**Stage 2 若幸存者效应只有 5–10pp 量级，80 种子 CI 可能跨 0** ⇒ 该情形如实报 `survivor_failed_confirmation`，不放宽。
- **地板效应**：p_body 已非地板（hf 23–32/80，v0.14 2–6/80）；oracle 25/19/24/80 与 fullinfo 37/30/33/80 显示头顶仍有空间但受可行性残差封顶（docs/1012）。p_scarcity 0/80 是结构性地板，不参与判决（只报）。
- **先验与真值距离**：**零新拟合参数**——枚举的全部轴取值都是既有 flag 的离散取值或名义常数；无任何新估计量、无新常数。先验 = docs/1008（marginal/cells 各自贡献）+ docs/1018（hf 主效应）+ docs/395/399（deep_sweep 正描述性证据）；真值 = 本轮将测的 p_body 配对差。

## 9. 纪律与边界

1. 本文落盘后才许跑 smoke/C0/Stage 1（硬规则 2）。
2. 阈值门全部 `Fraction`，同时记录浮点与有理读数（docs/1021 教训③）。
3. `results/` 只追加；不改 `curiosity_exploration.py`/`src/`/任何既有脚本一行；不装依赖；GPU 不需要；本机 `Pool(3)`，AC922 不调用，workers 合计 ≤6。
4. 每个 docs/1027 数字由脚本产出并注明产物路径；落盘后配 `scripts/enum1026_doccheck.py` 程序核对全部小数。禁止心算。
5. 本轮不改任何默认值、不新增 flag ⇒ 原则上无需新契约测试（无实现改动）；若执行中发现需要，先在 docs/1027 声明再补。
6. 全零警觉（docs/848–850）：任何整排 0.0000 先查装置。
7. Stage 1 若因算力/时间不足不能一次跑完 256 臂，允许按臂分批落盘（`results/enum1026_stage1_part*.json`），但**不得**中途改门或砍轴；收工（06:30）前跑不完的部分如实报告为未完成，不补判决。
8. 不得重跑：docs/1019/1020/1021/1022 的确认/归因/关闭、恒等安慰剂；本枚举与它们共享的只有存档读取与锚点复验（C0）。
9. 判决词 `survivor_confirmed_independent_band` **不构成采纳**：候选是否进基线由 owner 拍板（硬规则 1）。

## 10. 次级队列（主轮完成后继续，收工 06:30 前）

- **S1 方向②「有空间」离线核查**（硬规则 10 前置，纯离线零新世界）：读今晚五带存档 `results/hf_adop1022_band_r1.json`（+4100000）+ `results/hf1020_path_r2_off{0,3900000}.json`（docs/1020）+ `results/harvest_first_confirm_off{0,3700000,3800000}.json`（docs/1019）的 per-life 数据，算 p_body 上 **oracle − v0.15** 的逐带配对差与配对 bootstrap 95% CI 下界（同 §6.2 惯例）。**存档现实**：oracle 臂只在 off0/off3700000/off3800000 三份存档有 per-life 数据（off3900000/off4100000 无 oracle 臂）⇒ 五带中三带可评；**判读规则（事前写死）**：三可评带**全部**不满足「差 ≥ 5pp 且 CI 下界 > 0」⇒ 方向②记 `no_room_closed`（硬规则 10 口径：oracle − dflt 不达门）；任一可评带满足 ⇒ 方向② `room_open_but_undercovered`（如实报可评带数，不宣称五带成立）。两缺档带在 docs/1027 声明 `oracle_per_life_not_archived`。
- **S2 枚举机制切片**：对 Stage 1 的 p_body 存活做单轴边际表（每轴逐取值聚合 256 臂 × 240 命，含 plan/mp/fp/sc/ds 各自边际与两两最强交互读数），写进 docs/1027 附录——即使无幸存者，该表也是「flag 空间确实扫完了」的正面证据。
- **S3 自审计轮**：逐节对产物、查引用，错配当场修并披露。

## 11. 执行清单（预注册落盘后按序）

1. `scripts/enum1026_grid.py` 生成 256 臂清单 → `results/enum1026_grid.json`
2. smoke（512 命，零新带）→ 3. C0a + C0b（160 命，注册带复用+今晚带复用）→ 4. Stage 1（61,440 命，+4300000 p_body 加宽段 160 新种子）→ 5. 幸存门（Fraction）→ 6. Stage 2（幸存者 7 世界 +4300000 剩余段）→ 7. G1/G2 判门 → 8. docs/1027（全部数字 + 产物路径）→ 9. doccheck → 10. S1 → 11. S2 → 12. S3 → 13. 交接 `inbox/night_20261112/agentA2_handoff.md`（判决、网格表摘要、幸存者名单或无、消耗种子段、拟议状态文件行更新文本、遗留）。
