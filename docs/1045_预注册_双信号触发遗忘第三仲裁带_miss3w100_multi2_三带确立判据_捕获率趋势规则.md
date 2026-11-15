# 1045 预注册（新机制线 v0.16 候选第四轮 / 第三仲裁带，Agent G1）：双信号触发遗忘 `miss3w100|multi2` 第三独立带——两族 D_trig 配对 CI 排 0 为正 ⇒ `confirmed_three_bands`（三带确立加固，沿 1019 词）；任一族不排 0 ⇒ `third_band_undecided_<族>`；任一族反向 ⇒ `third_band_reversal`（1032 教训：单独成词并触发机制重审）；捕获率跨带趋势事前冻结判定规则（只记录不设门）

- 日期：2026-11-13（05:1x 本机时钟，真实日期，硬规则 7；本文落盘于本带（5200000 起）任何世界开跑之前）
- 线：**新机制线（G1 末班，Agent G1）**——执行与结果写 docs/1046
- 授权链：owner 决定台账 D-2026-11-12-03（夜间自主推进 + 烧法指令）；任务书（协调者
  2026-11-13 凌晨 05:0x）指定执行 F1 交接遗留②的第三仲裁带。值班窗口至 **2026-11-13 06:30
  硬截止**（届时若 docs/1045 未落盘则不跑新世界只交预注册草案——本文按期落盘，故任务按
  「完成到哪一步写到哪一步、06:30 必须停手写交接」执行）。
- 被仲裁对象：docs/1039/1040（带 2177200 段 Stage B 两族 D_trig +0.1275 [0.09,0.1675] /
  +0.0600 [0.0275,0.0925]）+ docs/1043/1044（盲带 +5100000 两族 +0.1108 [0.0682,0.1534] /
  +0.0455 [0.0114,0.0795]）⇒ `confirmed_two_bands` 两带确立（机制类）。**本轮目标（任务书两条）**：
  ①**加固确立**（两带 → 三带）；②**量化捕获率跨带趋势**（1039 带 0.5604/0.7273 →
  盲带 0.5064/0.4213 的「略降」是波动还是递减趋势——判定规则在 §6 事前冻结，防事后解释）。

---

## 0. 一句话

在带_algorithm 轴第三条独立带（offset +5200000，5100000/5150000 段已被 1043 消耗、
与本带互不重叠）上，用**逐字复用**的 docs/1039 装置（sha256 锚定复用，零改动）重跑镜像
1043 Stage B 的六格测量（n=352/格/族，与盲带同布局）；**主门只看两族 D_trig =
alive(v015t_S) − alive(v015_S) 同种子配对 bootstrap 95% CI**（B=10000、seed=20261113、
Fraction 判）：**两族均排 0 为正 ⇒ `confirmed_three_bands`**；**任一族不排 0（undecided）
⇒ `third_band_undecided_<族>`；任一族反向（CI 全负）⇒ `third_band_reversal`**（反转优先级
高于 undecided，1032 教训）。**无论第三带结果如何，前两带判决 `confirmed_two_bands`
（docs/1044）原文不改**（硬规则 4）：第三带是加固/未决/反转的附加证据层，反转只触发
**机制重审请求**（写交接、留 owner），不撤回前两带。捕获率趋势判定（§6）是**一等读数层**，
只记录、不进判决词、不设门。

## 1. 门（事前冻结；判词沿任务书 + 1019/1032 先例；穷尽分支补齐）

**主门（headline，每族独立判）**：D_trig 配对 bootstrap 95% CI（B=10000、
`numpy.random.default_rng(20261113)`、固定 2000-rep 块、百分位 docs/1022 §5 0-based round、
CI 端点 4 位舍入后 `Fraction(str(·))` 参与门槛）：
- 族词：CI 下界 > 0 ⇒ `trig_helps`；上界 < 0 ⇒ `trig_hurts`；否则 `trig_undecided`
  （|mean| < 1/25 时附 `underpowered_not_refuted` 标注）。
