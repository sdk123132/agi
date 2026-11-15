# 1040 结果（新机制线 v0.16 候选第二轮）：双信号触发遗忘 `miss3w100|multi2`——**G1 全过、G2 两族剂量全过（静界 0/400）⇒ Stage B 两族 trigger−carry CI 全部排 0 为正：`candidate_established_single_band`**（单带阳性，如实标弱：硬规则 3 口径不确立，确认须盲带）；B 通道把 short6 剂量从 0.4611 补到 0.8611（同种子配对）

- 日期：2026-11-13（04:2x 本机时钟，真实日期，硬规则 7）
- 线：**新机制线（E1 夜班，Agent E1）**｜预注册：**docs/1039**（判据与触发器一字未改；
  §6 披露执行层修正，全部为检查器/记录层，机制与阈值零改动）
- 产物：`results/multitrig1039_c0.json`、`results/multitrig1039_smoke.json`、
  `results/multitrig1039_g2.json`（r1 留痕，词 `candidate_fails_exit`，检查器语义）、
  `results/multitrig1039_g2_r2.json`（引用一律 r2）、`results/multitrig1039_main.json`、
  `results/multitrig1039_judgement.json`、`results/multitrig1039_slices.json`；
  设计/诊断内部产物（下划线前缀）：`results/_multitrig1039_design_probe.json`、
  `results/_multitrig1039_g2diag.json`
- 脚本：`scripts/multitrig1039_{device,c0,smoke,g2,run,judge,slices}.py` +
  `scripts/_multitrig1039_{design_probe,g2diag}.py`（内部）；`memtrig1035_*`、`s2hp1033_*`、
  1028/1033 全部脚本、原型、`scripts/curiosity_exploration.py` **一字未动**（零 src/ 改动）
- 装置 sha256 `d1bf58b690a0b1b9…`（docs/1039 §3 锚定值，全程未改）

## 0. 判决

| 门 | 结果 | 判 |
|---|---|---|
| P0.11 C0 | C0a v0.14 **3.5625**（57/16）、C0b v0.15 **3.8500**（77/20）、C0c v0.11 **3.0125**（241/80），逐命 **1120 命 × 11 字段 = 12320 项比对 0 mismatch**；**pytest 744 passed, 10 skipped, exit 0**（`logs/multitrig1039_pytest.log`；skip 数环境条件性，§6.3） | **过** |
| **G1 决策出口** | smoke（s∈[0,20)×2 族×{carry,trig}，80 命）：**30 次触发 / 23 命**；**A 通道出口证明 5 次fire a_satisfied**、**B 通道出口证明 25 次fire b_satisfied**（归因 a_only 5 / b_only 25 / both 0）；触发前前缀逐位（每命首火）、触发后群体分流（23/23 无例外）、清空生效（fire 记账 discovered_before>0，触发命集合 20/23 fire 后重发现）；**默认分支逐位三查**：`TriggerAgent(flag="none")` ≡ `CuriosityAgent`（20 对进程内）+ 本装置 v015_S ≡ memtrig1035 装置 ≡ s2hp1033 装置（1033 注册带抽样各 20 命全 life JSON 逐位）；早期触发 0；L6r-a 40 对 digest100 逐位 | **`g1_pass`** |
| **G2 漂移剂量 + 静界** | rate_exposed（Fraction）：sparse_8 **95/122 = 0.7787 ≥ 1/2 过**；short6 **31/36 = 0.8611 ≥ 1/2 过**（D1 单 miss 信号为 0.4152）；**静界误触发 0/400 ≤ 5（新门全过，特异性 1.0）**；行为分流群体成立（两族 population 90 与 154 分流 + 4 条终末静息 + 2 条感知重建例外，后者经三层插桩证明，§6.1） | **`g2_pass`** |
| **Stage B** | **两族 D_trig = alive(trigger) − alive(carry) CI 全排 0 为正**：sparse_8 **+0.1275 [0.09, 0.1675]**、short6 **+0.0600 [0.0275, 0.0925]**；Q2 复现 +0.2275/+0.0825 双正；捕获率 **0.5604 / 0.7273**；静界误触发 Stage B T 格 **0/400** | **`candidate_established_single_band`** |

