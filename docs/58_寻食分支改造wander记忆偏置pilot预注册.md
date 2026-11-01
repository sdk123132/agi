# 寻食分支改造 wander 记忆偏置 pilot 预注册（宪章 v2 队列②）

登记时间：2026-11-01。状态：**已登记（诊断级 pilot，先写后跑）；pilot 已执行完毕（两臂 80/80、开火门过、分析落盘 `results/wander_mem_pilot_comparisons.json`），判读待主会话。**
设计输入：docs/52 分支普查（已验收）、docs/48 §5 机制判决、docs/45 §计算纪律修订。判读归主会话；本文只登记机制定义、候选取舍与判据。

## 0. 草稿审计与修订记录（docs/45 硬纪律 3：被取消代理半成品先审计再追认）

本文件取代同名旧稿《58_寻食分支结构改造设计与pilot预注册》（前一被取消代理所留，pilot 未跑、980000 段零消费、无结果产出）。审计结论：旧稿机制论证（沉没成本不对称）与实现骨架**追认有效**，三处按本队列发射指令修订：

1. **选择规则**：旧稿 wander 偏置目标 = 合格信念中**最近**者；修订为**置信度最高**者（同等置信取最近，再取 entity_id 字典序全序打破平手，杜绝字典迭代序进入行为）。动机：发射指令的机制定义 = "置信度 ≥ 阈值的最高置信记忆食物 → 朝其扇区走"；最近看到的信念最不可能已被吃掉。
2. **接口命名**：`wander_heading(observation_position)`（纯读，返回目标方向扇区索引或 None）、计数器 `branch_wander_memory_guided` / `branch_wander_blind`、CLI 开关 `--wander-memory`（默认 off）。
3. **dev 种子段**：旧稿登记 980000 → 980600–980679（未消费）；修订为 **981000 → 981600–981679**。动机：与被取消代理的一切残留段物理隔离，零歧义。981000 段与已消费 dev 段 977000（docs/48）、978000（docs/50）、979000（docs/51）及登记带均不相交。

## 1. 从诊断事实到设计约束

| 诊断事实（docs/52、docs/48、docs/51） | 设计含义 |
|---|---|
| 可见食物直接返回 62.66%，wander 回退 35.71%（`int(vec[36]*300)%8`，完全无记忆），记忆目标执行仅 1.63%（99/6090，集中 2/80 命） | 病根 = **多数分支（wander）零记忆参与**，不是记忆器官缺失；修复必须让记忆进入 wander，而非加宽 1.63% 的窄门 |
| affordable_meal 成本拒绝 6140 次（62:1 墙）；walk_cost 再标定零行为改变（通道上界 1.63%，docs/51 §B/§7-3） | 纯参数路线已证死路；已测网格全部只含更严方向，放宽方向的机制证据为负 |
| docs/48 §5：p_dynamics 记忆制导派身体去亏本远征（early20 支出 +1.6~2.1 确证恶化、进账 −15 确证） | formal 记忆目标分支是 **commit-远征通道**：其反事实是"不去"，远征成本非沉没。把更多身体送进该通道的改造继承该负机制 |
| 审查裁定（docs/52 §末）：修复方向 = 修改分支结构与探索策略 | 候选必须是**结构改造**（分支逻辑/信息流变化），不是阈值移动 |

**关键机制论证（沉没成本，本设计的核心）**：wander 回退的反事实是"盲走"，不是"不去"。身体此刻已在行走（能量已在烧），盲走与偏置走**同速同价**——偏置只改变方向，不改变支出。因此 docs/48 的"亏本远征"反驳不适用于 wander 偏置：远征的行走成本相对盲走是沉没的，记忆偏置的期望效应 = 同样支出下遭遇率提升，方向先验为正（不预设主终点方向，主终点仍登记三态）。

## 2. 机制定义（M-wander-mem，wander 回退记忆偏置航向）

`SpatialMemory` 加开关 `wander_memory`（默认 **False**）。`desired_index` 的 wander 回退分支改为：

- **flag 开**：新纯读方法 `wander_heading(observation_position)` 在记忆中找 **remaining > 0 且 confidence ≥ TRIP_CONFIDENCE(0.5)** 的信念资源，取**置信度最高**者（平手：最近者优先，再按 entity_id 字典序），返回 `sector_for(dx, dy)` 目标方向扇区索引；命中 → 朝其扇区走，计 `branch_wander_memory_guided`；无合格信念（无记忆 / 全部低置信 / 全耗竭）→ 返回 None，保持现役盲走 `int(vec[36]*300)%8`，计 `branch_wander_blind`；
- **flag 关**：逐位现役行为（盲走），**两个新计数器不增**（BASE 普查数字与 docs/52 直接可比）。