- **两族均 `trig_helps` ⇒ 总判决 `confirmed_three_bands`**（三带确立加固；词沿 docs/1019
  的 `confirmed_three_bands` 先例。语义边界：这是**机制类跨三独立带判正**的证据层升级，
  **仍不等于采纳**——采纳须 owner 追认流程 + v0.16 采纳预注册（硬规则 1；F1 交接 §A
  草案只草案不执行，本轮 S3 只在该草案追加「证据状态」段，不执行采纳））。
- **任一族非 `trig_helps` ⇒ 分支如下（穷尽）**：
  - **任一族 `trig_hurts`（CI 全负）⇒ 总判决 `third_band_reversal`**（反转优先级最高——
    1032 教训：方向反转必须单独成词并触发机制重审；分形后缀如实记
    `single_family_reversed_<族>` / `both_families_reversed`；另一族如 helps 如实记录、
    不合并报喜）。**反转触发机制重审请求**：写交接 §机制重审请求 + auto-state-agi 行内
    如实标注「第三带反向、机制重审待 owner」；**不改前两带文档原文**（硬规则 4）。
  - 无反转、恰一族 `trig_undecided` ⇒ 总判决 **`third_band_undecided_sparse_8`** 或
    **`third_band_undecided_sparse_short6`**（未决族记名；另一族 helps 如实记录）。
  - 无反转、两族皆 `trig_undecided` ⇒ 总判决 **`third_band_undecided_both`**。
  - **语义（三种词共用）**：第三带未能复现/未能确立——前两带 `confirmed_two_bands`
    判决**保持原样**（本轮不构成撤回：两带证据仍完整在案；第三带如实记为「加固失败/未决」，
    后续处置（是否降格叙事、是否追加第四带）权在 owner，本轮只如实报 + 写交接）。
- **塌账诚实纪律（沿 1029/1032/1043 §1 逐字精神）**：塌即如实报塌，不许合并报喜，
  **不许追加带、不许改阈值重跑**。
- **地板条款（沿 1043 §1 逐字）**：任何 (格, 族) 存活 ≤ 1/20 ⇒ 该格记 `floor_not_evaluable`，
  依赖它的门只在可评族上判，总判决加 **`partial_single_family` 后缀**（若地板删去一族，
  「两族均 helps」退化为「可评族 helps」并在 note 里如实记 floor_censored）。
  never_ate > 半数的格只记不判。
- 装置门任一失败（§7 P0）⇒ 总判决 **`apparatus_not_ready`**（泄漏类失败 ⇒
  `generator_fails_leak_check`，沿 1039 §8 区分）；无方向性读数，停手写审计。

**判决词表（冻结，不许事后新造）**：`confirmed_three_bands`｜`third_band_reversal`
（分形后缀 `single_family_reversed_sparse_8` / `single_family_reversed_sparse_short6` /
`both_families_reversed`）｜`third_band_undecided_sparse_8`｜
`third_band_undecided_sparse_short6`｜`third_band_undecided_both`｜
`apparatus_not_ready`｜`generator_fails_leak_check`｜`floor_not_evaluable`｜
`partial_single_family`（后缀）｜`underpowered_not_refuted`（标注）。
**捕获率趋势词（§6，读数层，永不进 headline）**：`capture_rate_fluctuation`｜
`capture_rate_declining_trend_warning`｜`capture_rate_above_range_excursion`｜
`capture_rate_not_evaluable`。

## 2. 装置与触发器（零改动复用；sha256 锚定）

