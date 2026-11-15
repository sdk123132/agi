# 1039 预注册（新机制线 v0.16 候选第二轮）：双信号触发式遗忘 `miss3w100|multi2`——信号 A = 单 miss 突增（miss3_w100 语义原样）OR 信号 B = 发现确认塌陷（contra3_w100）；G1 决策出口 + G2 漂移剂量 + 静界误触发新界 ≤5/400；Stage B 两族三臂 + T 静界孪生

- 日期：2026-11-13（03:49 本机时钟，真实日期，硬规则 7；本文落盘于本带（2177200 起）任何世界开跑之前）
- 线：**新机制线（E1 夜班，Agent E1）**——执行与结果写 docs/1040
- 授权链：owner 决定台账 D-2026-11-12-03（夜间自主推进 + 烧法指令「用算力强行破解没做到的难题或指标」）；
  任务书（协调者 2026-11-13 凌晨）指定执行 **docs/1036 §8 三选项之①：多信号触发器新预注册**。
  值班窗口至 2026-11-13 06:30。
- 底稿关系：docs/1035/1036（D1 第一轮）判 `candidate_fails_dose`——G1 全过（出口、静界 0/400）、
  G2 族间分裂（sparse_8 0.624 过 / short6 0.4152 不过）；机制诊断：short6 传感器半径 6.0 自愈过期
  信念 → miss 证据到不了 3/100 步。本轮把**触发证据从单一 chase 通道扩到 chase ∪ 感知矛盾**，
  动作与清空字段集一字不变；常数全部沿既有值，**零新可调参数**。
- 装置：**scripts/multitrig1039_device.py = scripts/memtrig1035_device.py 复制再改**（原件一字不动；
  其上游 1033/1028 装置、原型、`scripts/curiosity_exploration.py` 一字不动）；**零 src/ 改动**。

---

## 0. 一句话

D1 的单 miss 信号在 short6（大视野身体）剂量不足，因为大视野把「追旧位置落空」的证据自愈掉了；
但**感知通道的矛盾证据没有被自愈**——重新看见一个已知实体时，观测位置与记忆位置的残差在静态世界
结构性落在引擎自身噪声截断（2.0）以内、在漂移世界爆表。本轮预注册**双信号触发器**：
`fire = (窗内 miss 事件 ≥ K=MISS_DROP=3) OR (窗内 感知矛盾事件 ≥ K=3)`，窗口同 W=100，
动作不变（只清 world-content 信念）。两道预门 + 一个新界（静界误触发 ≤5/400，本轮唯一新自由度，
事前冻结并论证见 §7）缺一不开 Stage B；Stage B 判 trigger−carry 配对差（Fraction，
B=10000 seed=20261113），**单带阳性不确立**（1027→1029 教训）。

## 1. 研究问题

- **G1（决策出口门，先于任何新带正式测量）**：代码证明 A/B 两路信号读到的量都**进入触发判定与
  清空动作路径**（行号写死 §3b），且注册带 smoke（s∈[0,20)，零新带消耗——Stage B 重跑同世界）
  至少 1 命触发、触发后动作流与 carry 臂分流、清空真实生效；**加两条本轮专属**：
  (i) **A 通道出口证明**——≥1 次 fire 满足 a 证据 ≥K（D1 G1-6 语义延续）；
  (ii) **B 通道出口证明**——≥1 次 fire 满足 b 证据 ≥K（新通道必须证明它真的能到达触发出口）。
  默认分支逐位双查（flag="none" ≡ CuriosityAgent 进程内 + 本装置 v015_S ≡ memtrig1035 装置
  v015_S ≡ s2hp1033 装置 v015_S，1033 已消耗注册带 2170000 抽样重跑，零新带）。
- **G2（漂移剂量门，独立种子块 s∈[400,600)）**：漂移协议 S 下「触发过的命」占比
  （exposed 口径 = steps ≥ 101 的命为分母，沿 1035 §7 逐字）**两族均 ≥ 1/2**（Fraction 判，
  **阈值沿 1035 冻结值，不放宽**）；**静界误触发新门**：v015t_T 全部 400 命中误触发命
  **≤ 5**（两族合并计，per-family 分报；论证见 §7——这是本轮相对 1035 唯一新增的门自由度）。
  触发命的行为分流在 200 命规模上真实存在（群体口径 + 终末静息例外清单，1036 §2.3/§5.2 语义）。