trip 经济学通道（affordable_meal 及其 1.63% 分支）**原封不动**——零参数变动。置信门槛复用已登记常数 TRIP_CONFIDENCE=0.5（"可信信念"的既有语义），**不引入新可调参数**；τ=150 衰减下，104 步前的记忆自然失格，陈旧信念自限。实现点：`src/viability_agi/neural/memory.py`（`wander_heading` + wander 分支 + 计数器入 `reset_branch_counters()`，per-life reset 经 `clear()`——docs/44 P0 教训先行适用）；`scripts/neural_eval.py` 透传 `--wander-memory`（协议块仅 flag 开时记录键 `wander_memory`）。wander 回退的实际驻点在 `memory.desired_index`（`individual.py` 的 memory 提议源直接委托该函数），故集成点在 memory.py，`individual.py` 无需改动。

**为什么不是"重演亏本远征"**：见 §1 沉没成本论证。另两条防线：(a) 成功觅食即 `consume_near` 删除信念（现役代码）；(b) `environment._observe` 只把 remaining>0 的资源放进观测——资源静态、耗竭即从观测消失，"绕着已吃空的位置打转"的输入几乎不存在。设计曾考虑"距内信念排除"护栏，因 p_dynamics 下预期近零开火而**否决**（不为 pilot 看不见的机制加机器）。

**预期效应方向**：
- 机制层（必须成立，否则 pilot 作废）：`branch_wander_memory_guided > 0` 且占 wander 回退可观比例；guided+blind = branch_wander_fallback（内建恒等式）。
- 行为层：early20 能量获取不降、能耗不升（同价换向）；主终点（存活配对差）登记三态，不预设。

（旧稿候选 2 M-deplete、候选 3 M-gate-relax 的取舍论证继续有效：M-deplete 是二阶效应、需新建耗竭地图，为主候选机制开火但行为无信号时的下一结构候选；M-gate-relax 继承已确证恶化的 commit-远征通道，不选。）

## 3. 预注册：pilot

- **checkpoint**：v0.5（`results/neural_train_mlp_v5/life.json`，与 docs/48/51/52 同一现役检查点）。
- **条件**：p_dynamics（移动减半世界，诊断所在条件）。n=80；horizon 300；policy constraint；veto 常开（无门槛门）。
- **种子**：**dev offset 981000 → 981600–981679**（登记带 p_dynamics=600–680 + 981000）。与已消费 dev 段 977000/978000/979000、被取消代理旧稿的 980000 登记（未消费）均不相交；登记带 600–679 **零消费**（seed-offset 路径，`--world-family` 不用）。
- **臂**（各 80 命，同种子同世界配对）：
  - **BASE** = 现役 memory 臂：`--proposal-source memory`，默认参数（walk_cost 2.5、gate 2.0、margin 5.0、conf 0.5），`wander_memory` 关。= docs/52 普查所测行为。
  - **MEMWANDER** = BASE + `--wander-memory`（flag 开）。唯一差异 = wander 回退分支的航向来源。
- **主终点**：存活配对差（MEMWANDER − BASE，逐 seed 配对，正=MEMWANDER 优）三态：pass = 95% bootstrap CI 整体 > 0；confirmed_failure = CI 整体 < 0；indeterminate = CI 含 0（配对 bootstrap CI，与 docs/48 §3 同法 `paired_bootstrap_ci`，RNG 20261030，20000 resamples）。
- **机制判据（先登记，后看数）**：
  1. **开火门**：MEMWANDER 臂 `branch_wander_memory_guided` 总数 > 0 且 guided+blind = branch_wander_fallback（每命恒等式）；不满足 = pilot 作废（改造未生效，查实现）。
  2. **early20 四件套**（docs/48 §3 同口径，从日志确定性重算，逐对配对 CI）：觅食成功次数、能量获取、能量消耗、损伤事件。预期方向：能耗不升（同价换向）、进账不降；若进账确证降 = 偏置把身体带进贫 food 区，机制层记"方向反"。
  3. **分支普查对比**（docs/52 计数器全表复跑，per-life，经 `replay_branch_census.py` 重放）：BASE 表与 docs/52 的 979 段构成同构（可见反射 ~62% / wander ~35% / 记忆执行 ~1.6%）；MEMWANDER 表中 wander 回退拆分为 guided/blind 两行并报告开火率（guided/wander_fallback）；记忆执行分支（1.63% 通道）BASE vs MEMWANDER 同量级（未被动过的验收线：该分支计数大幅漂移 = 实现越界）。