- **装置 = `scripts/multitrig1039_device.py` 逐字复用，一字不改**（sha256
  `d1bf58b690a0b1b941b39e4b33ce0fed25f9880a7215505cb1b72ce24f39f42f`，docs/1039 §3 锚定值；
  1043 已用同一锚定值复用于盲带；本轮第三带经同一文档化 `band=/stride=` 布局参数传入，
  产物 `provenance.device_sha256` 必须逐位等于锚定值）。触发器 `TriggerAgent`
  （flag `memory_reset_trigger`，默认 `"none"`，本轮值 `"miss3w100|multi2"`）、常数
  K=3（MISS_DROP，`curiosity_exploration.py:67`）、W=100、CONTRA_CLIP=2.0（引擎 `:750`
  字面值）、滞回=双窗清空、动作=`clear_world_content()` 字段集——全部与 docs/1039 §3
  逐字相同，零新自由度。
- **零 src/ 改动、零引擎改动**：`curiosity_exploration.py`、memtrig1035_*、s2hp1033_*、
  multitrig1039_*、blind1043_* 及全部上游脚本一字不动（证据 = C0 三锚点逐位 + L6d 跨装置
  逐位 + pytest exit 0）。
- **无新增 flag**（复用 1039 默认关闭 flag `memory_reset_trigger`，契约 = 默认分支逐位三查）。

## 3. 臂与结构（镜像 1043 Stage B 六格；n=352/格/族）

| 格 | agent | 协议 | 角色 |
|---|---|---|---|
| v015_S | CuriosityAgent(plan=True, marginal_pricing=True, frontier_pick="cells", harvest_first=True) | S | carry 对照 |
| **v015t_S** | 同配置 + `TriggerAgent(memory_reset_trigger="miss3w100\|multi2")` | S | **候选臂（主判臂）** |
| v015r_S | v0.15 配置 + 切换时整体重建（docs/1033 §2.2 逐字） | S | Q2 读数 + **捕获率分母** |
| oracle_S | 全信息短视 oracle（1028/1033/1035/1039 装置逐行复制） | S | headroom 参照，无门 |
| v015_T | carry，静界孪生（相位 0 世界 300 步，无切换） | T | carry 侧孪生 |
| v015t_T | 双信号触发臂，静界孪生 | T | **静界误触发读数**（读数非门） |

- **S 格协议** = 1039/1043 逐字：3 相位 × 100 步，相位 p 世界 = 新鲜
  `transfer_world(family, 相位种子)`，步 100/200 现场换 config，`_remaining` 重建如
  reset()，代理状态跨切换保留（carry）。**T 格** = 相位 0 世界跑满 300 步（零切换）。
- **触发率/误触发/捕获率为一等读数**（任务书指定）：rate_exposed（steps≥101 口径，
  Fraction）+ rate_all 两口径并报；静界误触发 0/352 每族预期、合并 0/1408；捕获率 =
  D_trig.mean / D_q2.mean **在本带内重算**（分母 = 本带 reset−carry，跨带口径不混用）。

## 4. 带号与种子布局（事前写死；落盘前已逐字核对 band 行 + 全库核实）

- **登记段：band_algorithm 轴 offset +5200000 = 5200000–5200979 + 5250000–5250079
  （1060 raw seeds）**。
- **落盘前核对记录（硬规则 8 / 任务书要求「落盘前逐字核对 band_algorithm 行确认未占用」）**：
  auto-state-agi.md `band_algorithm` 行（2026-11-13 05:1x 读到的原文）末句「**下一未分配
  空窗：offset +5200000**（5200000–5200979 + 5250000–5250079；未核实，下线开轮前必核）」
  ——F1 交接 §4 同句（F1 只标注推荐未核实）。本预注册落盘前已做**全库核实**（2026-11-13
  05:1x，词边界 `\b(5200000|5250000)\b` grep）：**docs/（1044 份）、scripts/、configs/、
  registered_configs/、src/ 全部零命中占用声明**；results/ 与 logs/ 的子串命中经逐条
  抽验均为纳秒时间戳（如 1793411520000000000）与浮点尾数（075250000000004）内的巧合子串、
  **非种子占用**；inbox/night_20261112/agentF1_handoff.md 的唯一命中即「下一空窗 +5200000
  起（未核实，下线开轮前必核）」指针本身。**结论：+5200000 段空闲，本轮登记占用。**
  **不触碰**：RSI 轴 2179000–2179999（留 owner）、2188000+（chain 线）、
  原型保留区 3050000–3050199（零使用）、band_rsi 轴 2188000 起（chain）。
