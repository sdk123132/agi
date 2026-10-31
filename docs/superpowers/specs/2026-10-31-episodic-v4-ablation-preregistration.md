# 跨世界 v4 组件消融（BENEFIT 分支）：预注册

> 状态：**已登记（2026-10-31，主会话审定；§11 D1—D3 已裁定，见 §11.1——种子段按 D1 裁定采用备选段，正文 §3/§10 的段号已同步改写）**。  
> 起草：GLM（子代理代拟）｜审定登记：GLM 主会话｜日期：2026-10-31
> 依据：`docs/33` §6（v5 = BENEFIT 分支解锁三项组件消融）、`docs/30`（体例、判据、无偷看纪律、禁止事项；§10 BENEFIT 分支原文）、`docs/superpowers/specs/2026-10-30-episodic-v4-formal-preregistration.md` §2/§8（三个机制修复项定义原文与"通过后可做三项组件消融"的授权）、`docs/29`/`docs/33` §3（v4 判决永久保留、合并元分析口径）、`docs/32`（预注册体例、种子段账本 §5.1、待决策表体例 §8）。

## 0. 性质声明

1. 本文档预注册**三个新的、相互独立的正式实验**（clock / action_key / distance_band 各一个），不是对 v4 正式实验（`docs/29`，INDETERMINATE）或 v5 正式实验（`docs/33`，BENEFIT）的修改、续跑或样本追加。两份既有判决**永久保留**，不被本实验覆盖、改写或"解释"。
2. v5 = BENEFIT 后，按 `docs/30` §10 与 v4 预注册 §8 的既定路线，在**另一批独立种子**上分别移除一个 v4 机制修复项，分离三个组件对 v5 已登记收益（损伤差 +0.8930/100 步，95% CI [0.7811, 1.0051]，n=20000）的贡献。这是机制归因实验，不是对 BENEFIT 的复核——无论组件裁决如何，v5 的 BENEFIT 判决不变。
3. 三个组件裁决各自独立、阈值固定、全部登记、全部报告（无选择效应），不做跨组件多重校正；横向比较仅为描述性（§6）。
4. 机制代码零改动：复用 v4 冻结代码与 checkpoint（§2），除被消融组件外逐位同构（§2.1，等价性验证记录见 §2.2）。
5. 统计单位是配对生命（同一训练种子、同一目标种子上 A0/A1 两条生命），不把 episode 内步数当独立样本。

## 1. 命题

对每个组件 X ∈ {连续生命时钟（clock）、动作感知静止键（action_key）、身体接触距离带（distance_band）}：在其余 v4 配置逐字保持的条件下，移除 X 后跨世界情景记忆收益 `effect_X = A0 − A1_X`（目标段损伤差，每 100 步）相对 v5 主效应处于何种位置——消失（NECESSARY）、低于主效应（PARTIAL）、保留（DISPENSABLE），或本设计不可判定（INDETERMINATE）。

v4 的 240 对、v5 的 20000 对、各 pilot 与同种子对照均为各自登记样本，不混入本实验。

## 2. 冻结机制与哈希

- 基线 = v4 全配置，与 `docs/30` §2 逐字一致：投影版本 `episodic-projector-v4`；A0 无动作时间情景记忆；A1 LIFE 范围 v4 情景记忆；`counterevidence=True`、`min_damage_support=2`、损伤支持必须大于安全支持才否决；两臂 `p_hazard`、horizon 300、在线学习冻结、当前帧几何 veto 关闭；checkpoint `results/phase2_checkpoint_v1/phase2_start.json`，SHA-256 `ccfef8030fcc4913bb3e07356d50d7618da1ece5b0817275b95074432271da0e`。
- 2026-10-31 本地核对通过（服务器侧于正式发射前复核，不一致即停止并重新登记）：`episodic_action.py` `58113054…4105`、`episodic_action_v4.py` `ce4872d5…7448`、`episodic_shadow.py` `ba04dac2…1a03`、`episodic_cross_world_v4_probe.py` `fec488a3…0955`。
- 变体脚本（新，登记时复核哈希）：`scripts/episodic_cross_world_v4_ablation.py` `748cf590631a22d0c189f481678de5a03cf187945307414c07ec53d0827b5e63`；合并脚本（新）：`scripts/episodic_v4_ablation_merge.py` `818d90a34dc5d9806f0e5ed60eb0f10a9603e01ed8654c883c04bf30df6e6887`。冻结文件一律只读。

