# docs/1023 — 结果与采纳记录：v0.15（v0.14 + `harvest_first=True`）第五带通过，采纳为主线推荐基线

- 日期：2026-11-12（本机时钟。预注册 docs/1022 落盘 2026-11-12 23:28:20（mtime）；smoke 23:33:38；C0 23:34:48；C2 23:36:21；第五带 23:36:52；判决 23:37:28；五带聚合 23:39:57；本文落盘 2026-11-12 23:4x（mtime 为准）。全部执行发生在 2026-11-12 内，无任何未来日期。）
- 线：算法穷举线（Agent A 采纳线，owner 2026-11-12 夜间授权「推进主线……自己去干，自己去决策」，见 docs/1022 §2）
- 预注册：docs/1022（判据一字未改，硬规则 4）
- **判决词：`adopted_v015_fifth_band`**（预注册 §6 预定义四判决词之一）

## 1. 判决

**四门全过：**

| 门 | 结果 | 产物 |
|---|---|---|
| smoke（纪律 4，新臂自带 smoke） | 56 命 × 11 字段与 docs/1019 存档逐位一致（mismatched=0）；v015 臂 blocks 总计 **1742** > 0（门确实接线）、v014 臂 blocks=0；headroom 违例 **0**；闭合检查全过 | `results/hf_adop1022_smoke.json`（r1 事故见 §6） |
| **C0a** v0.14 正式带和逐位 | **3.5625** = 57/16（`Fraction`），per-condition 存活数与存档逐一相等（mismatched=[]） | `results/hf_adop1022_c0.json` |
| **C0b** v0.11 锚点逐位 | **3.0125** = 241/80（`Fraction`），per-condition 与存档逐一相等 | 同上 |
| **C0c** pytest | exit 0（r1：改动前套件，`logs/hf_adop1022_pytest.txt`；r2：含新契约测试的最终套件 **737 项全过**（点阵计数），`logs/hf_adop1022_pytest_r2.txt`） | 两份日志 |
| **C1** 第五带 | Δ = **41/80 = +0.5125**（有理数）> 0 且 bootstrap 95% CI 下界 **5/16 = +0.3125** > 0 | `results/hf_adop1022_verdict_r1.json` |
| **C2** 默认值未动 | HEAD 与工作区 `__init__` 签名 **66 个既有参数默认值逐一未变**（changed=[]）；新增参数 9 个全为已登记轮次的默认关闭 flag，`harvest_first` 默认 **False** | `results/hf_adop1022_c2.json` + `results/hf_adop1022_c2_git_diff.txt` |
| **C3** 采纳形态 | 显式配置 + v0.11 锚点保留声明（本文 §5） | 本文 |

**v0.15 采纳为主线推荐基线。**

## 2. 第五独立确认带（offset +4100000，完全镜像 docs/1020 §3.2 布局）

装置：`scripts/hf_adop1022_run.py`（引擎逐行取自 docs/1020 已验证的 `hf_path_1020.py`，臂改为 v014/v015；原脚本一字未动）。**1440 命**（7 世界 × 80 + p_resource_layout 240，× 2 臂），确定性归约按 `(cond, seed, arm)` 排序，`Pool(3)`。

| 世界 | n | v0.14 | v0.15 | Δ（有理数） | 配对 up/down |
|---|---|---|---|---|---|
| clean | 80 | 74/80 (.9250) | 74/80 (.9250) | 0（0/80） | 3/3 |
| p_resource_layout | 240 | 101/240 (.4208) | 122/240 (.5083) | **+21/240 = +0.0875** | 36/15 |
| p_dynamics | 80 | 62/80 (.7750) | 63/80 (.7875) | +1/80 = +0.0125 | 7/6 |
| p_vision | 80 | 74/80 (.9250) | 77/80 (.9625) | +3/80 = +0.0375 | 3/0 |
| p_hazard | 80 | 27/80 (.3375) | 34/80 (.4250) | +7/80 = +0.0875 | 16/9 |
| **p_body** | 80 | **3/80 (.0375)** | **26/80 (.3250)** | **+23/80 = +0.2875** | **23/0** |
| p_scarcity | 80 | 0/80 | 0/80 | 0 | 0/0 |
| **带和** | | **821/240 = 3.4208** | **59/15 = 3.9333** | **41/80 = +0.5125** | |

