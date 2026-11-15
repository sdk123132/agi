# 1035 预注册（新机制线 v0.16 候选第一轮）：触发式遗忘 `miss3_w100`——把 docs/1034 的 `belief_reset_helps` 变成可部署候选；G1 决策出口 + G2 漂移剂量两道预门；Stage B 两族三臂 + T 静界孪生

- 日期：2026-11-13（03:1x 本机时钟，真实日期，硬规则 7；本文落盘于本带（2175400 起）任何世界开跑之前）
- 线：**新机制线（D1 夜班）**——执行与结果写 docs/1036
- 授权链：owner 决定台账 D-2026-11-12-03（夜间自主推进 + 烧法指令「用算力强行破解没做到的难题或指标」），
  值班窗口至 2026-11-13 06:30（Agent D1）
- 底稿关系：docs/1034 Q2 判 `belief_reset_helps`（reset−carry +0.2250 [+0.2,+0.25] / +0.1187
  [+0.0994,+0.1381]）但 **reset-per-phase 由装置日程驱动（L1 日程对代理隐藏），不可部署**
  （docs/1034 §3 语义边界原文）。本轮把它变成**可部署候选的第一轮检验**：代理用自己的经验信号
  检测「世界可能已换」，触发时只清世界内容信念，不动身体参数（C1 交接 §5 建议的机制类，读码后冻结如下）。
- 装置：**scripts 层复制 docs/1033 装置再改**（`scripts/s2hp1033_device.py` 及其上游
  `s2formal1028_device.py`、原型、874/875/880/885–925 **一字不动**）；`scripts/curiosity_exploration.py`
  **一字不动**（J0 锚点 v0.11 = 3.0125 不动）；**零 src/ 改动**。

---

## 0. 一句话

reset 臂证明了「换世界时清空全部代理状态」净赚 +22.5/+11.9pp，但它的清空时刻由装置日程给出（不可部署）；
本轮预注册一个**零拟合常数的触发式遗忘机制**（`memory_reset_trigger="miss3_w100"`，scripts 层默认关闭
flag）：代理在滑动窗内攒够 3 次自身觅食落空证据（= 既有常数 MISS_DROP）就清空世界内容信念。
两道预门（G1 代码出口 + smoke 分流；G2 漂移剂量触发率 ≥ 1/2）缺一不开 Stage B；
Stage B 判 trigger−carry 配对差（Fraction，B=10000 seed=20261113），**单带阳性不确立，只判单带并如实标弱**。

## 1. 研究问题

- **G1（决策出口门，先于任何新带正式测量）**：代码证明触发器读到的量**进入比较/动作路径**
  （行号写死，§3），且注册带 smoke（s∈[0,20)，零新带）至少 1 命触发、触发后动作流与 carry 臂
  分流（逐位比对）、触发动作真实生效（discovered 归零再重发现）。
- **G2（漂移剂量门，独立 G2 种子块）**：漂移协议 S 下「触发过的命」占比（exposed 口径，§7）
  ≥ **1/2**（两族分判，Fraction）；且触发命的行为分流在 200 命规模上真实存在。
  **阈值 0.5 的事前理由**：reset-per-phase 是 100% 触发的上界，Stage B 效应上界 ≈ 触发率 × reset 效应
  （0.225/0.119，docs/1034 Q2）；触发率 1/2 时效应上界 ≈ +0.11/+0.06——还在 n=400 半宽
  （预测 0.050/0.039，§10）的 2 倍以上，判得出；触发率 <1/5 时上界 ≈ +0.045/+0.024，
  short6 族连 MDE50 都够不着（**没意义**，判 `trigger_rate_too_low`）。两档之间判 `candidate_fails_dose`。