- **相位布局（两段仿射，与 1043 同构换基；装置 `phase_seed(seed, phase, band, stride)
  = band + phase*stride + seed` 原式；两族共用 raw 数字，世界以 (family, seed) 双键生成，
  沿 1033 §9）**：
  - **段 A**：band=5200000，stride=**326**，s∈[0,326)：相位 0 = 5200000–5200325、
    相位 1 = 5200326–5200651、相位 2 = 5200652–5200977（978 raw）；
  - **段 B**：band=5250000，stride=**26**，s∈[0,26)（**全局 s = 326–351**）：相位 0 =
    5250000–5250025、相位 1 = 5250026–5250051、相位 2 = 5250052–5250077（78 raw）；
  - **全局 s∈[0,352) × 3 相位**；两段间种子互不重叠（程序验证 injective、全部落在本
    登记段内，run 脚本内建断言）；**段内剩余（不消耗）**：5200978–5200979、
    5250078–5250079（共 4 raw）；
  - **T 格复用相位 0 种子**（s∈[0,352) 的相位 0 世界，零新带消耗）；C0/L6d/oracle 保真
    全部用**已消耗带**（1033 注册带 2170000、1039 带 2177200 段、注册 SEED_BANDS），
    **零新带**。
- **预算与 n 口径（镜像 1043 实测；任务书「n 口径镜像 1043 实测（352 对/族）」逐字执行）**：
  n = **352/格/族**（raw 种子 1060 < 每命 3 相位种子 → 352 命/格；1060 = 326×3 + 26×3 + 4
  剩余；任务书的「3180 命/族」(种子,相位) 槽位口径勘误已在 docs/1043 §4 落盘，本轮沿
  该勘误口径，不再重复降级——本轮种子结构与 1043 完全同构，**无进一步降级**，种子充足
  （352/格/族全额可跑，不存在 1043 那次的 400→352 降级事件；1043 的降级披露格式在
  docs/1043 §4 已入档，本轮引用之）。**MDE（分辨率诚实，硬规则 2 可行性三件套之一）**：
  与 1043 同 n 同结构 ⇒ 预测 95% CI 半宽 **≈ 0.0414（sparse_8）/ 0.0346（short6）**
  （1039 实测 0.0388/0.0325 按 √(400/352) 放大，docs/1043 §4 原式；1043 实测 0.0426/0.0340
  与预测命中——本轮预测沿用，实测将在 docs/1046 对账）。对照已判效应（1039 带 0.1275/0.0600、
  盲带 0.1108/0.0455）：sparse_8 效应为预测半宽 2.7–3.1 倍、short6 为 1.3–1.7 倍——
  **若第三带效应同量级复现，分辨率足以判；short6 若真效应缩水到 <0.035 将判 undecided
  （如实进 `third_band_undecided_sparse_short6`，不追加带）**。
  - 地板：1034/1036/1040/1043 全格最低存活 0.2983（≈6.0 倍地板 1/20），条款照旧兜底
    （§1 floor 条款）；never_ate 全量落盘。
  - 先验与真值距离：触发器只读代理自身经验（1039 §3 信号清单逐字），不读日程/相位/
    config/真值；**零拟合声明**：本轮零新常数、零调参，装置 sha256 锚定复用；
    设计迭代次数 = 0（相对 1039/1043）。

## 5. 泄漏检查 L1–L7（重适配，事前声明；全部程序化；沿 1043 §5 逐字换带）