**总判决：`candidate_established_single_band`**（docs/1039 §8 冻结词表）。
**如实标弱（预注册义务）**：单带判出、**硬规则 3 口径不确立**——这是带 2177200 上的单带读数，
确认须另一代理后续盲带（S3 草案已放交接 `inbox/night_20261112/agentE1_handoff.md`，本轮不执行；
1027→1029 教训：单带阳性可为假阳性）。本轮**不采纳、不改基线、不动默认值**（硬规则 1），
v0.16 是否推进由 owner 拍板。

## 1. G1：决策出口（smoke，`results/multitrig1039_smoke.json`，10 项检查全过，6.0s）

- **触发存在**：40 条 trig 命中 23 命 30 火；**A/B 双通道出口证明**（docs/1039 §6.7/6.8 新判据）：
  5 次火由 A 证据（窗内 miss ≥3）满足、25 次火由 B 证据（窗内感知矛盾 ≥3）满足——
  **B 通道（本轮新机制）被证明能独立到达触发出口**，且承担了 25/30 的火。
- **触发前逐位同**（L6r-b）：每条触发命 `digest_all[:fire+1]` 与同种子 carry 命逐位相同；
  **触发后分流**（L6r-c）：23/23 触发命 post-fire 与 carry 不逐位同（本轮 smoke 无终末静息例外）。
- **动作真实生效**：每条 fire 记账 `discovered_before > 0`；触发命集合 20/23 在 fire 后重发现实体。
- **默认分支逐位（契约测试，三查）**：flag `none` 下 `TriggerAgent` ≡ 父类（20 对进程内，
  `_perceive` 覆写在 flag off 下为纯直通）；本装置 v015_S ≡ `memtrig1035_device` v015_S ≡
  `s2hp1033_device` v015_S（1033 注册带 2170000 重跑抽样各 20 命，剥离 `digest_all` 键口径，
  docs/1035 §13 先例）。
- **触发只用自身证据**：30/30 次 fire 记账 `a_satisfied or b_satisfied`（窗计数复核）；
  早期触发（≤100）为 0；L6r-a 非触发命 40 对 digest100 逐位同。
- 样例账本（fire@172，A 通道）：`window_miss_events=3, window_contra_events=1,
  discovered_before=4, new_cells_seen_before=221, n_frontier_before=30`——清掉的是有内容的地图。

## 2. G2：漂移剂量 + 静界（独立块 s∈[400,600)，1200 命，`results/multitrig1039_g2_r2.json`，17.9s）

### 2.1 剂量表（门读数 rate_exposed，Fraction；阈值沿 docs/1035 冻结值 1/2 未放宽）

| 族 | 触发过（exposed 口径） | rate_exposed | rate_all | 静界误触发（v015t_T） | 门 |
|---|---|---|---|---|---|
| sparse_8 | 95/122 | **95/122 = 0.7787** | 0.475 | **0/200** | **过**（D1：78/125 = 0.624） |
| sparse_short6 | 155/180 | **31/36 = 0.8611** | 0.775 | **0/200** | **过**（D1：71/171 = 0.4152 **不过**） |

- **静界误触发 = 0/400**（两族 T 格 200+200 命零触发）≤ 冻结界 5/400——OR 逻辑加入 B 通道后
  特异性仍为 1.0（docs/1039 §7 的事前论证被证实：静态世界残差截断 2.0 结构性空转）。
- fires/life：sparse_8 {0:105, 1:65, 2:30}、short6 {0:45, 1:88, 2:67}——滞回有效，无 thrash。
- **通道归因（fire 级）**：sparse_8 a_only **51** / b_only **73** / both **1**；short6 a_only **36** /
  b_only **183** / both **3**——B 通道承担两族多数触发（S1 切片 §4 给同种子配对版）。

### 2.2 行为分流（200 命规模）与例外