- **Stage B（双过才开）**：漂移 S 两族（sparse_8 / sparse_short6）三臂（v0.15-carry / v0.15-trigger-reset /
  reset-per-phase）+ oracle + T 静界孪生（carry 侧）+ 触发臂 T（只记误触发率，§4）。
  门：**trigger−carry 配对差 CI 排 0 方向为正**（Fraction 判、B=10000 seed=20261113）。
  两个**一等读数必须报**：carry−reset 差（Q2 在本带复现）与 trigger 捕获率
  （(trigger−carry)/(reset−carry)）。诚实边界：**单带阳性不确立**（今晚 1027→1029 教训）——
  确立须另一代理后续盲带；本轮只判单带并如实标注。

## 2. 机制类（按 C1 交接 §5 建议读码后冻结；触发器只此一个，不设备份候选）

**为什么是 miss 突增不是发现率塌陷（事前设计理由，零拟合）**：发现率类信号在本装置没有特异性——
实体 id 跨相位世界复用（`transfer_world` 各相位的 entity_id 集相同、位置不同，装置事实，2026-11-13 03:0x
程序核对：`sparse_8` seed 100/200 的资源 id 同为 food-0..food-21），carry 代理的 `discovered`
在相位 0 就饱和，相位 1/2 的「新发现」恒为 0——发现率塌陷在**静界 T 世界同样会发生**（覆盖饱和），
作为漂移信号会大面积误触发；而 miss 信号直接对应被测机制（Q2 的塌陷 = 带过期已知食物清单重新发现：
链规划追旧位置 → 落空），且在静界世界地图准确后落空稀少。故只注册 miss 突增一族。

## 3. 触发器与动作（全部常数事前写死；装置脚本先于本文落盘，sha256 锚定）

- **flag**：`memory_reset_trigger`，默认 **`"none"` = 纯 carry**（`TriggerAgent` 退化为父类直通，
  无触发状态）；`"miss3_w100"` = 本轮唯一触发规则。装置 `scripts/memtrig1035_device.py`
  sha256 **d501eb142aa876d57959503d83cf101a9f27f6a8bbfeafb12fb8dffff13c1348**（全文 64 位，
  落盘于任何新带世界开跑之前；正式产物 `provenance.device_sha256` 必须逐位等于它；
  修订记录见 §13——初版 89efc74b… 在**任何世界运行前**被修订一次，只加 `digest_all` 记录字段）。
- **信号事件（代理可自测，只来自 learn_step 的输入与其自身簿记；不含日程/相位/config/真值）**：
  - `hard_miss`：代理发出 forage 且 `info["energy_gained"] <= 0`（站在自以为有食物处吃了个空）。
  - `chase_miss`：代理发出 move 且在追一个记忆实体、到达后实体不可见且距离 ≤1.2——**检测不复算该
    条件，直接读代理自己的簿记**（`m["misses"]` 计数在 learn_step 前后是否增加；引擎里的同一条件
    在 `curiosity_exploration.py:2150-2157`，计数递增在 ：2157）。
- **触发规则**：滑动窗（**W = 100 代理步**，结构常数；与装置 STEPS_PER_PHASE=100 的巧合**事前声明**——
  触发器不读相位计数器、不读任何日程，静界 T 世界同一规则照跑）内未过期 miss 事件数 ≥
  **K = 3 = MISS_DROP（既有常数，`curiosity_exploration.py:67`）**。
  **映射理由**：MISS_DROP 是引擎既有的「一个实体的信念退场」证据标准（3 次近距落空 = 当作没了，
  :67 注释原文「treat as gone」）；触发器把同一证据标准整体应用到**地图层面**——窗内攒够
  「退场级证据 ×3」⇒ 世界可能已换。零新常数、零拟合。
