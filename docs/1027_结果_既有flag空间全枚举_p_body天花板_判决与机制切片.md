# docs/1027 — 结果：既有 flag 空间全枚举猎杀 p_body 天花板 ⇒ `survivor_confirmed_independent_band`（两个配置过独立带双门）

- 日期：2026-11-13 00:5x–01:0x（本机真实时刻；预注册 docs/1026 落盘 2026-11-13 00:07–00:1x，全部执行在其后。无未来日期。）
- 线：算法穷举线 · 枚举线（Agent A2）
- 预注册：docs/1026（判据一字未改，硬规则 4）
- **判决词：`survivor_confirmed_independent_band`**（docs/1026 §7 预定义四判决词之一）
- **产物前缀 `results/enum1026_*`、脚本前缀 `scripts/enum1026_*`；`results/` 只追加；`curiosity_exploration.py`/`src/`/既有脚本一字未改；未装依赖；`Pool(3)`，workers 合计 ≤6（另有 rhoprior1024 线并行）。**

## 0. 一句话判决

**256 臂 × 240 种子的 p_body 全枚举（Stage 1）找到 6 个幸存臂（3 个不同配置，全部为 `marginal_pricing=False` + `sweep_cutoff=0.95` + `deep_sweep=False`），其中 2 个不同配置在 7 世界 × 80 独立带（+4300000 剩余段）上同时过 G1（p_body 配对差 bootstrap CI 下界 > 0）与 G2（带和 ≥ v0.15 − 0.1000）⇒ `survivor_confirmed_independent_band`。** 按预注册与硬规则 1：这是**候选确立（单独立带）**，不是采纳；采纳等 owner。次级队列 S1 把方向②（p_body 末端预算耗尽）按硬规则 10 判 **`no_room_closed`**（三可评带 oracle − v0.15 全不达门）；S2 边际切片给出「flag 空间确实扫完了」的正面证据（含 plan 轴在 `harvest_first=True` 下全程无行为出口的恒等推广）。

## 1. 网格与装置（全部门在跑前落盘：docs/1026）

- 网格：`frontier_pick`（8 实现取值）× `marginal_pricing`（2）× `plan`（2）× `sweep_cutoff`（{0.95,0.85,0.75,0.65}，冻结）× `deep_sweep`（2）= **256 臂**，`harvest_first=True` 固定；参照臂 = v0.15 显式配置 `fpcells_mp1_pl1_sc95_ds0`。全表 `results/enum1026_grid.json`（256 条 kwargs，产物即台账）。
- 引擎逐行复制自 `scripts/hf_adop1022_run.py`（docs/1022 验证谱系），仅臂 kwargs 参数化 + `deep_sweep` 计数；原脚本一字未动。
- 种子：Stage 1 = p_body 注册带 900–979（复用，合法）+ 新带 **4300000–4300159**（160）= 240/臂；Stage 2 = clean 4300200–4300279 / p_resource_layout 4300300–4300379 / p_dynamics 4300400–4300479 / p_vision 4300500–4300579 / p_hazard 4300600–4300679 / p_body 4300700–4300779 / p_scarcity 4350000–4350079（各 80）。

## 2. 装置门（全部通过后才开新带）

| 门 | 结果 | 产物 |
|---|---|---|
| smoke（256 臂 × 2 注册种子 = 512 命，零新带） | closure_cells/closure_disc 全真、headroom 违例 **0**、参照臂 2 命 × 11 字段对 docs/1019 存档逐位（mismatched=0）、deep_sweep 接线：**128 个 ds=1 臂中 122 个**在 smoke 种子上出现 `deep_sweep_cnt>0` 或与自身 ds=0 孪生臂行为分流（≥1 即过门） | `results/enum1026_smoke.json` |
| C0a（参照臂注册带 80 种子 vs docs/1019 存档逐位） | **mismatched = 0，PASS** | `results/enum1026_c0.json` |
| C0b（参照臂 4100900–4100979 vs 今晚 docs/1022 存档 arm=v015 逐位） | **mismatched = 0，PASS** | 同上 |