- **执行序与计算纪律（docs/45 §计算纪律修订）**：dev 冒烟（4 命，MEMWANDER 臂、`--seed-offset 981000 --n 4`，独立输出目录 `neval_q2w_smoke_s981000`，其 4 命 = 正式带前 4 seed 的流水线验证，存活数不解读）→ 冒烟普查确认开火门可测 → 服务器**只跑相关测试文件**（`tests/test_wander_memory.py` + `tests/test_proposal_sources.py`，禁全套）→ 正式两臂（顺序执行，单进程）→ 双臂普查重放 → `analyze_wander_mem_pilot.py`。并发 ≤1，发射前 uptime 检查（load >2 推迟），GPU2 单卡用前实测温度/显存，任何发射不阻塞会话（setsid + 日志轮询）。
- **逐位回归验收（pilot 之前）**：flag 关时 `desired_index` 行为逐位不变。证据链：(a) 新单测组（默认 off 盲走公式逐位、计数器不动、trip 通道 flag 双态同输出）；(b) **979 段回归普查**：重构后代码对 docs/52 已验收的 979 段日志（`neval_h1b5_w5_g2_s979000`）重放，80/80 生命动作逐项一致且分支计数与已登记 `h1b5_branch_census.json` 同构（guided/blind = 0）。任何不一致 = 停止，先修实现。
- **禁止事项**：pilot 数字不进结论；判据登记后不改；不可判定 ≠ 无差异；dev 段与登记带不混说；981000 段一次性消费（跑前不查该段任何已有数——该段应无历史）。

## 4. 产物与路径

- 评测：`results/neval_q2w_base_s981000/`、`results/neval_q2w_memwander_s981000/`（各 80 命日志 + summary）。
- 普查：`results/q2w_census_base_s981000.json`、`results/q2w_census_memwander_s981000.json`；回归普查：`results/q2w_regression_census_s979.json`。
- 分析：`results/wander_mem_pilot_comparisons.json`（配对三态 + early20 + 分支普查对比 + 开火门 + 979 回归证据）。
- 判决文档（判读归主会话）：本文档追加判决节；产物双侧同步。

## 5. 判决节

（pilot 完成后由主会话判读填写；本执行体只出数字。）

## 6. 遗留问题（执行体填写）

1. **带间构成差异**：981 带 BASE 普查 = 可见反射 64.68% / 记忆执行 6.82% / wander 28.51%（docs/52 的 979 带 = 62.66% / 1.63% / 35.71%）。记忆执行份额高 4 倍是**带间差异而非实现问题**——BASE 重放 80/80 逐位一致（6984/6984 acts），计数即该臂真实行为；"1.63% 通道未被动过"的验收线因此只能用**同带双臂对比**（BASE 476 vs MEMWANDER 467，同量级 ✓），不可跨带比。"同构"预期应理解为排序同构（可见 >> wander > 记忆执行），不是数值同构。
2. **early20 配对 CI 大面积触零**：两臂动作序列在大部分步上逐位相同，配对差大多为 0，bootstrap 分位数落在 0 上（如 energy_gained CI [0.0, 0.9375]）——pilot 对"机制层确证恶化缺失"只有弱证据力。若结构转正进正式比较，需更大 n 或按生存分层的事后窗口。
3. **触发率对阈值的依赖未测**：MEMWANDER 开火率 52.67%（1065/2022 wander 回退）依赖 TRIP_CONFIDENCE=0.5 的复用；该阈值对开火率/结局的单独敏感性未测（预注册禁止新增参数，留待结构转正后的再标定重测——届时参数通道在新结构上重开，见旧稿候选 3 论述）。
4. **主终点的载体局限**：p_dynamics 下两臂 0/80 活到 horizon（300 步全灭），主终点实际度量"死得多晚"（mean 87.3 vs 89.9 步）。记忆偏置若真有效，其收益被"300 步内必死"的天花板截断；未来正式比较宜选带存活的条件/世界作主终点载体。
5. **下一结构候选不变**：M-deplete（耗竭标记反目标）保持为"机制层为正而行为层持续无信号"情形下的下一个结构候选（旧稿 §2 候选 2 论述追认有效）。