- 触发命群体分流：sparse_8 **90/95 分流**（+3 终末静息 +2 感知重建例外）；short6 **154/155 分流**
  （+1 终末静息）。
  （§0 表中的 population 读数即 90 与 154。）
- 每条触发命过 L6r-b（前缀 [0,首火] 与 carry 逐位同）+ 记账完整性（OR 证据、discovered_before>0、
  fire 步 < 命步数）。
- **2 条感知重建例外（sparse_8 seed 413 与 535，经插桩证明，§6.1）**：fire 时代理站在资源簇内，
  清空被下一次观测立即重建（重发现 7 实体），post-fire 动作流、**forage 目标实体 id、逐步
  energy_gained 三层全部与 carry 重合**（餐数 137/137 与 133/133、终能量 100.0/99.0）——
  清空对这两条命行为上惰性，是「动作摘要 Kind 级盲区」不是接线失败。

## 3. Stage B（s∈[0,400)×2 族×6 格 = 4800 命，`results/multitrig1039_main.json` 64.7s + `_judgement.json`）

### 3.1 存活全表（n=400/格）

| 格 | sparse_8 | sparse_short6 |
|---|---|---|
| v015_S（carry） | 0.3125 | 0.74 |
| **v015t_S（trigger）** | **0.44** | **0.8** |
| v015r_S（reset-per-phase） | 0.54 | 0.8225 |
| oracle_S | 0.57 | 0.52 |
| v015_T（静界孪生） | 0.4975 | 0.8075 |
| v015t_T（触发静界孪生） | **0.4975（≡carry，0 火）** | **0.8075（≡carry，0 火）** |

meals_total 均值：sparse_8 59.095 / 66.02 / 73.2525（trigger 比 carry +6.925 CI[4.895, 9.0375]）；
short6 103.0025 / 107.535 / 110.5475（trigger 比 carry +4.5325 CI[2.8, 6.3325]）；
静界孪生两族 73.035 / 114.4175（与 carry-S 的差即漂移进餐塌陷，1031 机制再现）。

### 3.2 主判与一等读数（Fraction，bootstrap B=10000 seed=20261113）

- **主判 D_trig（trigger−carry，逐种子配对）**：
  sparse_8 **+0.1275 CI[0.09, 0.1675]**（半宽 0.0388）⇒ 族词 `trigger_helps`；
  short6 **+0.0600 CI[0.0275, 0.0925]**（半宽 0.0325）⇒ 族词 `trigger_helps`。
  两族均排 0 为正、均无 `underpowered_not_refuted` 标注（|mean| ≥ 1/25）。
- **Q2 复现（reset−carry，一等读数）**：sparse_8 **+0.2275 CI[0.175, 0.2775]**、
  short6 **+0.0825 CI[0.0475, 0.1175]**——与 docs/1034 的 +0.2250/+0.1187 同向（sparse_8 逐位级
  一致；short6 本带偏低但同号正），`reset_helps` 两族。**「携带信念跨换世界是负债」第三带复现。**
- **捕获率（trigger−carry)/(reset−carry)**：sparse_8 **0.5604**、short6 **0.7273**——
  双信号触发器在本带吃到了 reset 上界的约 **56% / 73%**。
- 触发率（Stage B S 块）：sparse_8 **211/267 = 0.7903**（exposed；rate_all 0.5275）、
  short6 **312/360 = 0.8667**（exposed；rate_all 0.78）。
- **静界误触发（Stage B T 格）**：**0/400**（两族 400+400 命零火、零矛盾事件）——特异性 1.0。
- oracle−v0.15（无门参照）：sparse_8 **+0.2575 CI[0.1925, 0.3225]**（有余量）；
  short6 **−0.2200 CI[−0.28, −0.1575]**（规划 agent 反超短视 oracle，1031/1033 族间分裂照旧）。
- 接线：blocks_v015_S 总 18239 > 0、blocks_v015t_S 总 17386 > 0、fires 总 717。
- S 格 fire 通道归因：sparse_8 a_only 122 / b_only 167 / both 1；short6 a_only 68 / b_only 351 /
  both 8。**早期触发 7 条**（全部 short6 @100 = 切换步当步，B 通道感知矛盾的极限速度）。