- **Stage B（双过才开）**：漂移 S 两族（sparse_8 / sparse_short6）四格
  （v015_S carry / v015t_S trigger / v015r_S reset-per-phase / oracle_S）+ T 静界孪生
  （v015_T carry 侧 + v015t_T 触发侧）。
  门：**trigger−carry 配对差 CI 排 0 方向为正**（Fraction 判、B=10000 seed=20261113）。
  两个**一等读数必须报**：carry−reset 差（Q2 在本带复现）与 trigger 捕获率
  （(trigger−carry)/(reset−carry)）；以及**触发率两族、A/B 通道归因**（S1 切片）。
  诚实边界：**单带阳性不确立**——确立须另一代理后续盲带（S3 草案放交接，不执行）；
  本轮只判单带并如实标注。

## 2. 机制类与**设计偏离披露**（读码 + 已消耗带探针之后的冻结；事前于任何新带开跑）

**任务书给的两个 B 候选形（「出生期前 W_b 步发现率的一半」「格子数/步数的结构比」）在本装置
被探针实测否决**——这不是事后找理由，是预注册前的装置事实核对（1035 §2 先例：发现类信号无特异性）：

- **探针**（`scripts/_multitrig1039_design_probe.py` → `results/_multitrig1039_design_probe.json`，
  2026-11-13 03:3x–03:4x）：在 **D1 已消耗的 G2 种子**（band 2175400，s∈[400,440)，
  相位块 2175800-2175839 / 2176400-2176439 / 2177000-2177039——**全部重跑已消耗世界，零新带消耗**）
  上对 2 族 × {S, T} × 40 命逐步记录 entity 发现、新格发现、进餐、miss 事件、重观测残差。
- **结果（40 命/格）**：
  - B 候选①「发现率 < 出生期前 100 步发现率的一半」：T 静界误触发 **25/40（sparse_8）、36/40
    （short6）**——地图饱和使发现率在静界同样塌陷（1035 §2 预言的机制，实测确认）；
  - B 候选②「新格发现率同式」：T 误触发 **25/40、37/40**；
  - 若按字面实现任一候选，静界误触发期望 ≈ 250–370/400 ≫ 任何可辩护的界 ⇒ **结构性必死于静界门**
    （`false_positive_rate_exceeded`），预注册即明知会死；
  - entity 发现率与新格发现率在**漂移 S 与静界 T 之间几乎无差**（S 甚至更高：追旧目标扫过新格）——
    「发现率塌陷」作为**漂移信号**在本装置（实体 id 跨相位复用 + 覆盖记忆持久）没有方向性。
- **实测有方向性的量**：重观测**已知**实体时的位置残差（引擎自己在
  `curiosity_exploration.py:747` 算、在 `:750` 以 `min(residual, 2.0)` 截断后喂 sigma——
  引擎已把 2.0 当作「噪声级证据」的上限）。漂移 S 的每步最大残差均值 1.46/0.85（sparse_8/short6）
  vs 静界 T 的 0.32/0.32；**80 条 T 探针命约 2.4 万次重观测中残差 > 2.0 的事件数为 0**。
- **冻结的选择（对任务书 B 的偏离，如实声明）**：信号 B = **发现确认塌陷**
  （`contra3_w100`）——「发现率塌陷」在本装置的可实施读法：**有效重发现率**（重发现中
  残差 ≤ 截断的比例）在静界结构性为 1.0、在漂移塌向 0；以 **MISS_DROP 级证据计数**
  （窗内 ≥3 次矛盾重观测 = 地图级退场证据，与 A 的 3 次落空同标准）。
  偏离理由：两个字面候选被实测证明对静界无特异性（62–92% 误触发），照抄必死；
  B 的本职是**补 short6 剂量**（探针：OR(A,B) 在 short6 S 33/40 vs A 单独 11/40），
  contra 通道是唯一既补剂量又在静界 0/80 的 B 形。**此偏离发生在任何新带世界开跑之前**，
  探针产物落盘留痕；任务书的两个候选形与它们的探针数字全部记档（本文 §2 + 探针 JSON），
  不删除不掩盖。

## 3. 触发器与动作（全部常数事前写死；装置脚本先于本文落盘，sha256 锚定）