## 7. 执行记录（工程）

- 服务器 192.168.214.3（新地址），正本 `~/agi_viability`，全程单进程顺序执行（driver `scripts/q2w_wander_mem_s981_driver.sh`，日志 `results/q2w_s981_driver.log`）：BASE 评测 16s → MEMWANDER 评测 17s → 双臂普查重放各 15s → 分析 4s；发射时 load 1-min 1.61、GPU2 35°C/0MiB 空闲，符合 docs/45 §计算纪律修订。
- 相关测试仅两文件：`tests/test_wander_memory.py` + `tests/test_proposal_sources.py`，17 passed（未跑全套）。
- 逐位回归：979 段回归普查 `results/q2w_regression_census_s979.json` = 80/80 生命、6090/6090 acts 逐项一致，分支计数与已登记 `h1b5_branch_census.json` 完全相同，guided/blind = 0。
- 冒烟：`results/neval_q2w_smoke_s981000/`（4 命，MEMWANDER）+ `results/q2w_census_smoke_s981000.json`（开火 47/130 wander 回退，恒等式成立，重放 4/4 一致）。
- 产物双侧同步：`results/q2w_s981_artifacts.tar.gz`（服务器留存）= 本地 `results/` 解包内容。

## 5. 主会话判读（2026-11-01，§3 规则输出；`results/wander_mem_pilot_comparisons.json`）

- **主终点：+2.6 [−3.16, +8.69] 不可判定**——按登记规则无确证增益；但与 docs/48 的旧记忆制导（确证亏本）对照，**"亏本远征"失败模式未复现**（early20：进账方向正、支出方向正=中性偏优，无一确证恶化）。
- **机制登记**：改造分支真实接管 wander 回退的 52.67%（guided 1065）；分支普查确认记忆执行通道未被越界（6.8% 同量级）。
- **天花板截断披露**：两臂 0/80 活满 horizon（p_dynamics 全饿死），主终点实为"死得多晚"——存活效应若真实存在会被截断压缩。
- **登记结论**：M-wander-mem = **代价中性、方向正、增益不可判定**。处置：(a) 以更大 n（≥400 对，需新预注册）确认 +2.6 点估计是否为真；(b) M-deplete 作为下一结构候选；(c) 二者可与天花板问题的解（更高能量回报场景或更长 horizon）联合设计——不得在本 pilot 数据上直接升级为正式配置。

## 6. 外部审查四修正（2026-11-01，全部采信）

1. **"机制成功" → "机制参与门通过"**（接管率证明使用，不证明改善生存）。
2. **"代价中性"撤回**（主终点 CI 兼容退化与收益；early20 全不可判定）→ **"尚未观察到确证代价"**。
3. **"天花板截断"是错误诊断**：两臂 0/80 活满 = 存活率指标的**地板效应**，所有死亡时间均被完整观测（MEMWANDER 最长 287），**不存在右截断**；延长 horizon 无用，**扩大样本量才是功效来源**；换有存活的条件 = 新任务新命题，不得冒充本命题复现。
4. **样本量按功效**：检出 +2.6 步（α=0.05 双侧、80% 功效）需 **851 对**（400 对功效仅 48.45%）——下一轮按此登记，不以 400 为自然门槛；若最小有实际意义效应更大则重算并登记，不得事后调整。
5. 总览"损伤通道关闭、无增益空间"同步收窄为 docs/57 §8 修订口径（"当前设置下显著压低、可操纵空间不足"）。

## 7. M-deplete 可行性诊断（2026-11-01，代码级；队列② 收窄）

读 memory.py 全路径确认：**M-deplete 已经实现**——
1. `consume_near` 对吃掉的食物执行 `del self._resources[entity_id]`（耗竭 = 从记忆删除）；
2. 全部目标选择路径（desired_index 可见食物循环的 `remaining <= 0.0` break、affordable_meal、wander_heading 的 remaining/confidence 过滤）都不会指向已删除/耗竭条目。
结论：**M-deplete 无物可建**（其假设收益已在 BASE 行为中生效），从队列移除。

**寻食侧剩余设计空间（唯一）**：wander 回退在"记忆无高置信目标"时的策略——当前 = 确定性盲走（35.71%→28% 通道），候选 = 信息获取导向探索（朝未探索区域走以建立记忆）。这是新机制，需独立设计与预注册；与七条件推广结果联合决策。