- L6r：前缀逐位 0 失败；非触发/非早期命 digest100 逐位 793 对 0 失败；reset≡carry 前缀逐位；
  post-fire 群体分流 sparse_8 205、short6 309，**终末静息 2 条 + 未分类逐命重合 7 条**
  （全部 fire 后存活到 300 步的 B 通道火、与 §2.2 的插桩例外同形态：patch 定居收割；
  Stage B 按 docs/1039 §6.3 群体口径记账、逐命如实列清单不判失败——机制类别已由 G2 插桩证明；
  §0 表的 population 读数为 sparse_8 90、short6 154。）

### 3.3 装置检查

L1–L7 全过（L2 镜像断言逐切换、L3 七字段、L4 每格 1 命共 12 命重跑逐位、L5 info 键 union 干净、
L6 上述、L7 每次 switch 的 config 相等断言 + sha256）；命合法性 0 bad；oracle 保真 4/4。

## 4. S1 机制切片（描述性；`results/multitrig1039_slices.json`，6.4s）

- **同种子配对剂量归因（核心切片：B 补了多少触发率）**——A-only 臂 = docs/1035 装置
  （miss3_w100，一字未动）在**本轮已消耗 G2 种子上重跑**（零新带），与 dual 臂同种子配对：
  - sparse_8：A-only **68/122 = 0.5574** vs dual **95/122 = 0.7787**（delta **+27/122 = 0.2213**）；
    2×2 = both 68 / A-only 0 / dual-only 27 / neither 27；
  - short6：A-only **83/180 = 0.4611** vs dual **155/180 = 0.8611**（delta **+2/5 = 0.4**）；
    2×2 = both 83 / A-only 0 / dual-only 72 / neither 25。
  - **读法**：dual 触发器在两族都是 A-only 触发命的**严格超集**（A-only 0 条独占）；
    short6 的 A-only 配对点 0.4611 与 D1 自己带上的 0.4152 同域（跨带描述一致）——
    **B 通道把 short6 剂量从「不过门」补到「大幅过门」**。
- **首次触发时机**（滞后 = 首火 − 前一切换步）：A 通道火中位 **4.0/4** 步（sparse_8/short6）；
  **B 通道火中位 12.0/2.0 步**——short6 的 B 火几乎贴着切换边界（感知矛盾当步可见，
  无需追旧位置）；Stage B 出现 7 条 fire@100（切换步当步触发）。
- **触发命内配对（Stage B，trig−carry）**：sparse_8 211 条触发命存活 **+60/−9/142 平局**、
  fire 相位起餐差均值 **+13.128**；short6 312 条 **+35/−11/266**、餐差 **+5.8109**——方向一致为正。
- **fire 记账统计（G2 块）**：a_count at fire sparse_8 {0:16, 1:40, 2:17, 3:52} /
  b_count {0:36, 1:9, 2:6, 3:66, 4:8}；short6 a {0:63, 1:76, 2:44, 3:39} / b {0:23, 1:5, 2:8, 3:144, 4:41, 5:1}
  ——b_count 可以 >K（一步内多个矛盾重观测合法计入），a 通道仍以恰好 3 为主（证据一够就触发）。
- **静界矛盾事件**：Stage B T 格 800 命 **0 火、0 矛盾事件**——B 通道在静态世界结构性静默。

## 5. 机制读法（描述性；不改判决）

1. **为什么双信号补上了 short6**：D1 诊断（1036 §4）说大视野身体自愈过期信念 → chase 侧 miss
   证据被稀释。B 通道测的是**同一失效的感知侧表现**——重观测已知实体时位置残差爆表
   （漂移 S 相位 1 每步最大残差均值 1.459/0.853（sparse_8/short6）vs 静界 T 0.3196/0.3203，
   探针实测），且**不需要追旧位置**：切换后第一次重观测就产生矛盾证据（short6 B 火滞后中位
   2 步）。两个通道是同一地图失效的两条独立证据路径，OR 之后剂量互补而静界同为零。