- **滞回**：触发后事件窗清空（计数器从清空起重新积累）；**无其他冷却常数**。
- **动作 = `clear_world_content()`（冻结字段集，字段名沿 reset() 的分类
  `curiosity_exploration.py:492-563`）**。**清空**：`ents`（已知食物清单）、`hazs`（危害清单）、
  `obs_cells`（已观测格）、`frontier`（前沿记忆）、`_lane_r/_lane_plan/_lane_i`（链/覆盖规划，
  v0.15 不读但属内容）、`depleted`（已知耗尽清单）、**`discovered=0`、`new_cells_seen=0`**、
  `free_cells`、`_vis_res`、`field`（密度证据场）、`_last_forage_id=None`。
  **保留（身体/自校准，不动）**：`sigma`、`cal`、`seg_*`、stride/sense/reach 再学习状态、
  `passive_est/move_est`、`rho_prior_counts`、`census`、`t`、`heading`、`prev_pos/intended/blocked`、
  stuck-escape 状态、`probes/attempts/trace`。
  **为什么 `discovered/new_cells_seen` 必须清**（事前设计声明）：sweep cutoff
  （`curiosity_exploration.py:1646-1650`）拿 `self.discovered/self.n_resources` 与 0.95 比，而实体 id
  跨相位复用 ⇒ carry 代理的 `discovered` 在相位 0 饱和后永不回落；只清 ents/frontier 而留 counters
  会让 `_sweep_ok` 恒 False、清空后的 frontier 永远长不出探索——**动作自败**。它们是关于世界覆盖的
  信念，不是身体参数。
- **诚实边界（预注册义务）**：本候选**不改触发器灵敏度**（W、K 写死，不许为出结果放宽——任务原文）；
  检测不到就不触发（等同 carry）。**触发率是一等读数**；Stage B 效应上界受触发率约束。

## 3b. 代码级决策出口证明（G1 的行号部分；引擎文件冻结、装置文件 sha256 锚定）

**触发器读到量 → 进入比较/动作路径的完整链条**（引擎行号 = 工作区 `scripts/curiosity_exploration.py`
当前工作区状态，即 1022–1034 各轮实际用的同一份；装置行号 = `scripts/memtrig1035_device.py`
sha256 如上）：

1. 信号采集：装置 `learn_step` 覆写 ：270-292（hard_miss 判 ：281、chase_miss 判 ：283、
   事件入窗 ：285、窗裁剪 ：287、触发判定 ：291）。
2. 触发动作：`_trig_fire` :294（记账 + 窗清空）→ `clear_world_content` :309-327（字段集 §3）。
3. 清掉的信念如何进入既有决策路径（引擎，全部既有行号、零改动）：
   - 链规划读 `self.ents`：`_harvest_chain` 定义 ：1389、实体循环 ：1420（`depleted` 跳过同段）——
     ents 清空 ⇒ `chain_first=None` ⇒ exploit 侧无候选；
   - harvest_first 抑制：:1838-1841（`chain_first is not None` 才抑制前沿）⇒ 清空后抑制解除；
   - 前沿分支门：:1652 `if _sweep_ok and self.frontier and ...`——frontier 清空后由 `_mark_cells`
     （:656-679）随移动重新生长；`_sweep_ok` :1646-1650 读 `self.discovered`（已归零 ⇒ 截断放开）；
   - 站上自认食物即吃：:1518-1531 读 `self.ents`——清空后不再对着旧位置空口咬；
   - 追击落空簿记（信号源）：:2150-2157。
4. 装置侧接线：`run_life` :396 以 `memory_reset_trigger=TRIGGER_NAME` 构造触发臂；默认臂
   （v015/v015r/oracle）仍构造父类 `CuriosityAgent`，行为与 docs/1033 装置逐位同（L6d 证，§5）。

## 4. 格表

**Stage B 格（S 配对，s∈[0,400)）× 2 族 × n=400**：

