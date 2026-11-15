# 1009 — 预注册：采纳 marginal_cells 为 v0.14 主线基线（显式配置，不改默认）

日期：2026-11-12（本机时钟）
线：算法穷举线
授权：owner 2026-11-12「够用就推主线」（口头批准采纳 docs/1008 的正结果为主线基线）
取号：1009（落盘前验唯一；1007=审计线预注册，1008=本线 docs/1008 结果）
状态：**已完成，三判据全过**。v0.14 采纳为主线推荐基线（带和 3.5625，5/7 严格胜 oracle、p_scarcity 平、p_body 负）；v0.11 保留为 J0 锚点默认（3.0125）；未改 src/默认值/信任根。

---

## 1. 采纳对象与版本命名

**v0.14 = `CuriosityAgent(cfg, plan=True, marginal_pricing=True, frontier_pick="cells")`**（sweep_cutoff 取默认 0.95）。

- 版本号 **0.14**：0.12 已被 `scripts/v012_room_walk.py` 占用、0.13 被 `v013_marginal.py`/`v013_robustness.py` 占用 ⇒ 顺延 0.14。
- **不修改 CuriosityAgent 的默认值与 version 属性**（仍 0.11）。原因见 §2。v0.14 是一个**显式配置基线**，由 `scripts/v014_formal.py` + 登记产物 + auto-state 指定确立，与 v0.11 由 `v011_formal.py` 确立同构。

## 2. 为什么不动默认值（关键约束）

`scripts/j0_anchor_mainline.py:35`（docs/273 注册锚点）用 **`CuriosityAgent(cfg, plan=True)` 默认构造**断言 band1 总和 = **3.0125**（J0a），且产物 `results/j0_anchor_mainline_v3_20261108.json` 已存在、脚本拒绝覆盖。**若把 marginal_pricing/frontier_pick 改成默认 True/cells，J0a 会算出 3.5625 而红灯**——破坏注册信任锚点。

⇒ 采纳 v0.14 的正确方式是**显式配置**，保留 v0.11 默认与 J0 锚点不动。这同时满足硬规则 1（不静默改基线：v0.11 默认分支仍逐条件复现 3.0125）与硬规则 5（零漂移）。owner 批准的是「把结果推为主线推荐基线」，不是「改 J0 锚点」；后者如需另议。

## 3. 先验知识 credited（别重复造轮子）

- **边际定价原理早已存在**：docs/104 已提出「被动成本沉没、旅行只计移动附加费」，`v013_marginal.py` 已做 marginal×rest_floor 2×2 析因，`marg` 臂 = **3.2625**（与 docs/1008 的 marginal-alone 逐位一致），`both`（+rest_floor）= 2.0625（rest_floor 在 p_dynamics 灾难性 0.0）。
- **本文的新贡献不是边际定价本身，而是 `frontier_pick="cells"（最大新格信息增益）与边际定价的组合**：v013 只变 rest_floor，从未测 cells。该组合 = **3.5625**，比 marginal-alone 再 +0.300，比 v0.11 +0.550；独立带 +3100000 复现 +0.575（docs/1008 §5）。
- 技术属标准方法的应用（边际成本定价=经济学；信息增益探索=curiosity/information-gain 文献），非新造轮子；GitHub 穷举见 docs/998-999。

## 4. 预注册判据（先写死）与可行性三件套

**判据**：
- C1：`v014_formal.py` 7×80 带和 = **3.5625**，逐条件复现 docs/1008 §5.1（clean .975 / layout .512 / dynamics .800 / vision .850 / hazard .388 / body .037 / scarcity .000）。
- C2（v0.11 锚点不动）：`CuriosityAgent(cfg, plan=True)` 默认仍 = 3.0125；J0a 重跑须 PASS（或默认构造逐条件复现 `curiosity_v011_formal.json`）。
- C3（契约测试）：`pytest` 全绿（无测试钉 CuriosityAgent 默认/基线和，已 grep 确认 tests/ 无 CuriosityAgent/marginal_pricing/frontier_pick/3.0125 引用）。

**可行性三件套（硬规则 2）**：
- 效应量与分辨率：v0.14 vs v0.11 +0.550（注册带）/+0.575（独立带），主效应 p_dynamics/p_vision 大计数跨带复现（docs/1008 已确立，本文不再重复判显著，只判复现）。
- 地板效应：p_scarcity 仍 0（oracle 也 0，无空间，不计）；p_body 仍近地板（3.75%），但总增益不依赖它。
- 先验与真值距离：零新拟合参数；marginal_pricing 用 config 真值 move_energy_cost，cells 为结构离散选择。

**装置**：`scripts/v014_formal.py`（镜像 v011_formal.py，显式 kwargs），7 条件 ×80 注册种子 ×300 步。产物 `results/curiosity_v014_formal.json`（含 version="0.14"、config、逐条件、带和）。

## 5. 结果（已执行，三判据全过）

**C1 ✓** `scripts/v014_formal.py` → `results/curiosity_v014_formal.json`，7×80 带和 **3.5625**，逐条件复现 docs/1008 §5.1：

| 条件 | v0.14 | oracle | Δvs_orcl |
|---|---|---|---|
| clean | .975 | .812 | +.162 |
| p_resource_layout | .512 | .175 | +.337 |
| p_dynamics | .800 | .013 | +.788 |
| p_vision | .850 | .762 | +.088 |
| p_hazard | .388 | .300 | +.088 |
| p_body | .037 | .312 | −.275 |
| p_scarcity | .000 | .000 | .000 |
| **带和** | **3.5625** | **2.3750** | **+1.1875** |

v0.14 **严格胜 oracle 5/7**（clean/layout/dynamics/vision/hazard），p_scarcity 双方 0 为**平**、p_body **负**；v0.11 严格胜 **4/7**（p_vision 亦负，.675<.7625）。即 v0.14 把 **p_vision 由负转正**（.675→.850）。按「不劣于 oracle」口径（含 p_scarcity 平局）则 v0.14 6/7、v0.11 5/7——旧文档「5/7」用的是此口径；本表 Δ 列以严格口径为准。vs oracle 总优势 +0.6375 → **+1.1875**。

**C2 ✓** `git status` 确认 `scripts/curiosity_exploration.py` **未改动**（无 M 条目）⇒ 默认构造仍 v0.11，J0a 锚点（3.0125）按构造复现。另 docs/1008 的 `pbody_variant_7world.py` baseline 列已逐位复现 `curiosity_v011_formal.json`（零漂移）。

**C3 ✓** `pytest -q` **exit_code=0**（全绿，少量 skip；仅 test_mech_agent_v05 既有 PytestReturnNotNoneWarning，与本文无关）。

**结论**：v0.14 采纳为**主线推荐基线**（带和 3.5625）。v0.11 保留为 J0 锚点默认（3.0125）。未改任何 src/默认值/信任根。

## 6. 采纳后的状态变更

- auto-state「当前正式基线」指定 **v0.14（带和 3.5625）**，v0.11 保留为 J0 锚点默认（3.0125）。
- AGENTS.md 硬规则 1 的基线注记同步更新（v0.14 推荐基线 / v0.11 锚点）。
- 不更新 `registered_artifacts.json` 的 frozen 哈希（curiosity_exploration.py 本就不在 frozen 内；新产物 curiosity_v014_formal.json 是否入冻结由后续门禁决定，本文不擅自改信任根）。