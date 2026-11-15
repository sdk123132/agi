# 1043 预注册（新机制线 v0.16 候选第三轮 / 盲带确认轮，Agent F1）：双信号触发遗忘 `miss3w100|multi2` 独立新带确认——两族 D_trig 配对 CI 排 0 为正 ⇒ `confirmed_two_bands`；任一族不排 0 或反向 ⇒ `confirmation_collapsed`；合并两带读数作附加记录

- 日期：2026-11-13（04:3x 本机时钟，真实日期，硬规则 7；本文落盘于本带（5100000 起）任何世界开跑之前）
- 线：**新机制线（F1 末班，Agent F1）**——执行与结果写 docs/1044
- 授权链：owner 决定台账 D-2026-11-12-03（夜间自主推进 + 烧法指令）；任务书（协调者 2026-11-13
  凌晨 4:2x）指定执行 **E1 交接 §S3 盲带确认预注册草案**（inbox/night_20261112/agentE1_handoff.md），
  判据沿草案**一字不改**，由本文冻结为可执行形式。值班窗口至 2026-11-13 06:30（预注册落盘后方可开带）。
- 被确认对象：docs/1039/1040 的 `candidate_established_single_band`（带 2177200 Stage B 两族
  D_trig +0.1275 [0.09,0.1675] / +0.0600 [0.0275,0.0925]）。**硬规则 3：单带阳性不确立**；
  1027→1029（单带 CI 下界薄的确认轮假阳性）与 docs/1032（方向反转）是本轮判决词表的诚实模板。

---

## 0. 一句话

在被确认轮（docs/1039/1040）**完全不可见的新独立带**（band_algorithm 轴 offset +5100000）上，
用**逐字复用**的 docs/1039 装置（sha256 锚定复用，零改动）重跑镜像 1039 Stage B 的六格测量；
判据只看两族 **D_trig = alive(v015t_S) − alive(v015_S)** 同种子配对 bootstrap 95% CI
（B=10000、seed=20261113、Fraction 判）：**两族均排 0 为正 ⇒ `confirmed_two_bands`**；
**任一族不排 0（undecided）或反向（negative）⇒ `confirmation_collapsed`**（分形如实分报：
两族全塌 / 单族塌）；装置问题 ⇒ `apparatus_not_ready`。合并读数（1039 带 + 盲带两带池化）
作为**附加记录**（描述性，不设门）。

## 1. 门（事前冻结；沿 E1 草案 §S3 一字不改，补齐穷尽分支）

**主门（headline，每族独立判）**：D_trig 配对 bootstrap 95% CI（B=10000、
`numpy.random.default_rng(20261113)`、固定 2000-rep 块、百分位 docs/1022 §5 0-based round、
CI 端点 4 位舍入后 `Fraction(str(·))` 参与门槛）：
- 族词：CI 下界 > 0 ⇒ `trig_helps`；上界 < 0 ⇒ `trig_hurts`；否则 `trig_undecided`
  （|mean| < 1/25 时附 `underpowered_not_refuted` 标注）。
- **两族均 `trig_helps` ⇒ 总判决 `confirmed_two_bands`**（确立；v0.16 候选升级为两带确立，
  采纳仍须 owner 追认流程，硬规则 1）。
- **任一族非 `trig_helps` ⇒ 总判决 `confirmation_collapsed`**，**分形如实分报**：
  - 两族皆非 helps ⇒ 分形 **`both_families_collapse`**（逐族记失败模态：undecided / reversed）；
  - 恰一族 helps、另一族失败 ⇒ 分形 **`single_family_collapse`**（记哪族、何种模态）；
  - 失败模态细分：`undecided`（CI 跨 0）/ `reversed`（CI 全负）/ `dose_zero_fires`
    （盲带 S 格 0 次 fire 且静界 0 火——机制剂量的极端塌法，见 §6 与 P0.9 的边界声明）。
  **塌即如实报塌，不许合并报喜，不许追加带、不许改阈值重跑**（1029/1032 先例；任务原文）。
- 装置门任一失败（§7 P0）⇒ 总判决 **`apparatus_not_ready`**（泄漏类失败 ⇒
  `generator_fails_leak_check`，沿 1039 §8 区分）；无方向性读数，停手写审计。

**地板条款（沿 1039 §8 逐字）**：任何 (格, 族) 存活 ≤ 1/20 ⇒ 该格记 `floor_not_evaluable`，
依赖它的门只在可评族上判，总判决加 **`partial_single_family` 后缀**（若地板删去一族，
「两族均 helps」退化为「可评族 helps」并在 note 里如实记 floor_censored）。
never_ate > 半数的格只记不判。