| 格 | agent | 协议 | 角色 |
|---|---|---|---|
| v015_S | CuriosityAgent(plan=True, marginal_pricing=True, frontier_pick="cells", harvest_first=True) | S | carry 对照（主判臂的对照侧） |
| v015t_S | 同配置 + `TriggerAgent(memory_reset_trigger="miss3_w100")` | S | **候选臂（主判臂）** |
| v015r_S | v0.15 配置 + 切换时整体重建（docs/1033 §2.2 逐字） | S | Q2 复现读数 + 捕获率分母 |
| oracle_S | 全信息短视 oracle（1028/1033 装置逐行复制，P0.8 重证） | S | 只记 headroom 参照，无门 |
| v015_T | carry，静界孪生（相位 0 世界 300 步，无切换） | T | 任务要求的 T 孪生（carry 侧） |
| v015t_T | 触发臂，静界孪生 | T | **只记**：静界误触发率（C1 §5 建议的误触发测量；无门、无判决词） |

**G2 格（独立种子块 s∈[400,600)）× 2 族 × n=200**：`v015_S`、`v015t_S`（分流配对）、`v015t_T`（静界误触发率）。

**G1 smoke（注册带 s∈[0,20)，零新带——Stage B 重跑同世界）× 2 族**：`v015_S`、`v015t_S`（+ 默认分支契约命，§6）。

## 5. 泄漏检查 L1–L7（重适配，事前声明；全部程序化）

| # | 检查 | 本轮实现与通过条件 |
|---|---|---|
| L1 | 日程隐藏 | 结构成立（日程写死装置侧；触发器读不到——§3 信号清单无日程量）+ L3/L5 程序断言 |
| L2 | 状态镜像 | 每次切换断言 `_remaining` 键集与逐值 == 新 config 资源表、危害数一致（1033 装置断言逐字保留；对全部 S 格生效） |
| L3 | obs 字段钉死 | `fields(Observation)` == 七字段，导入期断言 |
| L4 | 确定性 | Stage B 每格（族 × 6 格）抽 1 条命共 12 条重跑，JSON 逐位相同 |
| L5 | 相位/日程不可感 | 全部命 `r.info` 键 union 无 `phase/schedule/seed/gamma/switch` 子串；**加**：触发臂 fire 记账里的 `rule` 字段恒为常量串、触发器无任何 schedule 类输入（结构声明 + §6 断言 fire 只发生在窗计数 ≥3 时，全量命复核） |
| **L6（重适配 = L6r + L6d）** | 配对/契约合法性 | **L6r**（触发臂 vs carry 配对合法性）：(a) 无早期触发的命（first_fire_step > 100 或 None）digest100 逐位相同；**早期触发（fire ≤100）的命如实列出计数、豁免 (a) 并改用 (b)**；(b) 全部触发命：动作摘要前缀 [0, fire] 与 carry 逐位相同（触发只能来自自身经验，触发前必须构造性相同）；(c) 触发命 post-fire 段与 carry 不逐位同（分流存在）。**L6d**（默认分支契约 = 本轮的契约测试）：本装置 `v015_S` 格 vs `s2hp1033_device` `v015_S` 格，在 **1033 已消耗注册带 2170000 上抽样 s∈[0,10) × 2 族**（重跑已消耗世界，零新带消耗惯例）全 life JSON 逐位相同；**加** `TriggerAgent(flag="none")` vs `CuriosityAgent` 同世界进程内逐位（各 10 命 × 2 族）。**1033 的 L6-R 在本轮无 R 格、不适用**（事前声明） |
| L7 | 发生器保真与替换成分记录 | 每次 (a) 重算 `transfer_world(family, phase_seed)` 与安装 config 逐字段相等断言（1033 装置逐字）；(b) 成分清单落盘；(c) `transfer_world.__module__` 断言；(d) 产物记 `perturbations.py` sha256。T 格无切换，记录 config 摘要一次 |