- **flag**：`memory_reset_trigger`，默认 **`"none"`** = 纯 carry（`TriggerAgent` 无触发状态、
  两个覆写全部直通父类）；**`"miss3w100|multi2"`** = 本轮唯一触发规则（A OR B）。
  装置 `scripts/multitrig1039_device.py` sha256
  **d1bf58b690a0b1b941b39e4b33ce0fed25f9880a7215505cb1b72ce24f39f42f**
  （落盘于任何新带世界开跑之前；正式产物 `provenance.device_sha256` 必须逐位等于它）。
- **信号事件（代理可自测，只来自 learn_step / _perceive 的输入与其自身簿记；不含日程/相位/config/真值）**：
  - **A（miss 突增；miss3_w100 语义逐字沿用 docs/1035 §3）**：
    `hard_miss` = 代理发出 forage 且 `info["energy_gained"] <= 0`；
    `chase_miss` = 代理发出 move 且自身 miss 簿记增量（`m["misses"]` 计数在 learn_step
    前后是否增加；引擎同条件 `curiosity_exploration.py:2150-2157`）。
  - **B（发现确认塌陷；本轮新通道）**：代理重观测一个**已知实体**（entity_id 已在 `self.ents`）
    且 `hypot(e.x − m["x"], e.y − m["y"]) > CONTRA_CLIP`——与引擎 `:747` 同式同输入
    （pre-update 记忆），一次重观测计 1 事件；**只对 resources**（hazards 不入 B，边界声明）。
    **B 事件只读 `obs.visible_resources` 与自身 `ents`**（均为代理可见/自有簿记）。
- **触发规则**：滑动窗（**W = 100 代理步**，A/B 共用同一窗长与同一裁剪）内
  **A 证据数 ≥ K 或 B 证据数 ≥ K**，其中 **K = 3 = MISS_DROP（既有常数，
  `curiosity_exploration.py:67`）**，**CONTRA_CLIP = 2.0（引擎自身噪声证据截断常数，
  `curiosity_exploration.py:750` 的 `min(residual, 2.0)` 字面值）**。
  **映射理由**：MISS_DROP 是引擎既有的「一个实体的信念退场」证据标准（3 次近距落空 = 当作没了）；
  触发器把同一证据标准应用到**地图层面**的两个通道——chase 通道落空（A）与感知通道矛盾（B）。
  2.0 是引擎自己给「噪声级残差」设的证据上限：超过它 = 这次重发现**否定**而非确认了地图。
  零新常数、零拟合、OR 结构事前冻结。
- **滞回**：触发后 **A/B 两个事件窗同时清空**（计数器从清空起重新积累）；无其他冷却常数。
- **动作 = `clear_world_content()`（冻结字段集与 docs/1035 §3.3 **逐字段相同**——动作不是
  本轮自由变量）**：清 `ents/hazs/obs_cells/frontier/_lane_r/_lane_plan/_lane_i/depleted/
  discovered=0/new_cells_seen=0/free_cells/_vis_res/field/_last_forage_id`；
  保留身体/自校准（`sigma/cal/seg_*/stride/sense/reach/passive_est/move_est/rho_prior_counts/
  census/t/heading/prev_*/stuck-escape/probes/attempts/trace`）。
- **诚实边界（预注册义务）**：不调灵敏度（K、W、CONTRA_CLIP 写死；不许为出结果放宽——任务原文）；
  **静界误触发是有门的**（≤5/400，§7）；检测不到就不触发（等同 carry）。
  触发率与 A/B 通道归因是一等读数。

## 3b. 代码级决策出口证明（G1 的行号部分；引擎文件冻结、装置文件 sha256 锚定）

**装置行号**（`scripts/multitrig1039_device.py`，sha256 如 §3）：
- 常数：`BAND` :111、`TRIGGER_NAME` :122、`TRIG_WINDOW` :123、`TRIG_K` :124、`CONTRA_CLIP` :125。
- **B 通道采集**：`TriggerAgent._perceive` 覆写 **:294-303**——:297-302 遍历
  `obs.visible_resources`，:299 读自身 `self.ents`，:301-303 残差 > `CONTRA_CLIP` 则
  `self._trig_contra.append(obs.step)`（**:303**）；随后 `super()._perceive(obs)` :304。
- **A 通道采集**：`TriggerAgent.learn_step` 覆写 **:306-330**——:316-317 miss 簿记前后和、
  :319-321 hard_miss/chase_miss 判定、**:321 A 事件入窗**；**:323-328 A/B 双窗按
  `cut = self.t - TRIG_WINDOW` 裁剪**；**:329 fire 判定
  `if len(self._trig_events) >= TRIG_K or len(self._trig_contra) >= TRIG_K`**。