## 2. 装置与触发器（零改动复用；sha256 锚定）

- **装置 = `scripts/multitrig1039_device.py` 逐字复用，一字不改**（sha256
  `d1bf58b690a0b1b941b39e4b33ce0fed25f9880a7215505cb1b72ce24f39f42f`，docs/1039 §3 锚定值；
  盲带产物 `provenance.device_sha256` 必须逐位等于它）。触发器 `TriggerAgent`
  （flag `memory_reset_trigger`，默认 `"none"`，本轮值 `"miss3w100|multi2"`）、常数
  K=3（MISS_DROP，`curiosity_exploration.py:67`）、W=100、CONTRA_CLIP=2.0（引擎
  `:750` 字面值）、滞回=双窗清空、动作=`clear_world_content()` 字段集——全部与 docs/1039 §3
  逐字相同，零新自由度。带布局经 `phase_seed/run_life` 既有的 **band=/stride= 参数**传入
  （该参数在装置 docstring 中明示为布局灵活性接口，1039 曾用它做 1033 带的 L6d 检查）——
  **不是装置修改**。
- **零 src/ 改动、零引擎改动**：`curiosity_exploration.py`、memtrig1035_*、s2hp1033_*、
  multitrig1039_* 及全部上游脚本一字不动（证据 = C0 三锚点逐位 + L6d 跨装置逐位 + pytest exit 0）。
- **新 flag 契约测试说明**：本轮**不新增 flag**（复用 1039 的默认关闭 flag 与其契约），
  契约 = 默认分支逐位三查（§7 C0/L6d）——沿任务书「新 flag 沿用 1039 的默认关闭契约测试
  （不新增则说明）」本条即为该说明。

## 3. 臂与结构（镜像 1039 Stage B 六格；n=352/格/族）

| 格 | agent | 协议 | 角色 |
|---|---|---|---|
| v015_S | CuriosityAgent(plan=True, marginal_pricing=True, frontier_pick="cells", harvest_first=True) | S | carry 对照 |
| **v015t_S** | 同配置 + `TriggerAgent(memory_reset_trigger="miss3w100\|multi2")` | S | **候选臂（主判臂）** |
| v015r_S | v0.15 配置 + 切换时整体重建（docs/1033 §2.2 逐字） | S | Q2 读数 + **捕获率分母** |
| oracle_S | 全信息短视 oracle（1028/1033/1035/1039 装置逐行复制） | S | headroom 参照，无门 |
| v015_T | carry，静界孪生（相位 0 世界 300 步，无切换） | T | carry 侧孪生 |
| v015t_T | 双信号触发臂，静界孪生 | T | **静界误触发读数**（本轮是读数非门） |

- **任务书「三臂 + T 静界孪生」与「捕获率重算」的偏差披露（发生在任何新带世界开跑前）**：
  捕获率 = D_trig.mean / D_q2.mean 的分母是 **reset−carry**（1039 §8 一等读数定义）；
  三臂（无 v015r_S）无法在盲带内重算捕获率。故本轮镜像 1039 Stage B **完整六格**
  （加回 v015r_S），多花的只是机时（约 +700 命 ≈ 10s），**带消耗与布局不受影响**
  （reset 臂复用同种子世界）。此为对任务书臂清单的唯一偏离，理由即「捕获率重算」这个
  任务书自己的一等读数。
- **S 格协议** = 1039 逐字：3 相位 × 100 步，相位 p 世界 = 新鲜 `transfer_world(family, 相位种子)`，
  步 100/200 现场换 config，`_remaining` 重建如 reset()，代理状态跨切换保留（carry）。
  **T 格** = 相位 0 世界跑满 300 步（零切换）。

## 4. 带号与种子布局（事前写死；落盘前已逐字核对 band 行）

- **登记段：band_algorithm 轴 offset +5100000 = 5100000–5100979 + 5150000–5150079（1060 raw seeds）**。
  **落盘前核对记录（硬规则 8 / 任务书要求）**：auto-state-agi.md `band_algorithm` 行原文
  「**下一未分配空窗：offset +5100000**（5100000–5100979 + 5150000–5150079；A3 交接提示此为
  未核实推荐，下线开轮前必核）」；本预注册落盘前已做全库核实：**docs/ 全部 1042 份、configs/、
  registered_configs/、scripts/、src/、results/（词边界 grep）零命中 5100000/5150000 段的
  任何占用声明**；inbox/night_20261112/night_audit_report.md 审计行与 agentA3_handoff.md §3
  与该行一致（A3 自己标注「未核实，下线开轮前必须核」——本条即该核实的落盘留痕）。
  **不触碰**：RSI 轴 2179000–2179999（留给 owner 处置）、2188000+（chain 线）、
  原型保留区 3050000–3050199（零使用）。