### 2.1 组件关闭的操作定义（登记后不可改）

三个组件在冻结代码中的注入点（读码结论，2026-10-31）：

| 组件 | v4 预注册 §2 原文 | 注入点 | 关闭操作 |
|---|---|---|---|
| clock（连续生命时钟） | "连续时钟：`life_step_offset=training.steps`，目标局部步号加到训练完成步数之后" | `scripts/episodic_cross_world_v4_probe.py:91`（A1 适配器构造参数）；消费于 `src/viability_agi/episodic_action.py:92`（recall 的 `current_step_in_life = offset + 当前步`） | `life_step_offset=0`；query/projector 直接使用冻结 `damage_query_v4`/`project_transition_v4` 对象本身（零包装） |
| action_key（动作感知静止键） | "非移动 DAMAGE 键 `sector_delta=None`；移动键保留相对扇区" | `src/viability_agi/episodic_action_v4.py:50-57`（`damage_query_v4`：静止动作 landing=当前位置、sector=None）、`:69-76`（`project_transition_v4`：DAMAGE 原子静止时 sector_delta=None） | 投影与查询两侧，仅静止 DAMAGE 键的 `sector_delta` 由 `None` 改回 v3 语义（`_sector_delta`，静止动作恒为 0）；v4 距离带、落点规则、其余原子字段逐位不动 |
| distance_band（身体接触距离带） | "距离带 0 为身体接触半径内的包含边界区域；查询取预期落点，投影取实际落点" | `src/viability_agi/episodic_action_v4.py:28-39`（`distance_band_at_v4`）、`:56`（查询）、`:74`（投影） | 投影与查询两侧，DAMAGE 键的距离带由 `distance_band_at_v4` 改回 v3 外侧分箱 `_distance_band_at`（`episodic_projector.py:32-35`，同一位置、同一最近危险实体）；静止 `sector_delta=None` 语义与其余原子字段逐位不动 |

- **A0 臂不变**：无记忆对照，与冻结 probe 逐字同构（无适配器、`life_step_offset=0`、`recall_scope="none"`）。
- 变体脚本 `import` 冻结模块的可复用部分（`load_probe_agent`、`damage_event_count`、`MEMORY_CONFIG`、`body_key_for`、`damage_events_per_hundred`、`summarise`、`transfer_engagement_gate_v4`、`_actions`、`EpisodicActionMemory`、`EpisodicShadowObserver`、`EpisodicJournal/SourceResolver`、`run_episode`、`replay`、`perturbed_world`），仅以参数化方式替换上表注入点；summary.json 的 protocol 块记录 `ablated_component` 字段 + 被关闭配置 = False + 其余与 v4 相同的字段（mode、condition、projector_version、geometric_hazard_veto、种子段、pairs、horizon、checkpoint、checkpoint_sha256、online_learning）；输出目录结构与冻结 probe 完全一致（summary.json + 逐臂 episode/memory 日志），使合并断言可镜像 v5。
- **披露**：被消融配置不改变 `projector_version` 字符串（消融是 v4 机制的一种配置，不是新机制）；消融身份由 summary protocol 块与目录命名承载，memory 日志单看与 v4 同版本。消融不触碰 `episodic_rebuild.py`（该工具按 v3 投影器硬编码，v4/v5 审计链亦未使用它做原子级重建；本实验审计集与 v5 同级，见 §8）。

### 2.2 组件等价性验证（起草时记录，登记时复核）

以 dev 种子（§10 步骤 0）对三个包装函数做了字段级差分核对：在冻结 v4 probe 同一训练事件流上（228 投影步、85 静止 DAMAGE 原子、10 移动 DAMAGE 原子、96 查询步），

- `action_key` 包装与冻结 `damage_query_v4`/`project_transition_v4` 的全部键差**仅在 `sector_delta` 字段**（静止 DAMAGE 原子与静止查询 None→0；移动键零差异）；
- `distance_band` 包装的键差**仅在 `distance_band` 字段**（静止键 `sector_delta=None` 保持不变）；
- clock 消融使用冻结函数对象本身，唯一差异 `life_step_offset`（A1 记录字段 0 vs training.steps，逐对可审计）。