## 3. Stage 1（256 臂 × 240 种子 = 61,440 命，968 s wall，Pool(3)）

产物：`results/enum1026_stage1.json`（per_life 61,440 行 + per_arm 256 臂）；门判 `results/enum1026_stage1_judgement.json`。

- 参照臂（v0.15）p_body 240 种子存活 **72/240 = 0.30**（注册带 80 子集 23/80，与 docs/1019 存档逐位一致即 C0a）。
- **幸存门（`Fraction(diff,240) >= Fraction(5,100)`，即配对差 ≥ 12 命）通过 6 臂 = 3 个不同配置**（plan 孪生臂逐位相同，见 §6）：

| 臂（配置） | diff | 配对 up/down | 存活 |
|---|---|---|---|
| `fpnearest_mp0_pl{0,1}_sc95_ds0` | **+18**（0.0750） | 32 升 / 14 降 | 90/240 |
| `fpfarthest_mp0_pl{0,1}_sc95_ds0` | **+14**（0.0583） | 30 升 / 16 降 | 86/240 |
| `fprate_mp0_pl{0,1}_sc95_ds0` | **+14**（0.0583） | 30 升 / 16 降 | 88/240 |

- 门下最近的非幸存臂：`fp{farthest,nearest,rate}_mp0_pl{0,1}_sc95_ds1` = +11（0.0458 < 0.05，有理数判不达）⇒ deep_sweep 有边际贡献但best组合仍差 1 命过门（§7 边际表）。
- `sweep_cutoff` 剂量读数（装置自证）：sc65 vs sc95 同臂 mean moves_explore 在臂间存在差异（`any_arm_differs=true`，产物 `sweep_cutoff_dose` 字段）。
- 多重比较诚实声明（docs/1026 §6.3）：Stage 1 是探索性 256 臂比较，幸存门通过本身不确立结论。

## 4. Stage 2（幸存者 6 臂 + 参照臂 × 7 世界 × 80 = 3,920 命，独立带 +4300000 剩余段）

产物：`results/enum1026_stage2.json`（per_life + per_arm_cond）；门判与判决 `results/enum1026_verdict.json`。

参照臂（v0.15）逐世界存活：clean 78、p_resource_layout 36、p_dynamics 64、p_vision 73、p_hazard 29、**p_body 19**、p_scarcity 0 ⇒ 带和 **299/80 = 3.7375**；G2 地板 = 299/80 − 1/10 = **291/80 = 3.6375**。

| 配置（plan 无关） | 逐世界 (clean/layout/dyn/vis/haz/body/sca) | 带和 | p_body 配对 (up/down) | G1 CI（B=10000, seed=20261112） | G1 | G2 |
|---|---|---|---|---|---|---|
| `mp0 + nearest + sc95 + ds0` | 78/44/65/75/30/**29**/0 | **321/80 = 4.0125** | 16 升 / 6 降（diff **1/8** = +0.125） | **[1/80, 19/80] = [0.0125, 0.2375]** | ✓ | ✓（4.0125 ≥ 3.6375） |
| `mp0 + rate + sc95 + ds0` | 79/41/69/76/28/**29**/0 | **161/40 = 4.025** | 17 升 / 7 降（diff **1/8**） | **[1/80, 19/80]** | ✓ | ✓（4.025 ≥ 3.6375） |
| `mp0 + farthest + sc95 + ds0` | 78/44/65/75/30/**25**/0 | 317/80 = 3.9625 | 13 升 / 7 降（diff 3/40 = +0.075） | [−3/80, 3/16] = [−0.0375, 0.1875] | ✗ | ✓ |