**P0 装置门**（任一不过 ⇒ 停手写审计，不产生方向性读数）：
P0.1–P0.7 = L1–L7；P0.8 = oracle 保真（4 条静态命逐位）；P0.9 = 接线（v015_S blocks>0、
v015t_S blocks>0、Stage B S 块触发总数 ≥1）；P0.10 = 命合法性（S 格 switches 计数对步数、
T 格 switches==0、无 steps>300；v015r 清单完整性 + 身体连续；**v015t 触发记账完整性**：
每条 fire 的 step < 命步数、fire 时窗计数 ≥3、fire 后 discovered==0（记账内证）、
ledger 条数 == trig_fired_total）；P0.11 = C0 锚点独立产物（C0a v0.14 3.5625、C0b v0.15 3.8500、
C0c v0.11 3.0125，逐命逐位对 `harvest_first_confirm_off0.json` / `curiosity_v011_formal.json`）+
**pytest exit 0 一次**（timeout 600000，日志 `logs/memtrig1035_pytest.log`；既有红灯按
docs/1022 C0c 口径判断与本轮装置相关性）；P0.12 = smoke 过（§6）。

## 6. G1 门判据（smoke，`results/memtrig1035_smoke.json`；注册带 s∈[0,20) × 2 族 × {v015_S, v015t_S}）

全部满足 ⇒ G1 过（词 `g1_pass`）；任一失败 ⇒ 总判决 `candidate_fails_exit`（停，不开 G2/Stage B）：

1. **触发存在**：60 命中 ≥1 命触发 ≥1 次；**[勘误 2026-11-13，docs/1036 §5.6：smoke 触发臂
   实际 40 命（2 族 × 20 种子；80 命含 carry 对照），「60」为笔误——检查按「smoke 触发臂全体
   ≥1 命触发」实现并通过，实质判据不变]**
2. **触发前逐位同**（L6r-b）：每条触发命动作摘要前缀 [0, fire] 与同种子 carry 命逐位相同；
3. **触发后分流**（L6r-c）：每条触发命 post-fire 动作摘要与同种子 carry 命不逐位相同；
4. **动作真实生效**：每条 fire 记账 `discovered_before > 0` 且 fire 后 discovered 归零
   （清的是真信念；clear 后 discovered==0 由 clear_world_content 字段集构造性成立，记账为证），
   且**触发命集合**在 fire 后至命终**合计**至少再发现 1 个实体（重发现回路真实——读法：按集合整体计，
   不要求每条触发命都重发现，允许 fire 后即刻死亡的命）；
5. **默认分支逐位**（L6d 双查，§5）：flag 关 = 父类逐位（进程内 20 命）+ 本装置 v015_S =
   1033 装置 v015_S 逐位（1033 带抽样 20 命）；
6. **触发只用自身证据**：全部 smoke 命的每条 fire 满足「fire 时窗计数 ≥3」（记账复核）。

## 7. G2 门判据（`results/memtrig1035_g2.json`；独立块 s∈[400,600) × 2 族 × {v015_S, v015t_S, v015t_T}）

- **rate_exposed(family)** = 「触发过 ≥1 次的命」/「steps ≥ 101 的命」（steps ≥ 101 = 至少在首次
  切换后做过 1 次决策；分母排除在切换前就死的命——它们没有漂移可检测，这不是放宽：**同时全量落盘
  rate_all（分母=全部命）**，两口径并报，**门只用 rate_exposed**）。
- **门（Fraction）**：两族 rate_exposed 均 ≥ **1/2** ⇒ G2 过；任一族 < **1/5** 且无族 ≥1/2 ⇒
  `trigger_rate_too_low`（任务口径「<20% 没意义」）；其余失败情形 ⇒ `candidate_fails_dose`。
- **行为分流真实存在（200 命规模）**：每条触发命过 L6r-b/c（同 §6.2/6.3）；失败 ⇒ `candidate_fails_exit`。
- 只记读数：rate_all、静界误触发率（v015t_T 命触发占比）、首次触发步分布、fire 次数/命分布。
  **静界误触发率无门**（触发器灵敏度冻结的必然结果，如实报 + 在 docs/1036 给机制读法；
  若静界触发率 ≥ 漂移触发率，作为机制质量警告写入 1036，不改判决）。
- **G2 与 Stage B 的种子独立**（s∈[400,600) vs s∈[0,400)）——门数据与测量数据不重叠，事前声明。