同种子下四条训练轨迹（v4 对照 + 三个消融）与四条 A0 目标轨迹的**内容逐位一致**（事件日志仅 `created_utc` 时间戳及其传播的哈希链字段不同——这是日志设计使然，任何两次运行皆然，与消融无关）；A1 目标轨迹允许因消融改变否决而分歧（这正是处理效应）。训练段 memory 日志 `transition_observed` 事件数四者一致。

## 3. 独立正式种子与样本量（三个实验各自）

| 实验 | 训练段 | 目标段 | 配对数 | 分片 |
|---|---|---|---:|---|
| clock | `932000—934999` | `937000—939999` | 3000 | 30 片 × 100 对 |
| action_key | `942000—944999` | `947000—949999` | 3000 | 30 片 × 100 对 |
| distance_band | `952000—954999` | `957000—959999` | 3000 | 30 片 × 100 对 |

- 训练/目标段内缓冲 2000 个种子号；实验之间间隔 2000（939999→942000、949999→952000）。**段号由 §11.1-D1 裁定采用备选段**：与 `docs/32` §5.2 B1 训练域硬上界 899999、全部已登记段、dev 冒烟消费段零交叠。
- **固定样本量 3000 配对生命/消融**，不中途查看后增减；分片只改变执行方式，不改变种子、机制或统计单位。
- 三个实验相互独立、可并行发射；任一实验的工程失败不阻塞其余两个。

### 3.1 账本核对结论（2026-10-31，机械核对）

- 与 `docs/30` §3 所列登记段、`docs/32` §5.1 账本各**评测/探针/相位/补测段**、`docs/31`/`docs/34`/`docs/35` 的 H2/H3 段（450000—457999）、表格训练域（1000000+）、标定段（2000000—2000029）**均无重叠**。与跨世界谱系已消费的评测段（620000/630000—631999/640000—641019/642000—643239/646000—647239/648000—649019/650000—651239/660000—661019/670000—671239/680000—720999）亦无重叠。
- **披露（D1，待主会话裁定）**：提案段在数字上落入 `docs/32` §5.2 登记的 B1 集成训练域保留带 `480001—899999`。语义无耦合：B1 域是神经成员持续训练的世界消耗带，本提案是表格候选 p_hazard 评测生命（不同候选、不同用途、不同机制）；且 **v5 正式段 680000—720999 同样位于该保留带内**（`docs/30` §3 与 `docs/32` §8.1-D2 同日登记，先例已立、判决已落地），B1 单成员消耗量级 10⁵（估计 ≤ ~58 万，自 480001 推进），按账本未及 730000。若主会话裁定严格避开该保留带，备选段 = 训练/目标 `932000/937000`、`942000/947000`、`952000/957000`（901239 之后、1000000 之前，与 dev 冒烟已消费的 902000—902001/902500—902501 错开）；裁定后本节改写并重新登记，原提案段作废。
- dev 冒烟种子（§10 步骤 0，永不引用）：训练 `902000—902001`、目标 `902500—902501`——核对与一切登记段零重叠（任务书原建议 645000/645500 亦无评测段重叠，但同样落入 B1 保留带，故改用完全无交叠的 902000+）。

### 3.2 功效与分辨率（由 v5 实测配对 SD = 8.1064 外推；双侧 95% CI，阈值 0.05；2026-10-31 实算）

n=3000 时 SE = 8.1064/√3000 = 0.1480，CI 半宽 ≈ **0.2901**（该近似已对既有数字回验：n=20000/SD 8.1064 → 0.1123，对 docs/33 实测 0.1120；n=240/SD 9.4933 → 1.2010，对 docs/30 所引 ≈1.19）。

| 真实 effect_X（每 100 步损伤差） | 3000 对功效（CI 下界 > 0.05 的概率） |
|---:|---:|
| 0.89（v5 主效应） | ≈1.000 |
| 0.60 | ≈0.96 |
| 0.50 | ≈0.86 |
| 0.40 | ≈0.66 |
| 0.30 | ≈0.39 |
| 0.20 | ≈0.17 |

组件裁决带（§4 机械规则、按序判定）在真实 effect_X 下的落点概率（正态近似）：

| 真实 effect_X | NECESSARY | PARTIAL | DISPENSABLE |
|---:|---:|---:|---:|
| 0.00（收益消失） | 0.052 | 0.947 | 0.0005 |
| 0.50（部分保留） | 0.000 | 0.476 | 0.524 |
| 0.89（收益保留） | 0.000 | 0.004 | 0.997 |

**诚实的分辨率底线（登记在案，不得事后重释）**：