- **判决：`survivor_confirmed_independent_band`，confirmed = 4 臂（2 个不同配置：mp0+nearest 与 mp0+rate；各自 plan0/plan1 孪生逐位同流）。** farthest 止步 G1（CI 跨 0）。
- 附加记录（非门）：p_body McNemar 精确两尾 p：nearest **13757/262144 ≈ 0.0525**、rate **44737/699949 ≈ 0.0639**、farthest 34495/131072 ≈ 0.2632。nearest 与 rate 的 p_body diff 向量不同（16 升 6 降 vs 17 升 7 降）而 bootstrap CI 端点相同——离散 bootstrap 分布的巧合（两者均值均 10），已独立重算复核（§7 S3）。
- **逐世界读数诚实项**：confirmed 配置对 v0.15 在本带**无一处回归**（layout 36→44 与 41、vision 73→75 与 76、dynamics 64→65 与 69、hazard 29→30 与 28（rate 微降 −1）、clean 78→78 与 79、p_body 19→29、p_scarcity 0→0）。带和同时**高于** v0.15（+22/80 = +0.275 与 +23/80 = +0.2875）——即在 +4300000 带上，去边际定价不只在 p_body 反超，全局也不亏。
- nearest 与 rate 是真不同配置：560 命中 321 命行为流不同（`results/enum1026_stage2.json` 逐命比对）；surv 向量不同（321 vs 322）。

## 5. 判决的边界（不得过度声称，硬规则 1/3）

1. **单独立带**：Stage 2 只有一条新带。按预注册这是「独立带确认」，但对**采纳**而言本线惯例要求多带（docs/1018–1023 的 hf 走了四~五带）；两个 confirmed 配置的 p_body CI 下界只有 1/80（刚过 0），效应量点估计 +0.125 远小于 hf 当年的 +0.2875~+0.5875 全局效应。**建议（等 owner）：如要推候选，先跑第二、第三确认带**（可复用本装置，`--stage2` 换 offset 即可）。
2. **与 docs/1008 叙事的关系须再核**：docs/1008 在无 harvest_first 基线上测得 `marginal_pricing` 全局 +0.250；本轮在 `harvest_first=True` 下 mp0 不但在 p_body 反超（±符号翻转）、在本带全局也不亏。这要么是 hf 改变了边际定价的作用方向（省下的探索旅费已由 hf 收走，mp 的保守定价只剩坏处），要么是带抽样波动——**本枚举不能区分这两种解释**，多带复现是唯一出路。
3. 枚举口径（docs/1026 §2.2）：非网格旋钮（校准/记录半径族、旧线候选 tie_mode/frontier_gate、body_sensor、frontier_rho_prior 等）**不在本枚举内**，各有书面理由；「flag 空间扫完」以该分类表为口径。
4. 本轮零实现改动、零新 flag、默认值一字未改（C2 类审计不适用：`curiosity_exploration.py` 未被触碰，git 工作区与 docs/1022 C2 时一致）。

## 6. 机制切片（S2）：plan 轴恒等 + 单轴边际表

产物：`results/enum1026_plan_probe.json`、`results/enum1026_stage1_marginal.json`。

**(a) plan 轴在 `harvest_first=True` 下无行为出口（docs/1021 whether-通道恒等的全网格推广）。** census 探针证明 flag 确实到达代理（plan=True 写 `census plan_chain=159`/`plan_frontier` 从不出现，plan=False 两者都不写——代码路径真实分叉），但两plan值动作流逐位相同（2 种子探针 + **全网格 30,720 对 pl0/pl1 孪生命 (moves_total, death_step, surv) 零差异**）。机制：`take_chain = prefer_chain if not None else (chain_eff >= front_eff)`，而在 `harvest_first=True` 下（docs/1021 §whether 证明）链与前沿并存时前沿必被阻断或 `life_front=−1`，两规则在 p_body 每一步一致。**等效网格 = 128 个不同行为。**

**(b) 单轴边际（256 臂 diff 对参照臂的均值，240 种子/臂）**：