- **触发动作**：`_trig_fire` **:332-351**（记账含 `window_miss_events`/`window_contra_events`/
  `a_satisfied`/`b_satisfied` 四元证据 :333-345，**:349-350 双窗清空**）→
  `clear_world_content` **:353-370**（字段集 §3）。
- **接线**：`run_life` **:441** 以 `memory_reset_trigger=TRIGGER_NAME` 构造触发臂；
  默认臂（v015/v015r/oracle）仍构造父类 `CuriosityAgent`（:443）。

**清掉的信念如何进入既有决策路径**（引擎全部既有行号，零改动，与 docs/1035 §3b 逐字同）：
链规划读 `self.ents`（`_harvest_chain` :1389/:1420）、harvest_first 抑制 :1838-1841、
前沿分支门 :1652（`_sweep_ok` :1646-1650 读 `self.discovered`）、站上自认食物即吃 :1518-1531、
追击落空簿记（A 信号源）:2150-2157、**B 信号源（重观测残差）:747-751**
（`:747` 残差计算、`:749` n≥2 门（引擎噪声测量用，B 不用它）、`:750` 2.0 截断、`:751` sigma 钳位）。

**构造性预检（已消耗种子上完成，非测量）**：D1 已消耗 G2 种子 6 条命中
A-only fire（sparse_8/407 @203，a=3,b=0）、B-only fire（sparse_8/419 @210 a=1,b=3；
short6/400 @102 与 @202 b=3；short6/407 @202）均到达出口；flag="none" 进程内逐位 ≡ 父类；
oracle 保真 4/4。

## 4. 格表

**Stage B 格（S 配对，s∈[0,400)）× 2 族 × n=400**（镜像 docs/1035 §4）：

| 格 | agent | 协议 | 角色 |
|---|---|---|---|
| v015_S | CuriosityAgent(plan=True, marginal_pricing=True, frontier_pick="cells", harvest_first=True) | S | carry 对照 |
| v015t_S | 同配置 + `TriggerAgent(memory_reset_trigger="miss3w100\|multi2")` | S | **候选臂（主判臂）** |
| v015r_S | v0.15 配置 + 切换时整体重建（docs/1033 §2.2 逐字） | S | Q2 复现读数 + 捕获率分母 |
| oracle_S | 全信息短视 oracle（1028/1033/1035 装置逐行复制，P0.8 重证） | S | headroom 参照，无门 |
| v015_T | carry，静界孪生（相位 0 世界 300 步，无切换） | T | carry 侧孪生 |
| v015t_T | 双信号触发臂，静界孪生 | T | **静界误触发门（≤5/400）+ 误触发率读数** |

**G2 格（独立种子块 s∈[400,600)）× 2 族 × n=200**：`v015_S`、`v015t_S`（分流配对）、
`v015t_T`（静界误触发门）。

**G1 smoke（注册带 s∈[0,20)，零新带——Stage B 重跑同世界）× 2 族**：`v015_S`、`v015t_S`
（+ 默认分支契约命，§6）。

## 5. 泄漏检查 L1–L7（重适配，事前声明；全部程序化）