- **相位布局（两段仿射，装置 `phase_seed(seed, phase, band, stride) = band + phase*stride + seed`
  原式；两族共用 raw 数字，世界以 (family, seed) 双键生成，沿 1033 §9）**：
  - **段 A**：band=5100000，stride=**326**，s∈[0,326)：相位 0 = 5100000–5100325、
    相位 1 = 5100326–5100651、相位 2 = 5100652–5100977（978 raw）；
  - **段 B**：band=5150000，stride=**26**，s∈[0,26)（**全局 s = 326–351**）：相位 0 =
    5150000–5150025、相位 1 = 5150026–5150051、相位 2 = 5150052–5150077（78 raw）；
  - **全局 s∈[0,352) × 3 相位**；两段间种子互不重叠（已程序验证 injective、全部落在本登记段内）；
  - **段内剩余（不消耗）**：5100978–5100979、5150078–5150079（共 4 raw）；
  - **T 格复用相位 0 种子**（s∈[0,352) 的相位 0 世界，零新带消耗）；smoke/L6d/C0/
    oracle 保真全部用**已消耗带**（1033 注册带 2170000、1039 带 2177200 段、注册 SEED_BANDS），
    **零新带**。
- **预算与降级（任务书要求「逐字核对 + 不足诚实降级 + 给 MDE + 不中途加带」）**：
  - **n = 352 / 格 / 族**（1039 Stage B 为 400）：raw 种子 1060 < 1039 的 1800，
    每条命占 3 个相位种子，故 1060 只够 352 条命/格（1060 = 326×3 + 26×3 + 4 剩余）。
    任务书的「1060 种子 × 3 相位 = 3180 命/族」把 (种子, 相位) 槽位当成了命数；在 1039 Stage B
    的实测结构（**一条命 = 一个 s 值，内部跨 3 个相位种子**；命/族 = s 数 × 格数）下，
    本带可承载的是 **352/格/族、2112 命/族、6 格 × 2 族 = 4224 命**（1039 为 4800）。
    **这是本轮的诚实降级，按任务书条款披露于预注册、不中途加带。**
  - **MDE（分辨率诚实，硬规则 2 可行性三件套之一）**：以 1039 实测半宽为尺度
    （n=400：sparse_8 0.0388、short6 0.0325），配对差半宽按 √(400/352) 放大：
    **预测 95% CI 半宽 ≈ 0.0414（sparse_8）/ 0.0346（short6）**；按 docs/1042 口径
    （MDE95 = 2×MDE50）**MDE50 ≈ 0.0211 / 0.0177**。对照 1039 实测效应
    （0.1275 / 0.0600）：sparse_8 效应为预测半宽的 3.1 倍、short6 为 1.7 倍——
    **若两带效应同量级复现，本轮分辨率足以判；short6 若真效应缩水到 <0.035 将判
    undecided（如实进 `confirmation_collapsed` 的 undecided 模态，不追加带）**。
  - 地板：1034/1036/1040 全格最低存活 0.2956（≈5.9 倍地板 1/20），条款照旧兜底
    （§1 floor 条款）；never_ate 全量落盘。
  - 先验与真值距离：触发器只读代理自身经验（1039 §3 信号清单逐字），不读日程/相位/config/真值；
    装置侧真值依赖只有 L2 镜像断言 + L7 config 相等断言（均程序化）；**零拟合声明**：
    本轮零新常数、零调参，装置 sha256 锚定复用；设计迭代次数 = 0（相对 1039）。

## 5. 泄漏检查 L1–L7（重适配，事前声明；全部程序化）