| 轴 | 取值 → mean diff（命） |
|---|---|
| frontier_pick | rate −6.375 / nearest −7.125 / rate_rt −7.3125 / farthest −8.75 / value −9.8125 / cells −12.625 / lanes_nearest −33.875 / lanes −45.25 |
| marginal_pricing | False −17.3281 / True −15.4531（符号由交互主导，见 (c)） |
| plan | False = True = **−16.3906（精确 0 差，恒等）** |
| sweep_cutoff | 0.95 −4.9062 / 0.85 −13.0625 / 0.75 −21.7188 / 0.65 −25.875（更早停扫更伤 p_body） |
| deep_sweep | True −9.625 / False −23.1562（**平均 +13.5312 命**，但 best 组合仍差 1 命过门） |

**(c) 交互读数（描述性，产物 `axis_pair_top`）**：最强单元 = (frontier_pick=rate, sweep_cutoff=0.95) cell mean +9.5；幸存配置全部落在 (mp0, sc95) 单元——**「最早停扫」在贵身体上是坏旋钮，「最便宜前沿选择」只有配 mp0 才翻正**。deep_sweep 与 best 前沿选择呈轻度互斥（ds1 best +11 vs ds0 best +18）。

## 7. 次级队列

### S1 方向②「有空间」离线核查 ⇒ **`no_room_closed`**（零算力收口）

产物：`results/enum1026_s1_headroom.json`（判据事前写死于 docs/1026 §10；硬规则 10：oracle − dflt ≥ 5pp 且 CI 下界 > 0）。p_body 上 oracle − v0.15 配对（v0.15 代理臂 = docs/1019 存档 harvest_first 臂，同显式配置）：

| 带 | oracle | v0.15 | diff | CI [low, high] | room? |
|---|---|---|---|---|---|
| 0（注册） | 25/80 | 23/80 | **1/40 = 0.025** | [−1/10, 11/80] = [−0.1, 0.1375] | ✗ |
| +3700000 | 19/80 | 26/80 | **−7/80 = −0.0875** | [−1/5, 1/40] = [−0.2, 0.025] | ✗ |
| +3800000 | 24/80 | 29/80 | **−1/16 = −0.0625** | [−1/5, 3/40] = [−0.2, 0.075] | ✗ |
| +3900000 / +4100000 | — | 32/80 / 26/80 | oracle per-life 未存档（`oracle_per_life_not_archived`） | — | 不可评 |

三可评带全部不达门（2/3 带 v0.15 反而严格高于 oracle）⇒ 按预注册读法方向②记 **`no_room_closed`**：p_body「末端预算耗尽」作为独立杠杆在 oracle−dflt 口径下**无空间**（v0.15 已吃满该口径的 oracle 空间并反超）。注意口径：这只是「短视 oracle 上界」的空间，不是可行性硬上界（docs/1012 §3.3 的 fullinfo 0.40–0.46 残差不受此判决影响）。

### S2 机制切片：完成（§6）。

### S3 自审计（当场抓到并披露的三件）

1. **marginal 解析 bug（当场修；r1 重建留痕，比照 docs/1023 §6.1 先例）**：首轮 `enum1026_judge.py --marginal` 用下划线切段解析臂名，`rate_rt` 含下划线导致其轴标签错位（sweep_cutoff 出现假值 0.0/0.01）。幸存门/Stage 2 门不经过该解析（按臂名直读），**不受影响**。修复为正则解析后重跑，覆盖了 `enum1026_stage1_marginal.json` 与 `enum1026_stage1_judgement.json`（同名覆盖，违反只追加，自首）：judgement 的两版内容**逐字节相同**（其计算不经过被修的解析函数，无信息损失）；marginal 的 buggy 首版已按原 bug **逐字节重建**为 `results/enum1026_stage1_marginal_r1.json`（`scripts/_enum1026_marginal_r1_rebuild.py`），**引用一律用修复后的正典文件**（现另含 `deep_sweep_mean_delta` 派生字段）。
2. **nearest 与 rate 的 bootstrap CI 端点相同** [1/80, 19/80] 触发自查：独立重算两臂 bootstrap，确认是离散分布巧合（两组配对差均值同 10、multiset 不同 16 升 6 降 vs 17 升 7 降），非代码复用 bug。
3. **plan 轴零差异触发「全零警觉」**：先查装置（census 探针证明 flag 到达代理、代码路径分叉），再下结论（docs/1021 恒等的推广，非仪表故障）。见 §6(a)。