| # | 检查 | 本轮实现与通过条件 |
|---|---|---|
| L1 | 日程隐藏 | 结构成立（日程写死装置侧；触发器读不到——§3 信号清单无日程量）+ L3/L5 程序断言 |
| L2 | 状态镜像 | 每次切换断言 `_remaining` 键集与逐值 == 新 config 资源表、危害数一致（1033 装置断言逐字保留） |
| L3 | obs 字段钉死 | `fields(Observation)` == 七字段，导入期断言 |
| L4 | 确定性 | Stage B 每格（族 × 6 格）抽 1 条命共 12 条重跑，JSON 逐位相同 |
| L5 | 相位/日程不可感 | 全部命 `r.info` 键 union 无 `phase/schedule/seed/gamma/switch` 子串；触发臂 fire 记账 `rule` 字段恒为常量串、无任何 schedule 类输入；**加（B 通道）**：B 事件只依赖 `obs.visible_resources` 与自身 `ents`（结构声明 + 全量命复核 fire 记账：a_satisfied/b_satisfied 与窗计数一致） |
| **L6（L6r + L6d）** | 配对/契约合法性 | **L6r**：(a) 无早期触发的命 digest100 逐位相同（早期 fire ≤100 如实列豁免、改由 (b) 管）；(b) 全部触发命：动作摘要前缀 [0, 首火] 与 carry 逐位相同；(c) 触发命群体 post-fire 分流 + 终末静息例外清单（1036 §5.2 检查器语义）。**L6d**（默认分支契约）：本装置 `v015_S` 格 ≡ `memtrig1035_device` v015_S 格 ≡ `s2hp1033_device` v015_S 格（双交叉），1033 已消耗注册带 2170000 抽样 s∈[0,10) × 2 族全 life JSON 逐位（剥离 `digest_all` 键口径，1035 §13 先例）；**加** `TriggerAgent(flag="none")` vs `CuriosityAgent` 同世界进程内逐位（各 10 命 × 2 族）。1033 的 L6-R 本轮无 R 格不适用（事前声明） |
| L7 | 发生器保真与替换成分记录 | 每次 (a) 重算 `transfer_world(family, phase_seed)` 与安装 config 逐字段相等断言；(b) 成分清单落盘；(c) `transfer_world.__module__` 断言；(d) 产物记 `perturbations.py` sha256。T 格无切换，记录 config 摘要一次 |

**P0 装置门**（任一不过 ⇒ 停手写审计，不产生方向性读数）：
P0.1–P0.7 = L1–L7；P0.8 = oracle 保真（4 条静态命逐位）；P0.9 = 接线（v015_S blocks>0、
v015t_S blocks>0、Stage B S 块触发总数 ≥1）；P0.10 = 命合法性（S 格 switches 对步数、
T 格 switches==0、无 steps>300；v015r 清单完整 + 身体连续；**v015t 触发记账完整性**：
每条 fire 的 step < 命步数、**fire 时 `max(a,b) 证据 ≥ K`（OR 合法）**、fire 后 discovered==0
（记账内证）、ledger 条数 == trig_fired_total）；P0.11 = C0 锚点独立产物（C0a v0.14 3.5625、
C0b v0.15 3.8500、C0c v0.11 3.0125，逐命逐位对存档）+ **pytest exit 0 一次**
（timeout 600000，日志 `logs/multitrig1039_pytest.log`）；P0.12 = smoke 过（§6）。

## 6. G1 门判据（smoke，`results/multitrig1039_smoke.json`；注册带 s∈[0,20) × 2 族 × {v015_S, v015t_S}）

全部满足 ⇒ G1 过（词 `g1_pass`）；任一失败 ⇒ 总判决 `candidate_fails_exit`（停，不开 G2/Stage B）：

1. **触发存在**：smoke 触发臂全体 ≥1 命触发 ≥1 次（1035 §6.1 勘误后口径：触发臂 40 命）；
2. **触发前逐位同**（L6r-b）：每条触发命动作摘要前缀 [0, 首火] 与同种子 carry 命逐位相同；
3. **触发后分流**（L6r-c）：触发命群体 post-fire 动作摘要与 carry 不逐位同（终末静息例外
   清单口径，1036 §5.2）；
4. **动作真实生效**：每条 fire 记账 `discovered_before > 0` 且 fire 后 discovered 归零，
   且触发命集合在 fire 后至命终合计至少再发现 1 个实体（集合整体计，1035 §13 口径）；
5. **默认分支逐位**（L6d 双查，§5）：flag 关 = 父类逐位（进程内 20 命）+ 本装置 v015_S =
   memtrig1035 装置 v015_S = s2hp1033 装置 v015_S 逐位（1033 带抽样各 20 命口径，见 §5 L6d）；
6. **触发只用自身证据**：全部 smoke 命的每条 fire 满足 **`a_satisfied or b_satisfied`**
   （记账复核：fire 时窗内 A 证据 ≥3 或 B 证据 ≥3，无任何日程输入）；
7. **A 通道出口证明**：全部 fire 中 ≥1 次满足 `a_satisfied`（A 证据 ≥K 到达出口）；
8. **B 通道出口证明**：全部 fire 中 ≥1 次满足 `b_satisfied`（B 证据 ≥K 到达出口——新通道
   必须证明它能独立到达触发出口；探针显示 short6 B-only fire 紧贴切换边界 102–202，预期可满足）。