| # | 检查 | 本轮实现与通过条件 |
|---|---|---|
| L1 | 日程隐藏 | 结构成立（装置侧日程写死；触发器读不到）+ L3/L5 程序断言 |
| L2 | 状态镜像 | 每次切换断言 `_remaining` 键集与逐值 == 新 config 资源表、危害数一致（装置内建断言逐字运行） |
| L3 | obs 字段钉死 | `fields(Observation)` == 七字段，导入期断言 |
| L4 | 确定性 | 每格（族 × 6 格）抽 1 条命共 12 条**按本带 band=/stride= 参数**重跑，JSON 逐位相同 |
| L5 | 相位/日程不可感 | 全部命 `r.info` 键 union 无 `phase/schedule/seed/gamma/switch` 子串；触发臂 fire 记账 `rule` 恒为常量串；fire 记账 a_satisfied/b_satisfied 与窗计数一致（全量复核） |
| **L6（L6r + L6d）** | 配对/契约合法性 | **L6r**：(a) 非早期触发命 digest100 逐位相同（早期 fire ≤100 如实列豁免）；(b) 全部触发命动作摘要前缀 [0, 首火] 与 carry 逐位相同；(c) 触发命**群体** post-fire 分流（1039 r1→r2 冻结口径：population 分流 + 终末静息例外 + 未分类逐命如实列清单，不判失败）+ reset≡carry digest100 逐位。**L6d**（默认分支契约三查）：`TriggerAgent(flag="none")` vs `CuriosityAgent` 同世界进程内逐位（10 命 × 2 族，1033 已消耗带）+ 本装置 v015_S ≡ `memtrig1035_device` v015_S ≡ `s2hp1033_device` v015_S（1033 注册带 2170000 抽样 s∈[0,10) × 2 族，剥离 `digest_all` 键口径，1035 §13 先例） |
| L7 | 发生器保真 | 每次 (a) 重算 `transfer_world(family, phase_seed)` 两次逐字段相等断言 + `__module__` 断言；(b) 成分清单落盘（`_world_digest`）；(c) 产物记 `perturbations.py` sha256。T 格记录 config 摘要（经 switches==0 合法性覆盖） |

**P0 装置门**（任一不过 ⇒ 停手写审计，判决 `apparatus_not_ready` / 泄漏类
`generator_fails_leak_check`，不产生方向性读数）：
P0.1–P0.7 = L1–L7；P0.8 = oracle 保真（4 条静态命逐位，`multitrig1039_device.oracle_faithfulness`
在已消耗 1039 带相位 0 种子上重证）；P0.9 = 接线（v015_S blocks>0、v015t_S blocks>0；
S 格 fire 总数不作 P0 门——0 fire 是剂量结果不是装置故障，0 fire 走
`third_band_undecided_*` 的剂量读法并在 note 记 dose_zero_fires 形态，沿 1043 §5 P0.9 边界声明）；
P0.10 = 命合法性（S 格 switches 对步数、T 格 switches==0、无 steps>300；v015r 清单完整 +
能量连续；v015t 触发记账完整性：fire 步 < 命步数、fire 时 `a_satisfied or b_satisfied`、
`rule` == 触发器名、ledger 条数 == trig_fired_total）；P0.11 = C0 独立产物
（三锚点逐位 + 默认分支逐位三查 + oracle 保真，见 §7）+ **pytest exit 0 一次**
（timeout 600000，日志 `logs/arb1045_pytest.log`）。

## 6. 一等读数与捕获率趋势判定规则（事前冻结；全部沿 1043 §6 口径 + 任务书新增规则）

1. **触发率**（本带 v015t_S）：rate_exposed = 触发过命 / steps≥101 命（**Fraction**，
   1035 §7 逐字）+ rate_all，两口径并报。
2. **静界误触发**（v015t_T）：触发命数 / 命数，**预期 0/352（每族每格）；两族合并 0/1408**。
   本轮**是读数不是门**（≤5/400 门已在 1039 带立过并全过）；若非零，作为一等警报如实入
   docs/1046（不是判据触发词，但须逐命列清单）。