- **本带无一世界回归**（五个非零 Δ 全为正；clean 与 p_scarcity 恰为 0）。
- 附加记录（非门）：p_body McNemar 精确两尾 p = **1/4194304 ≈ 0.0000002384**（up=23, down=0）；实现以 docs/1019 已存档 (up,down,p) 三组 (20,0)(24,1)(25,2) 离线自检通过（`mcnemar_selfcheck_pass=true`，只验公式、未重跑实验）。
- 逐命记账：cells/disc 闭合全部 1440 命成立，headroom 违例 0（`results/hf_adop1022_band_r1.json` 的 `closures`）。
- 消耗种子段（登记，`band_algorithm` 追加用）：**4100000–4100979 + 4150000–4150079**；实占（cond, seed 对，见产物 `seed_rows`）：clean 4100000–4100079、p_resource_layout **4100500–4100739（240）**、p_dynamics 4100600–4100679、p_vision 4100700–4100779、p_hazard 4100800–4100879、p_body 4100900–4100979、p_scarcity 4150000–4150079，各 ×2 臂。

**C1 门（docs/1022 §5 预写死）**：配对 bootstrap **B=10000、`random.Random(20261112)`、按条件独立重抽种子、臂配对保持**；百分位约定 `sorted[int(round(q·(B−1)))]`。95% CI = **[5/16, 43/60] = [+0.3125, +0.7167]**。门判（`Fraction`，判决只用有理数）：Δ=41/80 > 0 ✓ 且 CI 下界 5/16 > 0 ✓ ⇒ **C1 PASS**。浮点读数同值记录于产物（`delta=0.5125`、`ci95_low=0.3125`、`ci95_high=0.7166666666666667`）。
（参数差异披露：docs/1019 正文用 B=20000，本轮按协调者指定 B=10000，已在 docs/1022 §5 预注册时声明。）

## 3. 五带聚合（S1，纯描述性附录；不引入任何新阈值、不做事后合并检验——docs/1019 §3.4 教训，声明已写进产物 `declarations` 字段）

来源：`results/hf_adop1022_fiveband.json`（读五份既有带产物，未重算任何旧带）。

| 带 | v0.14 | v0.15 (=hf) | Δ | p_resource_layout n |
|---|---|---|---|---|
| 注册带（0） | 3.5625 | 3.8500 | +0.2875 | 80 |
| +3700000 | 3.2750 | 3.8625 | +0.5875 | 80 |
| +3800000 | 3.5125 | 3.9375 | +0.4250 | 80 |
| +3900000 | 3.4333 | 3.9792 | +0.5458 | 240 |
| **+4100000（本轮）** | **3.4208** | **3.9333** | **+0.5125**（精确 41/80） | 240 |

描述性读数（产物原值）：Δ 中位 **+0.5125**、极小 +0.2875、极大 +0.5875、极差 **0.3**、**符号一致 5/5 全正**；v0.15 绝对带和中位 **3.9333**、极差 3.8500–3.9792（0.1292）；v0.14 极差 3.2750–3.5625（0.2875）。**候选比基线跨带更稳，五带方向一致。**（注：+3900000/+4100000 两带 p_resource_layout 为 240 种子，带和精度口径与前带不同，产物已声明。）

## 4. C2 细节（硬规则 1）

`git show HEAD:scripts/curiosity_exploration.py` 与工作区版本的 `__init__` 签名逐参数 AST 比对（`scripts/hf_adop1022_c2.py`）：

- 既有参数 **66 个逐一列出、默认值全部未变**（产物 `common_params` 66 条，`changed=[]`）。
- 工作区新增参数 9 个（全为 docs/1011/1016/1017/1018/1021 已登记轮次的默认关闭 flag；默认值以产物 `added_params` 为准）：`marginal_frontier`(False)、`explore_reserve`(False)、`reserve_scale`(1.0，中性=不缩放)、`reserve_requires_chain`(False)、`harvest_first`(**False**)、`explore_first`(False)、`frontier_rho_field`(False)、`rho_field_fallback`("gf")、`frontier_rho_prior`("none")。`harvest_first` 默认 **False** ✓。（S5 自审计更正：本文首版把 `frontier_rho_prior` 误写为 False，产物实为字符串 "none"，已按产物改正。）
- 新增参数惰性的行为背书 = **C0b**：默认构造（v0.11）仍逐位复现 3.0125 ⇒ 任何改变默认行为的参数都会被它抓住。
- diff 全文存 `results/hf_adop1022_c2_git_diff.txt`（该文件自 docs/1018 起携有未提交改动，本轮未改它一行）。

## 5. 采纳记录（C3）

