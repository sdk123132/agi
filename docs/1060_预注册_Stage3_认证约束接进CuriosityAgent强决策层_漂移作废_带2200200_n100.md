# 1060 预注册：Stage3 —— 认证作为硬约束接进 CuriosityAgent 强决策层（hybrid），漂移触发作废，带 2200100–2200199

- 真实日期：2026-11-13（本机时钟）
- 线：chain / RSI 合流（owner 全权授权「做就行了」）
- 类型：**Stage3 预注册**（先落盘，后执行；硬规则 2）
- 上游：docs/1059 Stage2 测明三约束（认证必须可作废 / 认证≠决策 / 链继承有有效期）
- 本文把 Stage2 的设计约束变成可检验候选。**判词树落盘时冻结。**

`gaps_considered:` ①认证否决可能零剂量（强决策层本来就不怎么空咬）——设剂量门 G-dose，否决数=0 则记 `no_dose` 不判存活（docs/1021 whether 通道恒等教训）；②认证层在漂移下若不健全则否决会错——hybrid 用**漂移触发作废**（复用 multitrig 双信号），作废后重新认证，G-sound 审计 hybrid 主张对当前相位真值违例须=0；③有空间前置——sparse_8 S 协议 Stage2 已测 oracle 0.567 > v015 0.283（+28.3pp），本带重测确认（硬规则10）；④认证否决可能误伤（把真能吃的否决掉）——certified OUT 由健全 Q_out 保证，G-sound 兜底；⑤决策层混淆——hybrid = v0.15 强决策 + 认证约束，对照 v0.15 纯决策，隔离的是「加认证约束」而非「换决策」；⑥带号——2200100 段 grep 核实空闲（⚠ 1010 用过 2200100–2200119！须避开，改用 2200120–2200199 之外的空闲段，见 §3 核实）；⑦双加载——viability_agi.*；⑧n=100 分辨率——MDE≈10pp，效应须够大；⑨偷看端点——n 冻结门先于端点；⑩编号——1060 接续 1059。

---

## 1. 可行性预检三件套

**效应量与分辨率**：Stage2 sparse_8 S 协议 v015 存活 0.283、oracle 0.567。认证约束若能减少空咬/过期觅食，预期增益方向为正但量级未知。n=100 配对 McNemar MDE≈10pp；若真实增益 <10pp 则 underpowered（判词树有分支）。

**地板/天花板**：v015_S 0.283 远离 0/1，有上升空间（oracle 0.567 为上界参照）。

**先验与真值距离**：无离线点预测；剂量门先验「强决策层空咬率」未知，本轮实测。

## 2. 候选构造（scripts 层，默认关闭，src/ 不动）

`CertifiedCuriosityAgent(CuriosityAgent)`：
- **保留 v0.15 全部强决策**（plan/marginal_pricing/frontier_pick=cells/harvest_first），`_act` 一字不改。
- **认证旁路**：维护 v0.6 的 Q_in/Q_out 双域（内接/外切），从观测的可见性翻转 + 自身咬中事件累积无噪声约束。r 本体感觉。
- **认证否决（唯一决策干预）**：`act()` 调 `_act()` 得 action；若 action=FORAGE 且当前 `_last_forage_id` 被 certified OUT（在当前位置 p，Q_out.min_dist(p)>r，或 p 是已证空位）⇒ **否决**，改为向该 eid 的 Q_out 导航（MOVE），不吃。certified IN 不强制（强决策层自己会吃），只记录。
- **漂移触发作废**：复用 multitrig 双信号（A miss surge / B discovery-confirmation collapse，TRIG_K=3/TRIG_WINDOW=100/CONTRA_CLIP=2.0）；fire ⇒ 清空认证状态（regions/regions_in/miss_points/obs/remaining/consumed），身体与 CuriosityAgent 引擎状态不动。这实现 Stage2「认证必须可作废」。
- **flag**：`certify_constraint=False` 默认 ⇒ 纯 CuriosityAgent（逐位等同，C0 门）。

## 3. 臂与带（带号开轮前必核）

- **⚠ 带号核实**：docs/1010 用过 2200100–2200119（试点）+ 2200120–2200199（主带未跑但已登记预留）。**本轮避开 2200100–2200199 整段**，改用 **2200200–2200299**（100 原始种子，开轮前 grep results/ 核实空闲再登记）。stride=100，三相位。
- 族：**sparse_8**（S 协议有空间）+ **sparse_short6**（S 协议，对照）。
- 臂（每族 S 协议）：
  - **hyb_S**：CertifiedCuriosityAgent(certify_constraint=True)
  - **v015_S**：纯 v0.15（对照）
  - **oracle_S**：全信息上界（有空间参照）
  - **hyb_noreset_S**：hybrid 但关闭漂移作废（对照，量化「作废」的贡献，预期不健全/低存活）
- 规模：4 臂 × 2 族 × 100 = 800 命。

## 4. 门（硬，先于端点判）

- **C0**：certify_constraint=False 逐位等同 CuriosityAgent（抽 20 命全字段）。
- **G-sound**：hyb_S 全部 certified 主张对当前相位真值审计，违例=0（漂移作废后应健全）；hyb_noreset_S 预期违例>0（对照）。
- **G-dose**：hyb_S 认证否决总数 > 0（否则 `no_dose`，约束没接线或无机会）。
- **G-headroom（硬规则10）**：oracle_S − v015_S ≥ 5pp 且 CI 下界>0（sparse_8 应满足）。
- **G-zero-drift**：hyb_S 抽 5 命重跑逐位。

## 5. 判词树（冻结，first-match）

1. C0 不逐位 ⇒ `default_branch_drift_refuted`（停）。
2. G-sound：hyb_S 违例>0 ⇒ `hybrid_unsound_refuted`。
3. G-dose：hyb_S 否决=0 ⇒ `no_dose_constraint_inert`（不判存活）。
4. G-headroom 不满足 ⇒ 该族 `no_headroom`，存活只描述。
5. 存活端点（有空间族）：hyb_S − v015_S 配对 McNemar CI 下界>0 ⇒ **`certification_constraint_survival_gain`**；上界<0 ⇒ `certification_constraint_harm`；含 0 ⇒ `survival_undecided`。
6. 机制对照：hyb_S − hyb_noreset_S 存活差（描述性，量化漂移作废贡献）。
7. 其余 ⇒ `underpowered_stage3`。

## 6. 边界

- 不触碰 src/、registered_*、curiosity_exploration.py、基线默认值。候选 scripts 层默认关闭。
- 不改 docs/1056–1059 原文。
- 「certification_constraint_survival_gain」是单带试点级；跨带确立须另轮（硬规则3）。
- 本轮不接 ChainLearner 序列化/哈希链（那是 Stage3b，须动 src/ 前 owner 指定单一 owner）；本轮先验「认证约束 + 漂移作废」的存活价值。

## 7. 产物与脚本（预声明）

`scripts/certified_curiosity_agent.py`、`scripts/stage3_hybrid_run.py`；`results/stage3_hybrid_2200200_20261113.json`（拒绝覆盖）。

## 8. 纪律自查

- [x] 预注册先于执行；判词树冻结
- [x] 可行性三件套；硬规则10 有空间前置
- [x] 剂量门防恒等（no_dose 分支）
- [x] 带号避开 1010 已占段，开轮前再核
- [x] 不静默改基线、不触 src/、默认关闭 flag
- [x] 日期真实；编号 1060 接续；gaps_considered 在文首