## 7. G2 门判据（`results/multitrig1039_g2.json`；独立块 s∈[400,600) × 2 族 × {v015_S, v015t_S, v015t_T}）

- **rate_exposed(family)** = 「触发过 ≥1 次的命」/「steps ≥ 101 的命」（**逐字沿 1035 §7**；
  同时全量落盘 rate_all，两口径并报，门只用 rate_exposed）。
- **剂量门（Fraction）**：两族 rate_exposed 均 ≥ **1/2**（**沿 1035 冻结值，不放宽**）⇒ 过；
  任一族 < **1/5** 且无族 ≥1/2 ⇒ `trigger_rate_too_low`；其余失败情形 ⇒ `multi_signal_fails_dose`
  （本轮剂量失败词，区别于 D1 的 candidate_fails_dose——词表见 §8）。
- **静界误触发门（本轮唯一新自由度，事前冻结）**：v015t_T 两族合计 400 命中，误触发命
  （trig_fired_total ≥ 1）**≤ 5** ⇒ 过；> 5 ⇒ **`false_positive_rate_exceeded`**。
  **界与论证**：(i) D1 实测静界误触发 0/400（A 单通道）；(ii) 探针在 80 条 T 命（两族各 40）
  约 2.4 万次重观测中 **B 事件数 = 0**（静态资源 + 引擎噪声截断 2.0 的结构性空转）——
  OR 的加法只在「B 在静界也火」时才推高误触发，探针点估计为 0；
  (iii) 5/400 = 1.25%：给点估计 0 留 5 个命的容错（单个装置级偶发不毙轮），
  同时任何系统性 B 误触发（≥2% 量级）都会以 ~8× 超界 loudly 失败；
  (iv) 若超界 ⇒ 如实发词，**不许为过门调信号权重**（任务原文）。
- **行为分流真实存在（200 命规模）**：触发命群体过 L6r-b/c（§6.2/6.3 口径 + 终末静息例外）；
  失败 ⇒ `candidate_fails_exit`。
- 只记读数：rate_all、静界误触发率（per-family）、首次触发步分布、fire 次数/命分布、
  **fire 的通道归因**（a-only / b-only / both 计数——S1 切片输入）。
- **G2 与 Stage B 种子独立**（s∈[400,600) vs s∈[0,400)），门数据与测量数据不重叠。

## 8. Stage B 判据与门（全部事前写死；统计惯例沿 docs/1035 §8 逐字）

**统计惯例（冻结）**：差值按种子配对；bootstrap B=10000、`numpy.random.default_rng(20261113)`、
固定 2000-rep 块；百分位 docs/1022 §5（0-based round）；CI 端点 4 位舍入后 `Fraction(str(·))`
参与门槛；阈值门一律 Fraction；每个差值带 `delta_definition`；`seed_rows` 全量落盘；产物带
host、git HEAD、装置 sha256（须等于 §3 锚定值）与 perturbations.py sha256；`block_values`（BLOCK=8）。

**主判（headline）**：每族 **D_trig = alive(v015t_S) − alive(v015_S)**（n=400 配对）。
- CI 下界 > 0 ⇒ 族词 `trigger_helps`；CI 上界 < 0 ⇒ `trigger_hurts`；否则 `trigger_undecided`
  （|mean| < 1/25 附 `underpowered_not_refuted`）。

**总判决（优先级序）**：P0 失败类 > G1 失败（`candidate_fails_exit`）> G2 失败
（`false_positive_rate_exceeded` / `trigger_rate_too_low` / `multi_signal_fails_dose`）> Stage B 门 > 记录性读数。
Stage B 门：
- 任一族 `trigger_hurts` 且无 `trigger_helps` ⇒ **`candidate_not_established_stage_b`**；
- 任一族 `trigger_helps` 且无 `trigger_hurts` ⇒ **`candidate_established_single_band`**
  （**如实标弱**：单带判出、硬规则 3 口径不确立，确认须后续盲带）；
- 既有 helps 又有 hurts，或全 undecided ⇒ **`candidate_not_established_stage_b`**。