## 8. Stage B 判据与门（全部事前写死；统计惯例沿 docs/1033 §5 逐字）

**统计惯例（冻结）**：差值按种子配对；bootstrap B=10000、`numpy.random.default_rng(20261113)`、
固定 2000-rep 块；百分位 docs/1022 §5（0-based round）；CI 端点 4 位舍入后 `Fraction(str(·))`
参与门槛；阈值门一律 Fraction；每个差值带 `delta_definition`；`seed_rows` 全量落盘；产物带
host、git HEAD、装置 sha256（须等于 §3 锚定值）与 perturbations.py sha256；`block_values`（BLOCK=8）。

**主判（headline）**：每族 **D_trig = alive(v015t_S) − alive(v015_S)**（n=400 配对；相位 0 与触发前
构造恒等由 L6r 证）。
- CI 下界 > 0 ⇒ 族词 `trigger_helps`；CI 上界 < 0 ⇒ `trigger_hurts`；否则 `trigger_undecided`
  （|mean| < 1/25 附 `underpowered_not_refuted`，惯例沿 1028）。

**总判决（优先级序）**：P0 失败类 > G1 失败（`candidate_fails_exit`）> G2 失败
（`trigger_rate_too_low` / `candidate_fails_dose`）> Stage B 门 > 记录性读数。Stage B 门：
- 任一族 `trigger_hurts` 且无 `trigger_helps` ⇒ **`candidate_not_established_stage_b`**（方向词如实记）；
- 任一族 `trigger_helps` 且无 `trigger_hurts` ⇒ **`candidate_established_single_band`**（**如实标弱**：
  单带判出、硬规则 3 口径不确立，确认须后续盲带）；
- 既有 helps 又有 hurts，或全 undecided ⇒ **`candidate_not_established_stage_b`**。

**判决词表（冻结，不许事后新造）**：`generator_fails_leak_check`｜`apparatus_not_ready`｜
`candidate_fails_exit`｜`trigger_rate_too_low`｜`candidate_fails_dose`｜
`candidate_established_single_band`｜`candidate_not_established_stage_b`｜`floor_not_evaluable`｜
`partial_single_family`（后缀）｜`underpowered_not_refuted`（标注）。
族内中间词（`trigger_helps/hurts/undecided`、`reset_helps/hurts/undecided`）只落 JSON。
**披露**：任务给的前五个词覆盖预门与成功出口；Stage B 门失败（undecided/mixed/negative）需要
自己的诚实出口，故增补 `candidate_not_established_stage_b` 一个词——增补发生在开跑前、随本文冻结。

**一等读数（必须报，非门）**：
- **carry−reset 差（Q2 复现）**：D_q2 = alive(v015r_S) − alive(v015_S) 每族配对 CI + 族词
  `reset_helps/hurts/undecided`——与 docs/1034 的 +0.2250/+0.1187 并列（跨带一致性描述，
  不设门、不改 1034 判决）；
- **trigger 捕获率** = D_trig.mean / D_q2.mean（每族；分母 ≤0 记 null）；
- 触发率（Stage B S 块）、静界误触发率、meals 配对差（v015t_S−v015_S、v015r_S−v015_S）、
  meals_per_phase 塌陷对照、oracle−v015（无门，headroom 参照）。

**地板条款**（沿 1033）：任何 (格, 族) 存活 ≤ 1/20 ⇒ 该格记 `floor_not_evaluable`，依赖它的门只在
另一族上判，总判决加 `partial_single_family` 后缀；never_ate > 半数的格只记不判。

## 9. 带号与种子布局（事前写死；实际消耗 (family, seed) 对全量进 seed_rows）

- **登记段：2175400–2177199**（band_rsi 轴；落盘前逐字核对 `band_rsi`/`band_axisA` 两行：
  axisA 最近占用 **2175000–2175399（901）**、band_rsi 行 coordinator 已预留 **2175400–2179999**
  为「D1 v0.16 触发式遗忘轮拟占（docs/1035，进行中）」——本预注册在该预留内**精确登记
  2175400–2177199**，**2177200–2179999 释放**（除非其它线已另占）。原型保留区 3050000–3050199 零使用。）