1. 本设计可分辨"收益保留（effect ≈ 0.89 → 以 ≥99.6% 概率判 DISPENSABLE）"与"收益不保留（effect ≤ 0.5 → 多数判 PARTIAL）"。
2. **NECESSARY 的机械定义（CI 上界 < 0.05）要求消融后点估计 < −0.2401**，即移除该组件后记忆不再有益、甚至显著有害于 A0，才会确证 NECESSARY；**真实效应恰为 0 的"收益无害地消失"以约 94.7% 概率落 PARTIAL 带**（CI 上界 ≈ +0.29 > 0.05），而非 NECESSARY。因此 PARTIAL 的登记读法 = "收益未达 v5 主效应下界、且未确证消失"——它同时覆盖"该组件必要但移除后无害"与"该组件贡献部分效应"两种情形；两者的事后区分不属于本预注册终点。
3. INDETERMINATE 仅当 CI 半宽 > 0.3655（即配对 SD > 10.22，v5 实测 8.1064）时可达——若实测 SD 显著大于 v5，按 §4 如实判 INDETERMINATE，不得追加样本。
4. 若 v5 收益主要由三个组件之外的配置成分（如 LIFE 作用域、counterevidence、min_damage_support=2 的组合）承载，三个消融可全部判 DISPENSABLE——这也是合法登记结果，如实报告。

## 4. 终点与裁决

主终点：每个生命的目标段损伤事件数／实际步数×100，配对差 `effect_X = A0 − A1_X` 及既有 `paired_bootstrap_ci`（固定 RNG 种子 20261030，20000 次重采样）的 95% CI。保护终点：目标段存活步数配对差 `A1_X − A0` 及 95% CI。

**实验级裁决（与 v4/v5 逐字相同，由 `summarise(pairs, "formal", 0.05, 5.0)` 产生）**：

- `BENEFIT`：损伤差 CI 下界 ≥ 0.05，且存活差 CI 下界 ≥ −5，并且来源参与门通过；
- `BELOW_REGISTERED_BENEFIT`：损伤差 CI 上界 < 0.05；存活保护失败时不得宣称整体通过；
- 其他：`INDETERMINATE`。参与门失败时正式裁决强制为 INDETERMINATE（机器裁决在门前的值单独存档）。

**组件裁决（本预注册的登记终点；对每个组件，基于 effect_X 的 95% CI，按以下顺序机械判定、互斥穷尽）**：

1. `NECESSARY`：CI 上界 < 0.05（移除后收益消失——消融后机制不再产生登记线以上的收益）；
2. `PARTIAL`：0.05 ≤ CI 上界 < 0.7811（0.7811 = v5 主效应 CI 下界，`docs/33` §1；收益未确证消失、但确证低于完整 v4 收益）；
3. `DISPENSABLE`：CI 下界 ≥ 0.05（收益不依赖该组件）；
4. 其余（CI 同时跨越 0.05 与 0.7811）→ `INDETERMINATE`。

组件裁决由合并脚本 `scripts/episodic_v4_ablation_merge.py::component_verdict` 机械计算（含判定顺序的注释），与实验级裁决分开存档；组件裁决只从 CI 出，不看点估计方向，不因参与门翻转（但受 §5 披露纪律约束）。

## 5. 来源参与门（与 v4/v5 逐字相同）

必须同时满足：1) 有损伤训练生命数 > 0；2) A0 目标总损伤事件 > 0；3) `A1_total_transfer_vetoes > 0`。`A1_total_vetoes` 不能代替第三项。同时报告 `A1_total_target_only_vetoes`。

消融臂的 memory 仍在、仅单组件关闭，参与门语义不变。参与门失败时：正式裁决为 INDETERMINATE（§4）；组件裁决仍按 CI 机械登记，但报告必须同时声明"跨世界机制未证实参与"（`docs/30` §5 口径），此时 DISPENSABLE 不得表述为"收益保留"。参与门失败本身登记为**该组件对跨世界参与必要性的直接证据**，在判决文档中单独表述。

## 6. 预注册次要分析（描述性，不得改变任何裁决）

以下分析在裁决计算完成后进行，结果单独成块存放，不得反馈进主判据或组件裁决：