3. **Q2 复现**：D_q2 = alive(v015r_S) − alive(v015_S) 每族配对 CI + 族词（跨带一致性描述，
   与 1034 的 +0.2250/+0.1187、1040 的 +0.2275/+0.0825、1044 的 +0.2188/+0.1080 并列，
   不设门）。
4. **捕获率**（本带内重算）= D_trig.mean / D_q2.mean（每族；分母 ≤0 记 null）。
5. **捕获率跨带趋势判定规则（事前冻结——任务书原文规则，本轮补齐穷尽分支与 null 处理；
   判定全部程序化、Fraction、基于 4 位舍入值；产物三带读数来源 = 前两带各自 judgement
   产物 `capture_rate_trigger_over_reset` 字段（`results/multitrig1039_judgement.json`、
   `results/blind1043_judgement.json`）+ 本带 judge 产物，不手抄、不心算）**：
   记 cap₁ = 1039 带捕获率（band 1）、cap₂ = 盲带捕获率（band 2）、cap₃ = 本带捕获率
   （band 3，带内重算）；两带均值 mean₂ = (cap₁+cap₂)/2、两带极差 range₂ = |cap₁−cap₂|
   （带序按时间：1039 → 盲带 → 本带）。每族独立判：
   - 若 cap₃ 为 null（分母 ≤0）⇒ 词 `capture_rate_not_evaluable`（如实记，不设门）；
   - 若 |cap₃ − mean₂| < range₂ ⇒ 词 **`capture_rate_fluctuation`**（波动量级——
     任务书第一分支）；
   - 否则若**单调递减**（cap₁ > cap₂ > cap₃，严格）**且** cap₃ < mean₂ − range₂ ⇒ 词
     **`capture_rate_declining_trend_warning`**（递减趋势警示——任务书第二分支；
     **只记录不设门、不进判决词、不改变任何门**，防事后解释）；
   - 否则（第三带高于均值超出极差，非递减形态）⇒ 词
     **`capture_rate_above_range_excursion`**（如实记录）。
   四词穷尽互斥；趋势词无论何值**不构成对主门的任何输入**（主门只看 D_trig CI）。
6. **三带池化（附加记录，描述性；次级队列 S1）**：D_trig 池化 = 1039 带 s∈[0,400) 配对差
   （从 `results/multitrig1039_main.json` seed_rows 逐种子重算）+ 盲带 352 配对差
   （`results/blind1043_main.json`）+ 本带 352 配对差，每族 1104 对，同 bootstrap 惯例
   （B=10000、`default_rng(20261113)` 新实例、Fraction 记录）；**只记录不判门**
   （沿 1043 §8 池化纪律）。
7. meals 配对差、meals_per_phase 塌陷对照、oracle−v0.15（无门参照）、A/B 通道归因
   （fire 计 a-only/b-only/both）、首火时机分布（滞后 = 首火 − 前一切换步）、
   触发命内配对（trig−carry 存活正/负/平 + 起餐差）——全部沿 1043 §6.6 口径。

## 7. C0 与执行清单（本文落盘后按序）