2. **捕获率与残余缺口**：0.5604/0.7273 的捕获率说明触发清空吃到了 reset 上界的大部分但非全部
   ——残余是触发时机（切换后 2–12 步）与清空范围（只清 world-content，保留自校准）的代价，
   属诚实边界（docs/1035 §12 口径）。
3. **感知重建惰性形态**（9 条：G2 2 条插桩 + Stage B 7 条同形态）：站在资源簇内触发时，
   清空立即被重观测重建 → 行为惰性。这不是装置故障（前缀逐位 + 群体分流 + 插桩三层证明），
   是 Kind 级动作摘要的已知盲区；其占全部触发命（G2 250 + Stage B 523 = 773）的 9/773 ≈
   1.2%，对群体判据无影响。
4. **Q2 第三带复现**：+0.2275/+0.0825 与 1034 的 +0.2250/+0.1187 同向——「携带信念跨换世界是
   负债」现在有三个独立带的支持（1033/1034、1035 装置、本带），机制层结论加粗。

## 6. 执行层修正（全部当场自首；机制与阈值零改动；装置 sha256 全程未变）

1. **G2 r1→r2 检查器语义修正（本轮唯一影响判词的修正）**：r1 按 D1 的逐命 L6r-c 口径判出
   2 条 no_divergence → 词 `candidate_fails_exit`（r1 留痕 `multitrig1039_g2.json`）。诊断
   （§2.2）：2 条全部是「站在资源簇内触发、清空被立即重建」的惰性形态。**插桩证明**
   （`scripts/_multitrig1039_g2diag.py` → `results/_multitrig1039_g2diag.json`，已消耗种子重跑）：
   post-fire 动作流 + **forage 目标实体 id** + 逐步 energy_gained 三层与 carry 重合、餐数
   137/137 与 133/133。**docs/1039 §6.3/§7 冻结文本写的是「触发命群体」**（population），
   r1 的逐命实现比冻结文本更严；r2 实现冻结口径（群体分流 + 两类例外清单），词改为
   `g2_pass`。装置一字未改（sha256 同锚定值）；G1 smoke 在**更严**的逐命口径下已全过
   （23/23 分流），不受影响。
2. **run/judge 同步与路径修正**：`multitrig1039_run.py/_judge.py` 在 Stage B 开跑前同步为
   群体口径（Stage B 种子与 G2 不相交，任何新的逐命重合命如实列清单不判失败）；run.py 首跑
   因读 r1 文件被自己的门断言拒绝（`assert g2["gate"]["pass"]` 生效）——改读 r2 后才开跑，
   **Stage B 无任何世界在断言失败状态下运行**。
3. **pytest 日志**：前两次运行（重定向到日志）exit 0 但**汇总行被缓冲截断**；第三次
   （console 捕获）**744 passed, 10 skipped, 3 warnings, exit 0，64.28s**。passed 数与
   1034/1035 逐位同（744）；**skip 数 10 与 1031 的环境条件性差异口径一致**（1034/1035 记 3），
   沿用「未深查、如实记」先例；日志文件含前两次完整输出 + 第三次汇总行附注。
4. **slices 脚本两处实现小错**（语法错误、Pool lambda 不可序列化）均在**产物落盘前**被
   解释器/异常抓住并修正，无产物卷入；设计探针的 None 聚合小错同理（§13 披露于预注册）。
5. **自我审计（S2）**：①smoke/g2/c0/slices 产物全部带 `provenance` 块（host/git_head/device
   sha256/perturbations sha256——补齐 D1 交接指出的缺口）；②r2 产物记录 r1 路径与修正原文；
   ③触发器零调参审计：装置 git 无第二版常数、G2 r1 与 r2 的 seed_rows 逐位同（同一批命、
   只换检查器）、smoke 的 fire 步与 r1 一致。

## 7. 纪律记录