| # | 检查 | 本轮实现与通过条件 |
|---|---|---|
| L1 | 日程隐藏 | 结构成立（装置侧日程写死；触发器读不到——1039 §3 信号清单无日程量）+ L3/L5 程序断言 |
| L2 | 状态镜像 | 每次切换断言 `_remaining` 键集与逐值 == 新 config 资源表、危害数一致（装置内建断言逐字运行） |
| L3 | obs 字段钉死 | `fields(Observation)` == 七字段，导入期断言 |
| L4 | 确定性 | 每格（族 × 6 格）抽 1 条命共 12 条**按本带 band=/stride= 参数**重跑，JSON 逐位相同 |
| L5 | 相位/日程不可感 | 全部命 `r.info` 键 union 无 `phase/schedule/seed/gamma/switch` 子串；触发臂 fire 记账 `rule` 恒为常量串；fire 记账 a_satisfied/b_satisfied 与窗计数一致（全量复核） |
| **L6（L6r + L6d）** | 配对/契约合法性 | **L6r**：(a) 非早期触发命 digest100 逐位相同（早期 fire ≤100 如实列豁免）；(b) 全部触发命动作摘要前缀 [0, 首火] 与 carry 逐位相同；(c) 触发命**群体** post-fire 分流（1039 r1→r2 冻结口径：population 分流 + 终末静息例外 + 未分类逐命如实列清单，不判失败）+ reset≡carry digest100 逐位。**L6d**（默认分支契约三查，E1 口径）：`TriggerAgent(flag="none")` vs `CuriosityAgent` 同世界进程内逐位（10 命 × 2 族，1033 已消耗带）+ 本装置 v015_S ≡ `memtrig1035_device` v015_S ≡ `s2hp1033_device` v015_S（1033 注册带 2170000 抽样 s∈[0,10) × 2 族，剥离 `digest_all` 键口径，1035 §13 先例） |
| L7 | 发生器保真 | 每次 (a) 重算 `transfer_world(family, phase_seed)` 两次逐字段相等断言 + `__module__` 断言；(b) 成分清单落盘（`_world_digest`）；(c) 产物记 `perturbations.py` sha256。T 格记录 config 摘要（经 switches==0 合法性覆盖） |

**P0 装置门**（任一不过 ⇒ 停手写审计，判决 `apparatus_not_ready` / 泄漏类
`generator_fails_leak_check`，不产生方向性读数）：
P0.1–P0.7 = L1–L7；P0.8 = oracle 保真（4 条静态命逐位，`multitrig1039_device.oracle_faithfulness`
在已消耗 1039 带相位 0 种子上重证）；P0.9 = 接线（v015_S blocks>0、v015t_S blocks>0；
**注意边界：S 格 fire 总数不作 P0 门**——触发器只读自身证据、与带号无关，0 fire 是剂量结果
不是装置故障，0 fire 走 §1 的 `dose_zero_fires` 模态；blocks 是装置接线证据）；P0.10 = 命合法性
（S 格 switches 对步数、T 格 switches==0、无 steps>300；v015r 清单完整 + 能量连续；
v015t 触发记账完整性：fire 步 < 命步数、fire 时 `a_satisfied or b_satisfied`、
`rule` == 触发器名、ledger 条数 == trig_fired_total）；P0.11 = C0 独立产物
（三锚点逐位 + 默认分支逐位三查 + oracle 保真，见 §7）+ **pytest exit 0 一次**
（timeout 600000，日志 `logs/blind1043_pytest.log`）。

## 6. 一等读数（必须报，非门；全部沿 1039 §8 口径）

1. **触发率**（盲带 v015t_S）：rate_exposed = 触发过命 / steps≥101 命（**Fraction**，1035 §7 逐字）
   + rate_all，两口径并报。
2. **静界误触发**（v015t_T）：触发命数 / 命数，**预期 0/352（每族每格）；两族合并 0/1408**。
   本轮**是读数不是门**（1039 已把 ≤5/400 立为门并全过）；若非零，作为一等警报如实入
   docs/1044（不是塌陷判据，但须逐命列清单）。
3. **Q2 复现**：D_q2 = alive(v015r_S) − alive(v015_S) 每族配对 CI + 族词（跨带一致性描述，
   与 1034 的 +0.2250/+0.1187、1040 的 +0.2275/+0.0825 并列，不设门）。
4. **捕获率** = D_trig.mean / D_q2.mean（每族；分母 ≤0 记 null）——任务书要求的重算读数。
5. **两带池化（附加记录，描述性）**：D_trig 池化 = 1039 带 s∈[0,400) 配对差（从
   `results/multitrig1039_main.json` seed_rows 逐种子重算）+ 盲带 352 配对差，每族 752 对，
   同 bootstrap 惯例（B=10000、`default_rng(20261113)` 新实例、Fraction 记录）；**只记录不判门**。
6. meals 配对差、meals_per_phase 塌陷对照、oracle−v0.15（无门参照）、A/B 通道归因
   （fire 计 a-only/b-only/both）、首火时机分布（滞后 = 首火 − 前一切换步，S1 切片输入）、
   触发命内配对（trig−carry 存活正/负/平 + 起餐差）。

## 7. C0 与执行清单（本文落盘后按序）