- 相位块（seed = **2175400 + p×600 + s**，s ∈ [0,600)；两族共用 raw 数字，世界以 (family, seed)
  双键生成——同数字种子跨族不是同一个世界，沿 1033 §9 声明）：
  - 相位 0：**2175400–2175999**
  - 相位 1：**2176000–2176599**
  - 相位 2：**2176600–2177199**
- **Stage B 用 s∈[0,400)**（每相位块前 400），**G2 用 s∈[400,600)**（后 200，门/测量独立）；
  T 格与触发 T 格复用相位 0 种子（静界世界，无新带消耗）；smoke 用 s∈[0,20)（Stage B 重跑同世界，
  零额外消耗）；L6d 用 1033 已消耗带 2170000 抽样（零新带）。
- 命数预算：Stage B 6 格 × 2 族 × 400 = **4800 命** + G2 3 格 × 2 族 × 200 = **1200 命** +
  smoke 240 + L6d 契约 80（1033 带重跑）+ L4 12 + oracle 保真 4 + C0 1680（注册带重跑，零新带）。
  预计正式测量 ≈ 1–2 分钟（Pool(3)；1033 同形状 11 ms/命量级）。
  **[勘误 2026-11-13，docs/1036 §5.5：smoke 命数实际 80（2 族 × 20 种子 × 2 格，每命 300 步
  三相位）不是 240——预算行把 3 相位误当 3 条命；预算估计错、非判据]**

## 10. 分辨率诚实条款与可行性三件套（硬规则 2）

1. **效应量与分辨率**：Stage B 先验上界 = docs/1034 Q2（+0.2250/+0.1187）；候选效应先验 =
   触发率 × 捕获效率 × reset 效应——触发率按 G2 阈值 0.5 记账，捕获效率未知（内容清除 ≠ 全清：
   保留了自校准，也保留了触发迟到的损失），**不预支**；n=400 的半宽预测：1034 实测 Q1 半宽
   0.0178/0.0225（n=1600）× √(1600/400) = **0.0356/0.0450**（触发差向量离散度可能更高，如实记实测）。
   MDE50 ≈ 0.036/0.045：sparse_8 在触发率 ≥0.5、捕获 ≥~1/3 时可判；short6 需要更高触发率/捕获——
   **short6 族可能 undecided，族间分裂是合法结果**（1033 §5 Q1 先例），如实分报，不追加样本。
2. **地板效应**：1034 全 12 格最低存活 0.2956（≈5.9 倍地板）；同装置同族，条款照旧兜底
   （`floor_not_evaluable` + 单族后缀）；never_ate 全量落盘。
3. **先验与真值距离**：触发器只读代理自身经验（§3 信号清单），不读日程/相位/config/真值；
   装置侧真值依赖只有 L2 镜像断言 + L7 config 相等断言（均程序化）；oracle 是信息上界非策略上界
   （1031 §5/1034 §3 口径照录）。**零拟合声明**：W=100、K=3 全部来自既有常数/结构常数
   （§3 映射理由），实现后**未跑过任何新带世界**（装置只做过已消耗带上的离线构造检查），
   无任何调参迭代。

## 11. 执行清单（本文落盘后按序）

1. 脚本（scripts 层；s2hp1033_* 与其上游全部一字不动）：`scripts/memtrig1035_device.py`（已落盘，
   sha256 见 §3）、`memtrig1035_c0.py`（1033 c0 复制改输出名）、`memtrig1035_smoke.py`（G1+契约）、
   `memtrig1035_g2.py`（剂量块 + 门）、`memtrig1035_run.py`（Stage B 正式测量 + L1–L7 + 合法性）、
   `memtrig1035_judge.py`（判门，Fraction）、`memtrig1035_slices.py`（S1 机制切片：触发时机分布、
   迟到损失）、`memtrig1035_doccheck.py`（docs/1036 全小数核对）。