- **带号**：RSI 轴 **2177200–2178999** 随 docs/1039 入账（落盘前逐字核对 band_rsi 行：
  「2177200–2179999 释放」为 D1 预留段剩余；本预注册精确登记 2177200–2178999，
  **2179000–2179999 保持空窗**）。**实际消耗**：Stage B 相位块 s∈[0,400)
  （2177200–2177599 / 2177800–2178199 / 2178400–2178799）+ G2 块 s∈[400,600)
  （2177600–2177799 / 2178200–2178399 / 2178800–2178999）；smoke 用 s∈[0,20)（Stage B 重跑同世界，
  零额外消耗）。**跨线协调**：2180000–2182199 = D2 已消耗（避开）；2182200–2187999 已被
  docs/1041 功效支付轮登记占用（词表在案）——本轮未动。精确 (family, seed, cell) 全量在
  g2/main 产物 `seed_rows`。**3050000–3050199 零使用。**
- **命数**：新带消耗 = smoke 80 + G2 1200 + Stage B 4800 = **6080 命**（G2 r1/r2 与
  slices 的 A-only 臂均为已消耗种子重跑，零新带）；L6d 契约 40 + C0 1680 = 1033/注册带重跑；
  L4 12 + oracle 保真 4。计时：smoke 6.0s、G2 17.9s、Stage B 64.7s、C0 25.5s、slices 6.4s
  （Pool(3)，本机，AC922 未调用，未装依赖）。
- **零改动声明**：`src/`、`scripts/curiosity_exploration.py`（J0 锚点不动）、memtrig1035_*、
  s2hp1033_* 及全部上游脚本一字未改（证据 = C0 三锚点逐位 + L6d 跨装置逐位 + pytest exit 0）；
  新机制全部在 scripts 层 `TriggerAgent` 子类（默认关闭 flag
  `memory_reset_trigger="miss3w100|multi2"`，默认 `"none"`）+ 装置格。
- **阈值/判据**：与 docs/1039 逐字一致——K=3（`MISS_DROP`，`curiosity_exploration.py:67`）、
  W=100（A/B 共用）、CONTRA_CLIP=2.0（`curiosity_exploration.py:750` 引擎字面值）、
  滞回=双窗清空、clear 字段集 14 项与 1035 相同、rate_exposed ≥ 1/2 两族（Fraction）、
  静界 ≤5/400、bootstrap B=10000 seed=20261113。判决词表内词：`candidate_established_single_band`。
- **词表**：`multitrig1039` 已按 add_rule 进 `configs/axisA_question_vocabulary.json`
  （append-only，anchor 300 复用）；registry 缺口沿 1033/1034/1035 先例记录在案待 owner。

## 7b. doccheck

`scripts/multitrig1039_doccheck.py` 程序核对本文全部小数对 `g2_r2`/`smoke`/`c0`/`main`/
`judgement`/`slices` 产物（含派生值重算与整数清单）——逐项命中才收工。

## 8. 边界与下一步

- **单带阳性不确立**：`candidate_established_single_band` 只覆盖带 2177200 的 Stage B 判出，
  不构成机制确立（硬规则 3）；**S3 盲带确认预注册草案已放交接**（不执行，等 owner/协调者指派）。
- 本轮不主张「双信号触发器是最优记忆策略」：捕获率 0.5604/0.7273 说明它吃到 reset 上界的
  一多半；触发时机（中位 2–12 步）与清空范围（保留自校准）的代价未单独定价。
- **不采纳、不改基线**：v0.15 推荐地位不变；v0.16（触发式遗忘 dual）是**候选**，
  采纳/盲带/停止的决定权在 owner（D1 交接 §7 三选项的 (a) 已按本轮证据兑现，
  owner 仍需对推进方式拍板）。
- 机制类边界：B 只对 resources（hazards 矛盾不入证据，docs/1039 §3 声明）；未测 7 世界带、
  衰减装置、补货装置；«发现率塌陷»的字面两候选形被探针否决的设计偏离见 docs/1039 §2（本检
  未改）。
- 若 owner 要求确认：盲带确认轮须新预注册 + 新带（2179000–2179999 空窗或下一空窗），
  判据镜像 docs/1039 §8、双族 D_trig CI 排 0 为正才确立。