## 8. 复现命令

```bash
.venv/Scripts/python.exe scripts/enum1026_grid.py          # 256 臂清单
.venv/Scripts/python.exe scripts/enum1026_run.py --smoke   # 512 命装置门
.venv/Scripts/python.exe scripts/enum1026_run.py --c0      # 160 命锚点逐位
.venv/Scripts/python.exe scripts/enum1026_run.py --stage1  # 61,440 命
.venv/Scripts/python.exe scripts/enum1026_judge.py --stage1    # 幸存门
.venv/Scripts/python.exe scripts/enum1026_run.py --stage2 --survivors <名单>  # 3,920 命
.venv/Scripts/python.exe scripts/enum1026_judge.py --stage2    # G1/G2 + 判决
.venv/Scripts/python.exe scripts/enum1026_judge.py --marginal  # S2 边际
.venv/Scripts/python.exe scripts/enum1026_plan_probe.py        # plan 恒等探针
.venv/Scripts/python.exe scripts/enum1026_s1_headroom.py       # S1 方向②
.venv/Scripts/python.exe scripts/enum1026_doccheck.py          # 本文数字核对
```

## 9. 产物与脚本清单

- 脚本（全部新建）：`scripts/enum1026_grid.py`、`enum1026_run.py`（引擎复制自 `hf_adop1022_run.py`）、`enum1026_judge.py`、`enum1026_plan_probe.py`、`enum1026_s1_headroom.py`、`enum1026_doccheck.py`。既有脚本零改动。
- 产物（全部新建，只追加）：`results/enum1026_grid.json`、`enum1026_smoke.json`、`enum1026_c0.json`、`enum1026_stage1.json`（61,440 命，31 MB）、`enum1026_stage1_judgement.json`、`enum1026_stage1_marginal.json`、`enum1026_stage2.json`（3,920 命）、`enum1026_verdict.json`、`enum1026_plan_probe.json`、`enum1026_s1_headroom.json`。
- 消耗种子段（登记用）：**Stage 1** p_body 4300000–4300159（160 种子 × 256 臂）；**Stage 2** clean 4300200–4300279、p_resource_layout 4300300–4300379、p_dynamics 4300400–4300479、p_vision 4300500–4300579、p_hazard 4300600–4300679、p_body 4300700–4300779、p_scarcity 4350000–4350079（各 80 × 7 臂）。注册带 p_body 900–979 复用（合法）。精确 (cond, seed, arm) 台账在各产物 per_life。**+4300000 带段内已消耗 = 4300000–4300159 + 4300200–4300779 + 4350000–4350079；段内剩余空窗 = 4300160–4300199 + 4300780–4300979**；4400000 归 S2 线预留，避开。

## 10. 遗留与下一步（等 owner）

1. 两个 confirmed 配置是否加跑第二/第三确认带（装置现成，~1 min/带）。
2. mp×hf 符号翻转的机制归因（属新 measurement 预注册，须先立判据）。
3. docs/1026 §2.2 F 类旋钮（tie_mode/frontier_gate/commit_steps 等旧线候选）若要补扫须新预注册。
4. `docs/INDEX.md` 未刷新（同 docs/1023 S4 备忘，等协调者统一跑 `gen_docs_index.py`）。