**判决词表（冻结，不许事后新造）**：`generator_fails_leak_check`｜`apparatus_not_ready`｜
`candidate_fails_exit`｜`trigger_rate_too_low`｜`multi_signal_fails_dose`｜
`false_positive_rate_exceeded`｜`candidate_established_single_band`｜
`candidate_not_established_stage_b`｜`floor_not_evaluable`｜`partial_single_family`（后缀）｜
`underpowered_not_refuted`（标注）。
**披露**：相对 docs/1035 §8 词表的两处变更都发生在开跑前——①剂量失败词由
`candidate_fails_dose` 改名 `multi_signal_fails_dose`（任务书指定本轮词，区分 D1 的单信号失败）；
②新增 `false_positive_rate_exceeded`（静界误触发门是本轮新增门，需要自己的失败出口）。

**一等读数（必须报，非门）**：
- **carry−reset 差（Q2 复现）**：D_q2 = alive(v015r_S) − alive(v015_S) 每族配对 CI + 族词
  （与 docs/1034 的 +0.2250/+0.1187 与 docs/1036 的 D1 读数并列，跨带一致性描述，不设门）；
- **trigger 捕获率** = D_trig.mean / D_q2.mean（每族；分母 ≤0 记 null）；
- 触发率（Stage B S 块、两口径）、静界误触发率、meals 配对差、meals_per_phase 塌陷对照、
  oracle−v015（无门，headroom 参照）、**A/B 通道归因**（fire 计：a-only/b-only/both；
  S1 切片：B 在两族的独立触发贡献 = b-only 触发命占比）。

**地板条款**（沿 1033/1035）：任何 (格, 族) 存活 ≤ 1/20 ⇒ 该格记 `floor_not_evaluable`，
依赖它的门只在另一族上判，总判决加 `partial_single_family` 后缀；never_ate > 半数的格只记不判。

## 9. 带号与种子布局（事前写死；实际消耗 (family, seed) 对全量进 seed_rows）

- **登记段：2177200–2178999**（RSI 轴；落盘前逐字核对 `band_rsi` 行：**2177200–2179999 由
  docs/1035/1036 D1 释放**（该行原文「2177200–2179999 释放」），本预注册在该释放段内**精确登记
  2177200–2178999**，**2179000–2179999 保持空窗**；**2180000–2182199 = docs/1037/1038 D2 已消耗，
  避开**；2182200–2187999 空窗为备用，本轮不用。原型保留区 3050000–3050199 零使用。）
- 相位块（seed = **2177200 + p×600 + s**，s ∈ [0,600)；两族共用 raw 数字，世界以 (family, seed)
  双键生成，沿 1033 §9）：
  - 相位 0：**2177200–2177799**
  - 相位 1：**2177800–2178399**
  - 相位 2：**2178400–2178999**
- **Stage B 用 s∈[0,400)**，**G2 用 s∈[400,600)**；T 格复用相位 0 种子（静界，无新带消耗）；
  smoke 用 s∈[0,20)（Stage B 重跑同世界，零额外消耗）；L6d 用 1033 已消耗带 2170000 抽样（零新带）。
- 命数预算：Stage B 6 格 × 2 族 × 400 = **4800 命** + G2 3 格 × 2 族 × 200 = **1200 命** +
  smoke 80（2 族 × 20 种子 × 2 格）+ L6d 契约 80（1033 带重跑，零新带）+ L4 12 + oracle 保真 4 +
  C0 1680（注册带重跑，零新带）。预计正式测量 ≈ 1–2 分钟（Pool(3)；1035 同形状 17.5s/1200 命量级）。

## 10. 分辨率诚实条款与可行性三件套（硬规则 2）

1. **效应量与分辨率**：Stage B 先验上界 = docs/1034 Q2（+0.2250/+0.1187）；候选效应先验 =
   触发率 × 捕获效率 × reset 效应。触发率先验：探针 OR(A,B) 命级 24/40（sparse_8 S）、33/40
   （short6 S）——short6 显著高于 D1 的 0.4152（探针口径非门口径，如实记）；n=400 半宽预测
   0.0356/0.0450（1035 §10 同式）。MDE50 ≈ 0.036/0.045：触发率 ≥0.5、捕获 ≥~1/3 时可判；
   **族间分裂仍是合法结果**，如实分报，不追加样本。
2. **地板效应**：1034/1036 全格最低存活 0.2956（≈5.9 倍地板）；条款照旧兜底
   （`floor_not_evaluable` + 单族后缀）；never_ate 全量落盘。