2. 顺序：C0（P0.11）+ pytest ⇒ smoke（G1）⇒ G2 ⇒ G1/G2 判门 ⇒ Stage B 正式测量
   （`results/memtrig1035_main.json`，refuse-overwrite，r1→r2 纪律照旧）⇒ 判门
   （`results/memtrig1035_judgement.json`）⇒ slices ⇒ docs/1036 ⇒ doccheck。
3. 契约声明：**零引擎改动、零 src/ 改动**；新机制全部在 scripts 层 `TriggerAgent` 子类 +
   装置格 ⇒ 按硬规则「改实现必须配契约测试」的口径，本轮的契约测试 = **默认分支逐位**
   （L6d 双查 + smoke §6.5，任务原文要求的形式），由 smoke 产物承载；
   `curiosity_exploration.py` 默认值一字不改（J0 锚点不动）。
4. `results/` 只追加，产物前缀 `results/memtrig1035_*`；不装依赖；Pool(3)（本机，AC922 不调用，
   workers ≤6，另有 D2 代理在跑）；日期全部真实（2026-11-13）。
5. 词表：`memtrig1035` 进 `configs/axisA_question_vocabulary.json`（append-only，anchor 300 复用；
   comparison = `{arm: "S_phase_replacement_fresh", control: "carry_within_S", anchor: 300,
   question_id: "memtrig1035"}`）；registry 缺口沿 1033/1034 先例记入交接（owner 处置）。

## 12. 边界（本轮不主张什么）

- **单带阳性不确立**：`candidate_established_single_band` 只覆盖带 2175400 的 Stage B 判出，
  不构成机制确立；确认须另一代理后续盲带（S3 草案放交接，不执行）。
- 本轮不主张「触发式遗忘是最优记忆策略」——它是**一个**零拟合可部署点，捕获率读数给「它吃到了
  reset 上界的多少」；触发迟到的损失在 slices 里描述性量化（塌陷后多久才触发、迟到窗内损失多少餐）。
- 不改 docs/1034 的任何判决（Q2 复现读数只作跨带一致性描述）；不改 v0.15 推荐地位
  （测量轮非采纳轮；触发臂是候选不是基线）。
- 静界误触发率无门（§7）；本轮不外推到 7 世界带、衰减装置、补货装置。
- 若 G1/G2 失败：**不放宽触发器、不换阈值重跑**（任务原文）；失败形态（未触发/触发但不分流/
  触发率不足）如实判入对应判决词，装置与产物留痕。

## 13. 执行前修订记录（全部发生在任何新带世界开跑之前；落盘即披露）

1. **装置修订一次（初版 sha256 89efc74b13dfb39e… → 现版 d501eb142aa876d5…）**：为 L6r-b/c 的
   触发后逐位比对补记 `digest_all` 字段（完整动作摘要；**仅** carry/trigger 两臂的行携带，
   reset/oracle/T 行不携带以控产物体积）。触发器语义（:270-327）、信号定义、常数、字段集
   **零改动**——diff 仅为 want_digest_all 收集与行尾追加。修订原因：初版未预见 §6.3/§7 的
   触发后逐位比对需要 fire 之后的动作流（digest100 只覆盖前 100 步，而 fire 预期在 ~step 100+）。
   修订发生在 C0/smoke/G2/Stage B 任何一条之前。
2. **L6d 比对口径**：本装置 v015_S 行含 `digest_all` 而 1033 装置行没有——逐位比较在**剥离
   `digest_all` 键后**做（mine2 = row − digest_all），其余键必须逐位同。此读法随本条冻结。
3. **§6.4 读法澄清**：「重发现回路真实」按触发命集合整体计 ≥1（上文 §6.4 已改写），
   每条 fire 的清空生效由记账证明（discovered_before>0 + clear 字段集）。