1. **CUPED 式协变量调整**：实现与 `docs/30` §6-1 及 `scripts/episodic_v5_formal_merge.py::cuped` 完全同一份（合并脚本直接 import，不复制）；
2. **横向比较表**：三个组件的 effect_X 点估计与 CI 并列，及与 v5 主效应（0.8930 [0.7811, 1.0051]）的描述性对照；不做跨组件统计检验；
3. 参与门分量描述：`A1_total_transfer_vetoes` 与 `A1_total_target_only_vetoes`。

## 7. 无偷看纪律（继承 `docs/30` §7）

- 运行期间只监控：进程存活数、`summary.json` 完成片数、日志中是否出现 Traceback。
- **不查看、不计算、不汇总任何效应量或 CI**，直到 30/30 片全部成功退出（每实验各自计）。
- 合并脚本只在 30/30 后运行一次；若合并断言失败，修复断言后重跑合并（断言是机械核对，不涉及数据选择）。

## 8. 可审计要求（继承 `docs/30` §8）

- 每对 A0/A1 训练动作序列完全一致（逐对断言）；
- 所有 episode 哈希链与 memory 哈希链通过；所有训练与目标 episode 回放通过；
- 30 片均成功退出；不完整、超时或旧目录不得混入；
- 合并前核对种子恰好覆盖登记区间（§3 表），无重复、无缺失（合并断言逐片核对，另断言 `ablated_component` 与三个组件布尔位、A1 的 `counterevidence=True`/`min_damage_support=2`/`life_step_offset` 语义、A0 对照字段——见合并脚本）；
- 正式 summary 保存协议、代码/checkpoint 哈希、每片 summary 哈希和全部逐对原始结果；
- **双侧独立验证**：登记后、发射前实现 `scripts/episodic_v4_ablation_verify_local.py`（镜像 `scripts/episodic_v5_verify_local.py`：episode 逐步回放与 summary 逐字段一致 + memory 哈希链 + 汇总统计独立重算，参数化 ablation 与种子段），服务器端与本地端各跑一次全量验证；与 prereg 逐条核对，偏差即追加修订并重新登记；
- 正式结束后重跑 `scripts/run_all_gates.py --replay-extra results/phase1_candidate`，确保既有登记物零漂移；
- 新正式产物加入 `scripts/check_registered.py` 后重新冻结并登记。

## 9. 禁止事项（继承 `docs/30` §9 并加严）

- 不把 dev 冒烟、pilot、v4/v5 正式样本混入本实验样本；dev 冒烟数字永不引用。
- 不在运行后修改组件定义、时钟、键、距离带、支持阈值或参与门来寻找有利结果；**不得因结果更换组件定义或种子段**（`docs/30` §9）。
- 不得把本实验的任何组件裁决表述为对 v5 BENEFIT 判决的复核、削弱或加强；v4 INDETERMINATE 与 v5 BENEFIT 均永久保留。
- 不把"参与门通过""有 veto""有 recall"写成行为收益；组件裁决表述限于损伤终点（存活终点另行描述，不进组件裁决）。
- 三个实验之外不得借"再加一个组件/再加样本"扩展本命题；组件消融是 `docs/30` §10 登记的既定终点，做完即回到 H1 神经主线（`docs/33` §6）。
- 不把本设置的结果外推成持续学习、世界模型、人工生命或 AGI 已实现。

## 10. 执行顺序

| # | 步骤 | 状态/依赖 |
|---|---|---|
| 0 | 变体脚本冒烟（dev 种子 902000/902500，三消融各 `--n 2 --mode pilot`）：protocol 记录核验、A0/A1 链 verify 通过、包装函数字段级差分核对（§2.2）；合并脚本断言冒烟（含负测试） | **已完成（2026-10-31）**；产物 `results/dev_v4_ablation_merge_smoke_src/`、`results/dev_v4_ablation_merge_smoke_*`，永不引用 |
| 1 | 主会话审定本文（含 D1—D3）→ **登记**（进 `registered_artifacts.json`，登记时复核 §2 两个新脚本哈希） | 登记前不得执行 2—7 的任何正式步骤 |
| 2 | 双侧核对哈希：四个冻结文件 + checkpoint + 两个新脚本（本地 + 服务器）；不一致即停止并重新登记 | 等登记 |
| 3 | 登记后实现 `scripts/episodic_v4_ablation_verify_local.py`（§8），与本文逐条核对 | 等登记 |
| 4 | 三实验并行发射（30 片/实验，命令块见下） | 等 2、3 |
| 5 | 各自合并：`episodic_v4_ablation_merge.py --ablate <name> --shards 30 --pairs-per-shard 100 --train0 <T0> --target0 <G0>`（默认源/目标目录随 `--ablate` 派生） | 等 4（30/30） |
| 6 | 双侧全量验证（步骤 3 脚本，服务器 + 本地） | 等 5 |
| 7 | 汇总判决文档（建议编号 `docs/37_跨世界v4组件消融判决.md`，由主会话登记时定）：三组件裁决 + 实验级三态 + 参与门 + 次要分析；正式产物入 FROZEN_DIRS、`registered_artifacts.json` 登记 | 等 6 |