1. **v0.15 = `CuriosityAgent(cfg, plan=True, marginal_pricing=True, frontier_pick="cells", harvest_first=True)`** 立为**主线推荐基线（显式配置）**。五带和 3.8500 / 3.8625 / 3.9375 / 3.9792 / 3.9333，对 v0.14 五带差 +0.2875 / +0.5875 / +0.4250 / +0.5458 / +0.5125，五带全正；p_body 23/26/29/32/26 每 80（基线 3/3/6/2/3）。
2. **v0.11 锚点保留**：`CuriosityAgent(cfg, plan=True)` 默认构造 = **3.0125**，J0 锚点（docs/273）不动，本轮 C0b 逐位复验通过。
3. **v0.14 保留为上一代推荐基线记录**（3.5625，docs/1009）。
4. **`CuriosityAgent` 任何默认值一字未改**（C2），`src/` 未改，`results/` 只追加，未装依赖。
5. 授权链：owner 2026-11-12 夜间指示（「该理论研究出现了瓶颈，3etoken一晚上，必须花完……推进主线……自己去干，自己去决策」）⇒ 采纳决定由夜班代理按预注册结果自主作出；**协调者须把本条记入 owner 决定台账**（拟议条目见交接 `inbox/night_20261112/agentA_handoff.md`）。

## 6. 事故与自查披露（如实）

1. **smoke r1 覆盖事故（违反 results/ 只追加，自首）**：第一次 smoke 的**检查器**有键名 bug（存档侧做了 v015→harvest_first 映射、查找侧没做 ⇒ 28 行 v015 全部误报 missing_in_archive，pass=false），产出 `results/hf_adop1022_smoke.json` 后修复重跑时**同名覆盖**。处置：r1 以原 bug 逐字节重建为 `results/hf_adop1022_smoke_r1.json`（`scripts/_hf_adop1022_smoke_r1_rebuild.py`；引擎行确定性，两轮 56 命逐位相同），**引用一律用覆盖后的 r2**（同名的 `results/hf_adop1022_smoke.json`，检查器已修、pass=true）。两次 bug 均在比对层，引擎层 v014 臂在 r1 即已逐位命中存档（28/28 命 × 11 字段）。
2. **C2 脚本首跑失败（已修）**：Windows 下 `subprocess text=True` 以 GBK 解码 git 的 UTF-8 输出致读线程崩溃；改 `encoding="utf-8", errors="replace"` 后通过。属检查器问题，不影响任何测量。
3. **全零警觉核对（docs/848–850）**：本带 p_scarcity 两臂 0/80 为已知结构性地板（预算 −26.7，docs/1020 §5.2），clean Δ=0 与 up/down=3/3 为真实配对抵消（非仪表故障：两臂 blocks 1742 vs 0、逐命闭合通过）⇒ 无装置性全零。
4. pytest 汇总行未被日志捕获（仅点阵与 exit code）；门判以 `PYTEST_EXIT=0` 为准（r1、r2 两次）。

## 7. 契约测试（新增）

`tests/test_harvest_first_contract.py`（本轮新增，此前 tests/ 无 harvest_first 覆盖）：①`harvest_first`/`explore_first` 默认 False；②抽样命（p_body 900/901、p_resource_layout 500 × 3 配置）与 docs/1019 存档逐位一致（v0.14 / v0.15 / v0.11 三配置）；③60 步窗口内 v0.15 blocks>0 而 v0.14 blocks=0（门接线契约）。3 项全过；全量套件重跑 exit 0（§1 C0c r2）。

## 8. 复现命令（S3 摘要；完整手册见交接）

```bash
.venv/Scripts/python.exe scripts/hf_adop1022_run.py --smoke      # 56 命存档比对
.venv/Scripts/python.exe scripts/hf_adop1022_c0.py               # 锚点逐位
.venv/Scripts/python.exe scripts/hf_adop1022_c2.py               # 默认值审计
.venv/Scripts/python.exe scripts/hf_adop1022_run.py --offset 4100000   # 第五带 1440 命
.venv/Scripts/python.exe scripts/hf_adop1022_judge.py            # Fraction 门 + bootstrap
.venv/Scripts/python.exe scripts/hf_adop1022_fiveband.py         # 五带聚合（描述性）
.venv/Scripts/python.exe scripts/hf_adop1022_doccheck.py         # 本文数字核对
.venv/Scripts/python.exe -m pytest                               # 全量（exit 0）
```

期望读数：带和 v0.14=821/240、v0.15=59/15、Δ=41/80、CI=[5/16,43/60]、p_body 3→26/80、C0 两锚点 3.5625/3.0125 逐位。

## 9. 边界（不得过度声称）

- 本文采纳的是**显式配置基线**，不改任何默认值；`harvest_first=False` 仍是出厂行为。
- 五带聚合是描述性附录，**不构成新的统计检验**；单一世界层面 p_vision 三带符号不一致（docs/1019 D2）与 p_hazard `undecidable_per_world` 的登记读法不变。
- 宽松世界机制归因以 docs/1020 为准（救命 + 冗余探索旅行，世界特异）；本文不新增机制主张。
- W2 关闭（docs/1020 F4）、空间密度场关闭（docs/1021）不被本文重开。