1. **脚本（scripts 层；multitrig1039_* / blind1043_* 与其上游全部一字不动）**，全部由
   blind1043_* 复制再改（换带号/换产物名/换判据；装置 sha256 断言原样保留）：
   - `arb1045_c0.py`（源 `blind1043_c0.py`）：三锚点逐位（C0a v0.14 = 57/16 = 3.5625、
     C0b v0.15 = 77/20 = 3.8500、C0c v0.11 = 241/80 = 3.0125，注册带重跑零新带）+
     **默认分支逐位三查**（L6d，§5）+ **oracle 保真 4/4** → `results/arb1045_c0.json`；
   - `arb1045_run.py`（源 `blind1043_run.py`）：断言装置 sha256、断言 docs/1045 已落盘、
     断言 `arb1045_c0.json` pass、断言 `--pytest-exit 0`；两段布局任务表（§4）；
     L1–L7 + L6r + 合法性（P0.9/P0.10 口径 §5）→ `results/arb1045_main.json`
     （refuse-overwrite，r1→r2 纪律照旧）；
   - `arb1045_judge.py`（源 `blind1043_judge.py`）：P0 判 + **主门（§1 判决树）** +
     一等读数（§6，含捕获率趋势四词 + 三带池化）→ `results/arb1045_judgement.json`；
   - `arb1045_doccheck.py`（源 `blind1043_doccheck.py` 改文档名）：docs/1046 全部小数
     对产物核对，逐项命中才收工。
2. **顺序**：C0（含 L6d 三查 + oracle 保真）+ pytest（一次 exit 0，timeout 600000）⇒
   Stage B 正式测量 ⇒ 判门 ⇒ docs/1046 ⇒ doccheck ⇒ 交接
   （inbox/night_20261112/agentG1_handoff.md：判决、第三带两族数字、三带汇总表、
   捕获率趋势判定、消耗段、拟议状态行、遗留、若三带全正则含机制重审无/采纳草案
   证据状态段更新）⇒ auto-state-agi.md 更新。
3. **契约声明**：零引擎改动、零 src/ 改动；无新增 flag（§2 说明）；`curiosity_exploration.py`
   默认值一字不改（J0 锚点不动）。
4. `results/` 只追加，产物前缀 `results/arb1045_*`；不装依赖；**Pool(3)**（任务书指定，
   另有 G2 并行在跑；AC922 未调用，workers ≤6）；日期全部真实（2026-11-13）。
5. **词表**：`arb1045` 进 `configs/axisA_question_vocabulary.json`（append-only，anchor 300
   复用；comparison = `{arm: "S_phase_replacement_fresh", control: "carry_within_S",
   anchor: 300, question_id: "arb1045"}`）；registry 缺口沿 1033/1034/1035/1039/1043 先例
   记入交接（owner 处置）。
6. **时间与截止纪律**：值班窗口至 2026-11-13 06:30 硬截止；若 06:30 时任何一步未完成，
   停手写交接（完成到哪一步写到哪一步），**已消耗的带段在交接中如实登记、未消耗部分
   在 band 行注明**；**绝不越过 06:30 开新计算**。

## 8. 边界（本轮不主张什么）

- `confirmed_three_bands` 覆盖「机制类在三条独立带（2177200 / 5100000 / 5200000 段）上
  判正」，**仍不等于采纳**：采纳须 owner 追认流程 + v0.16 采纳预注册（硬规则 1；F1 交接
  §A 草案只草案不执行——本轮 S3 仅在其「证据状态」段追加三带读数，不动采纳流程本身）。
- `third_band_undecided_*` / `third_band_reversal` 的语义 = **「第三带未能复现/未能确立/反向」**，
  与 1029/1032/1043 同账：**不改 docs/1039/1040/1043/1044 原文**（硬规则 4）；反转触发
  **机制重审请求**（写交接、留 owner），本轮不做重审本身。
- 本轮不改 v0.15 推荐地位、不动任何默认值；B 只对 resources（hazards 不入证据，1039 §3
  声明）；不外推 7 世界带、衰减装置、补货装置。
- 捕获率趋势词（§6.5）是**读数层记录**，「递减趋势警示」不设门、不进判决、不构成
  撤回依据（防事后解释——本轮判据冻结即为此目的）；三带池化（§6.6）是**描述性附加记录**，
  三带独立性叙事只在族级 D_trig 门上成立，池化 CI 不用于确立。
- 若 owner 对 +5200000 段另有安排：本预注册落盘即登记占用，任何冲突以台账为准、停手报告。