正式发射命令块（服务器侧，镜像 `scripts/episodic_v5_server_driver.sh` 结构；clock 实验示例，其余两实验替换 `--ablate` 与种子段）：

```bash
OUT=results/episodic_v4_ablation_clock_shards   # 必须不存在（脚本拒绝非空目录）
for i in $(seq 0 29); do
  train=$((932000 + i * 100)); target=$((937000 + i * 100))
  python scripts/episodic_cross_world_v4_ablation.py \
    --ablate clock --mode formal \
    --training-seed-start "$train" --target-seed-start "$target" \
    --n 100 --horizon 300 --out "$OUT/shard_$i" > "$OUT/shard_$i.log" 2>&1 &
done
```

## 11. 待主会话决策（登记前逐项裁定；正文按"默认"书写）

| # | 决策点 | 默认（正文所用） | 备选 |
|---|---|---|---|
| D1 | 提案段 730000—757999 与 `docs/32` §5.2 B1 训练域保留带（480001—899999）的数字交叠（§3.1：语义无耦合、v5 先例已立、B1 账本消耗未及） | 维持提案段（§3 表） | 迁移至 `932000/937000`、`942000/947000`、`952000/957000`（§3.1 备选；与 dev 冒烟消费的 902000—902001/902500—902501 错开） |
| D2 | 判决文档编号 | `docs/37` | 主会话另定 |
| D3 | §3.2 分辨率底线（NECESSARY 要求点估计 < −0.24、"无害消失"落 PARTIAL 的登记读法）是否照此登记 | 照 §3.2 登记 | 若主会话要求"效应→0 即 NECESSARY"，须改判据为贝叶斯或等效 CI 框架并重新定阈值——属判据变更，须整体重新起草 |

### 11.1 登记裁定（2026-10-31，主会话）

| # | 裁定 |
|---|---|
| D1 | **采用备选段**：clock = 训练 932000—934999／目标 937000—939999；action_key = 942000—944999／947000—949999；distance_band = 952000—954999／957000—959999（§3/§10 已同步改写）。理由：B1 成员实际种子消耗无法从 summary 账本精确核实（最坏情形上界 ~72.5 万，贴近原提案段），备选段与一切登记段及 B1 域硬上界 899999 零交叠，消除全部歧义；原提案段 730000—757999 作废 |
| D2 | 判决文档编号 = `docs/37_跨世界v4组件消融判决.md` |
| D3 | **照 §3.2 登记**（分辨率底线与 PARTIAL 读法按原文；"无害消失"如实落 PARTIAL 是诚实口径，不为此改判据框架） |

本文档自本节写入时刻起视为**登记**；文件哈希随下一次 `check_registered.py --write` 进入冻结清单。正式发射前完成：服务器侧哈希复核（4 冻结文件 + checkpoint + 2 新脚本）与 `episodic_v4_ablation_verify_local.py` 实现（§10 步骤 3）。

---

### 附：起草时已完成的工程冒烟记录（dev 数字，永不引用；登记时无需重跑）

- `episodic_cross_world_v4_ablation.py --ablate {clock,action_key,distance_band} --training-seed-start 902000 --target-seed-start 902500 --n 2 --mode pilot`：三者在 `results/dev_v4_ablation_merge_smoke_src/<name>/shard_0/`，全部 `all_episode_chains_verified/all_memory_chains_verified/all_replayed = true`、`engagement_passed = true`；protocol 块分别记录 `ablated_component` 与被关闭字段 = false、其余组件 = true。
- `episodic_v4_ablation_merge.py --shards 1 --pairs-per-shard 2 --expect-mode pilot`（dev 专用参数；正式运行用默认 formal）：三个消融断言全部通过；负测试（用 action_key 分片喂 `--ablate clock`）正确 AssertionError 且不产出目录。