1. **脚本（scripts 层；multitrig1039_* 与其上游全部一字不动）**，全部由 multitrig1039_* 复制再改：
   - `blind1043_c0.py`（源 `multitrig1039_c0.py` + smoke 的 L6d 三查段 + oracle 保真）：
     三锚点逐位（C0a v0.14 = 57/16 = 3.5625、C0b v0.15 = 77/20 = 3.8500、C0c v0.11 = 241/80
     = 3.0125，注册带重跑零新带）+ **默认分支逐位三查**（L6d，§5）+ **oracle 保真 4/4**
     → `results/blind1043_c0.json`；
   - `blind1043_run.py`（源 `multitrig1039_run.py`）：断言装置 sha256、断言 docs/1043 已落盘、
     断言 `blind1043_c0.json` pass、断言 `--pytest-exit 0`；两段布局任务表；L1–L7 + L6r +
     合法性（P0.9/P0.10 口径 §5）→ `results/blind1043_main.json`（refuse-overwrite，
     r1→r2 纪律照旧）；
   - `blind1043_judge.py`（源 `multitrig1039_judge.py`）：P0 判 + **主门（§1 判决树）** +
     一等读数（§6，含池化）→ `results/blind1043_judgement.json`；slices 并入 judge
     （本轮无 A-only 配对重跑切片，理由：A-only vs dual 的 B 通道贡献已在 1039 带
     用已消耗种子配对证明（docs/1040 §4），盲带轮的机制切片按任务书 S1 = 捕获率 + 触发时机
     分布，judge 内直接产出）；
   - `blind1043_doccheck.py`（源 `multitrig1039_doccheck.py` 改文档名）：docs/1044 全部小数
     对产物核对（模仿 `_rho1021_doccheck.py` 纪律），逐项命中才收工。
2. **顺序**：C0（含 L6d 三查 + oracle 保真）+ pytest（一次 exit 0，timeout 600000）⇒
   Stage B 正式测量 ⇒ 判门 ⇒ docs/1044 ⇒ doccheck ⇒ 交接
   （inbox/night_20261112/agentF1_handoff.md：判决、两族数字、合并读数、消耗段、拟议状态行、
   遗留）⇒ auto-state-agi.md 更新。
3. **契约声明**：零引擎改动、零 src/ 改动；无新增 flag（§2 说明）；`curiosity_exploration.py`
   默认值一字不改（J0 锚点不动）。
4. `results/` 只追加，产物前缀 `results/blind1043_*`；不装依赖；**Pool(3)**（本机独占本轮，
   无并行代理；AC922 永久禁用不得调用，workers ≤6）；日期全部真实（2026-11-13）。
5. **词表**：`blind1043` 进 `configs/axisA_question_vocabulary.json`（append-only，anchor 300
   复用；comparison = `{arm: "S_phase_replacement_fresh", control: "carry_within_S",
   anchor: 300, question_id: "blind1043"}`）；registry 缺口沿 1033/1034/1035/1039 先例记入交接。
6. **判决词表（冻结，不许事后新造）**：`confirmed_two_bands`｜`confirmation_collapsed`
   （分形后缀 `both_families_collapse` / `single_family_collapse`；失败模态
   `undecided` / `reversed` / `dose_zero_fires`）｜`apparatus_not_ready`｜
   `generator_fails_leak_check`｜`floor_not_evaluable`｜`partial_single_family`（后缀）｜
   `underpowered_not_refuted`（标注）。相对 E1 草案的扩充只有穷尽分支与模态细分（§1），
   门方向与草案一字不差。

## 8. 边界（本轮不主张什么）

- `confirmed_two_bands` 覆盖「机制类在两条独立带上判正」，**仍不等于采纳**：采纳须 owner
  追认流程 + v0.16 采纳预注册（硬规则 1；S1 草案只在 confirmed 时写出，不执行不采纳）。
- `confirmation_collapsed` 的语义 = **「机制类在盲带上未能复现」**，与 1029/1032 同账：
  撤回对象是 docs/1040 的确立含义（单带判出），**不改 1039/1040 原文**（硬规则 4），负结果
  与机制诊断写 docs/1044 与交接。
- 本轮不改 v0.15 推荐地位、不动任何默认值；B 只对 resources（hazards 不入证据，1039 §3 声明）；
  不外推 7 世界带、衰减装置、补货装置。
- 池化读数（§6.5）是**描述性附加记录**，两带独立性叙事只在族级 D_trig 门上成立，池化 CI
  不用于确立（预注册即声明，防事后挑读数）。
- 若 owner 对 +5100000 段另有安排：本预注册落盘即登记占用，任何冲突以台账为准、停手报告。