3. **先验与真值距离**：触发器只读代理自身经验（§3 信号清单），不读日程/相位/config/真值；
   装置侧真值依赖只有 L2 镜像断言 + L7 config 相等断言（均程序化）；oracle 是信息上界非策略上界。
   **零拟合声明**：K=3、W=100、CONTRA_CLIP=2.0 全部来自既有引擎常数/字面值（§3 映射理由）；
   设计探针只在**已消耗种子**上跑过（§2 披露），**本带（2177200 起）零世界开跑**；
   设计迭代只有一次（两个字面候选被否 → contra 通道），全部记录在 §2，无任何静界数据驱动的调参。

## 11. 执行清单（本文落盘后按序）

1. 脚本（scripts 层；memtrig1035_* 与其上游全部一字不动）：`multitrig1039_device.py`（已落盘，
   sha256 §3）、`multitrig1039_c0.py`（1035 c0 复制改输出名）、`multitrig1039_smoke.py`（G1+契约）、
   `multitrig1039_g2.py`（剂量块 + 静界门 + 通道归因）、`multitrig1039_run.py`（Stage B +
   L1–L7 + 合法性）、`multitrig1039_judge.py`（判门，Fraction）、`multitrig1039_slices.py`
   （S1 机制切片：A/B 通道归因、触发时机、触发命内配对）、`multitrig1039_doccheck.py`
   （docs/1040 全小数核对）。
2. 顺序：C0（P0.11）+ pytest ⇒ smoke（G1）⇒ G2 ⇒ G1/G2 判门 ⇒（双过）Stage B 正式测量
   （`results/multitrig1039_main.json`，refuse-overwrite，r1→r2 纪律照旧）⇒ 判门
   （`results/multitrig1039_judgement.json`）⇒ slices ⇒ docs/1040 ⇒ doccheck。
3. 契约声明：**零引擎改动、零 src/ 改动**；新机制全部在 scripts 层 `TriggerAgent` 子类 +
   装置格；契约测试 = 默认分支逐位双查（L6d + smoke §6.5）；`curiosity_exploration.py`
   默认值一字不改（J0 锚点不动）。
4. `results/` 只追加，产物前缀 `results/multitrig1039_*`（设计探针产物带下划线前缀
   `_multitrig1039_design_probe.json`，已存在留痕）；不装依赖；Pool(3)（本机，AC922 不调用，
   workers ≤6，另有 E2 代理在跑）；日期全部真实（2026-11-13）。
5. 词表：`multitrig1039` 进 `configs/axisA_question_vocabulary.json`（append-only，anchor 300 复用；
   comparison = `{arm: "S_phase_replacement_fresh", control: "carry_within_S", anchor: 300,
   question_id: "multitrig1039"}`）；registry 缺口沿 1033/1034/1035 先例记入交接（owner 处置）。

## 12. 边界（本轮不主张什么）

- **单带阳性不确立**：`candidate_established_single_band` 只覆盖带 2177200 的 Stage B 判出，
  不构成机制确立；确认须另一代理后续盲带（S3 草案放交接，不执行）。
- 本轮不主张「双信号触发器是最优记忆策略」；捕获率给「吃到 reset 上界的多少」；
  B 通道的静界特异性由 ≤5/400 门看住，超界即如实发词。
- 不改 docs/1035/1036 的任何判决（D1 的 `candidate_fails_dose` 原样保留）；不改 v0.15 推荐地位。
- 不外推到 7 世界带、衰减装置、补货装置；B 只对 resources（hazards 矛盾不入证据，§3 声明）。
- 若 G1/G2 失败：**不放宽触发器、不换阈值重跑**（任务原文）；失败形态如实判入对应判决词，
  装置与产物留痕。
- §2 的设计偏离只覆盖信号 B 的**形式**；任务书的双信号 OR 结构、动作、零拟合约束全部遵守。

## 13. 执行前修订记录（全部发生在任何新带世界开跑之前；落盘即披露）

1. **装置一次成型**：`multitrig1039_device.py` 落盘（03:4x）→ sha256 锚定（§3）→ 本文落盘（03:49）
   → 之后才允许任何 2177200 段世界开跑。装置在锚定后如有任何修订，必须在此登记新 sha256 并披露 diff；
   目前无修订。
2. **设计探针披露**：`scripts/_multitrig1039_design_probe.py` + `results/_multitrig1039_design_probe.json`
   于 03:3x–03:4x 在 D1 已消耗 G2 种子上运行（重跑已消耗世界，零新带消耗）；探针数据只用于
   §2 的 B 形式选择，不作为任何门或测量读数。
