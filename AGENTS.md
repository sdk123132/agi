# AGENTS.md — 给下一个接手本仓库的 AI

> 本文件是**入口导引**：读完后你应该知道去哪看活状态、哪些规则不能碰、怎么跑实验。
> 最后更新：2026-11-12 夜（v0.15 采纳入硬规则 1；2026-11-13 凌晨 C2 审计后补记门禁台账差异）。改动仓库结构或纪律时同步更新本文件。

## 这个项目是什么

具身自学习 AGI 研究：以「维持自身可生存状态」为内在约束的最小人工个体，检验这种组织方式能否产生超出普通预测器和任务型 RL 的开放环境适应能力。目标是真的 AGI，不是基准刷分；进展单位是「可迁移能力从无到有」或「一个负结果关闭一条路线」。详见 `README.md` 与 `docs/01_长期研究纲领.md`。

## 新代理阅读顺序

1. **本文件** — 地图与规则。
2. **`auto-state-agi.md`**（根目录）— **活状态**：docs 游标、band 游标、当前在跑什么、blocking 事项、资源限制。**每次开工前必读；每轮收工前更新它。**
3. **`docs/owner_决定台账.md`** — owner 拍板的纪律/路线变更（倒序，最新在最上）。
4. **`docs/INDEX.md`** — 862 篇编号文档的索引（编号段 + 主题横切）。过期了就跑 `scripts/gen_docs_index.py` 重新生成。
5. 相关编号文档 — 引用格式 `docs/125`，用 Glob `docs/125_*` 定位。

## 目录地图

| 路径 | 内容 | 注意事项 |
|---|---|---|
| `src/viability_agi/` | 环境、事件日志（哈希链）、控制器、世界模型、replay | 改 `src/` 前看 `registered_artifacts.json` 冻结清单 |
| `scripts/` | 800+ 脚本：跑实验、审计、诊断、门禁 | `_` 前缀 = 一次性/内部脚本 |
| `docs/` | 编号文档流（预注册/结果/更正/审计），编号即引用 | 见下方「文档纪律」 |
| `results/` | 8 万+ jsonl 实验产物 | 只追加，不改动旧产物 |
| `configs/`、`registered_configs/` | 实验配置与正式冻结配置 | registered_* 改动即冻结漂移 |
| `registered_artifacts.json` | 冻结制品哈希清单 | 门禁会比对工作区哈希 |
| `logs/` | 门禁与各轮运行日志 | |
| `tests/` | 契约测试、复现测试 | 改实现必须配契约测试 |
| `inbox/` | 外部投入的工作记录与一次性脚本 | 非正式证据 |
| `algo_lab/` | **算法研究隔离区**，有自己的 `CHARTER.md` | 主线只读那边；那边铁律是不碰主线。进去前先读它的 CHARTER |
| `archive/` | 退役文件（移动而非删除） | 2026-11-11 起启用 |
| `.workbuddy-ai/memory/` | 跨会话项目记忆 | 实质工作完成后追加当日日志 |

## 硬规则（违反即返工）

1. **不静默改基线**。新机制一律做成默认关闭的 flag；默认分支必须逐条件复现上一版正式结果。**主线推荐基线（stage13 hazard 装置）：R5c 六旗 = `HazardFlagAgent(p1_f1=True, p1_f2_snap=True, p1_f2_reject=True, v3_r3=True, v8_haz_snap=True, v3_r5=True, v3_r5_mode="rest", certify_constraint=True, cert_ttl=3)`（显式配置，scripts/hazard_flag_agent.py，六旗默认关）**（**2026-11-14 采纳 docs/1279/1280 A1_adoptable**——owner 本会话直接「确认放权」后，regs_Z 门精化为「≤R4x 混沌基线」（1257 D1 证据驱动：regs_Z 混沌固有非机制新通道，非 p-hacking）；两新带 2260100/2261100 重判 1253：净 −30/−24 alive 差 CI 排 0、Z 5→1/2、regs_z 1/1≤R4x 3/1、reg_rate 0.093/0.1375<R4x 0.1744/0.175；C0 三锚点逐位 PASS（v0.11=3.0125/v0.14=3.5625/v0.15=3.8500）+ 默认分支六旗全关 40 命逐位 ≡ v0.15。**装置限定**：R5c 是 stage13 hazard 装置（TTL=3 相位切换）推荐，**不替代 v0.16 K=3 的 p_body 注册带基线**（两装置不同，R5c 在 p_body 注册带效果未测）；R5c vs R4b 差 ≤2 死混沌量级不主张净轴优劣，成立的是 Z 降+回归率低于混沌+通道收窄；Z 增益重分类性质（脱 Z 仍死）。跨实现等价 docs/1247 A1 480 命 drift0；p_body 迁移 docs/1261 M1 净 −90 六带全负）。**p_body 注册带推荐基线：v0.16(K=3) = `CuriosityAgent(plan=True, marginal_pricing=True, frontier_pick="cells", harvest_first=True)` + `KBTriggerAgent(memory_reset_trigger="miss3w100|multi2", k_b=3)`（显式配置）**（**2026-11-14 采纳**——owner 本会话直接确认放权后，docs/1230 采纳预注册 + docs/1231 验证 A1_adoption_holds：C0 三锚点逐位 PASS（v0.14=3.5625/v0.15=3.8500/v0.11=3.0125）+ 默认分支 T 协议静态零火 ≡ v0.15 + pytest 全过。漂移收益三带确立 docs/1046 confirmed_three_bands 两族 D_trig CI 排 0 为正。**两限定**：①留一带脆弱（sparse_8 五带池去任一带 CI 跨 0，三带 D_trig 留一带全稳）②strong 禁外推（strong 留出削弱 +28.3pp 几乎全 short6，「验证来源无实质影响」仅 weak）。**采纳口径**：接受 T 静态不伤/S 相位边界有火（1223/1227）/扰动注册带略降 −0.0625（1212），漂移收益 > 代价。K=1 sparse_8 更强但 short6 薄列监测不采纳（1077）。捕获率 sparse_8 三带递减警示只记录待追查）。**上一代推荐基线：v0.15 = `CuriosityAgent(plan=True, marginal_pricing=True, frontier_pick="cells", harvest_first=True)`（显式配置），五独立带 3.8500/3.8625/3.9375/3.9792/3.9333，对 v0.14 五带差全正**（docs/1022/1023 adopted_v015_fifth_band；2026-11-14 正式追认 docs/1211/1212，D-2026-11-12-04 闭合）。**上上代推荐基线：v0.14 = `CuriosityAgent(plan=True, marginal_pricing=True, frontier_pick="cells")`（显式配置），7×80 登记带总和 3.5625**（docs/1009；独立带 +3100000 复现 +0.575）。**锚点默认基线：CuriosityAgent v0.11（`sweep_cutoff=0.95`，默认构造），带和 3.013**（2026-11-11 复验逐位不变；J0 锚点 docs/273 锁定，`curiosity_exploration.py` 默认值不得改动）。v0.14/v0.15 均不改默认值，故 v0.11 默认分支仍逐条件复现 3.013。**chain 过拟合修复推荐配置（Stage6 S 协议装置）：headroom_noseal = `ChainLearner(vocabulary=HEAD_VOCAB)` + `learner.chain = NoSealChain()`（显式配置，scripts/seal_repair_experiment.py NoSealChain＋scripts/headroom_bin_experiment.py HEAD_VOCAB=full∪油不低于/低于90/95/99；NoSealChain.seal 返回[]放弃 carve）**（**2026-11-15 采纳 docs/1332/1333 A1_adoptable**——放权 D-2026-11-14-01 自主采纳，硬规则 1 全套：C0 默认分支 headroom_seal 臂 forage_errors stage6 117/stage6b 74 逐位≡REF（默认 CausalChain 不伤）+ C1 契约 tests/test_noseal_chain_contract.py 4 测全过（seal[]/copy 保持 subclass/_copy_as 不丢 override/默认 CausalChain 不变）+ C2 两带证据齐备。证据链：1271/1274 headroom 真根因 errors 降 94% + 1278 coverage 洞真因 seal carve + 1282 可行修复 coverage 恢复 errors 低 92% + 1285/1315 四带独立复现 + 1293 rank K1 四带 noseal 优于 seal + 1309 新阈值 R1。**装置限定**：Stage6 S 协议 chain 过拟合修复，**不外推 p_body**（p_body 是主线另一装置）；**errors 略升换 coverage 恢复**（rank K1 净正但绝对 errors 代价须披露）；联合 fine+headroom 优势带依赖（1315 仅 Stage6 严格优，新带联合=headroom）⇒headroom_noseal 作基础修复，联合 fine 作可选增强；scripts 层推荐配置非 src 默认改动，src/ 信任根与默认 CausalChain 未动）。**D1 替代 OUT 侧可选件：V-A = `InvariantChainAgent(out_energy_guard=True, out_guard_margin=10.0)`（显式配置，scripts/invariant_chain_agent.py，默认关）**（**2026-11-17 采纳 docs/1627/1630，D-2026-11-17-03 全授权②**——发现带 J/K 1624 两带 CI 排 0 且零回归（+10/+12，gained 10/12 lost 0）＋确认带 N/O 1630 复现（+7/+18，两带 lost 0，CI 排 0）＋1625 八档敏感性 7/8 显著、margin10 为零回归∩邻域稳定∩近峰值唯一交点；src 纯函数 `mechanism.out_walk_energy_ok` 落地五锁全过、**默认关零接线**；K1 对账 1420 试点种子 20/20 逐位。**装置限定**：InvariantChainAgent＋make_world 单相位 n_poly=32，**不外推 p_body/stage13**；**不切换任何默认值**。**V-B 不采纳**（1624：15 条回归 CI 含 0，净同+12 但高方差）。**对照负结果：D5 R1only 新带复现失败（1629，L+1/M−2）⇒ 不采纳**——新带门区分普适增益与带过拟合）。**探索覆盖前沿可选件：COV = `MechAgent(coverage_explore=True, advance_sim=True)`（显式配置，src/viability_agi/chain/mech_agent.py，默认关）**（**2026-11-17 采纳 docs/1636/1637/1638/1639，D-2026-11-17-04 放权①**——发现带 U/V 存活 57/55、进食 4244/4208 ＋确认带 W/X 56/58、4330/4309，四带无衰减；off/SE/SEearly 随机游走全死零进食；三门（存活≥10/60∧meals>0∧不劣于对照）五锁全过；K1 默认分支对 1613 基准逐位。**机制**：自身访问 sensing-disc 并集＝已覆盖（0.5 网格），空视野朝最近未覆盖格走；可见资源在咬合半径（常数1.0，V18约定）外优先接近。**装置限定**：MechAgent＋make_world 单相位＋冻结 learner 2193000，**不外推 p_body/stage13**；**不切换默认值**。**意义**：1616 起探索结构性缺口闭合，机制模式首次真实存活~93%。**r1 两 bug（网格太粗/r外不接近）已修并披露**。**2026-11-18 增注（D-2026-11-18-01①，1653）：cov_only＝`MechAgent(coverage_explore=True)` 与 oracle_full 逐命完全一致（J2/K2 两带各 60/60，存活与进食逐命同）⇒ advance_sim 在 coverage 开启下存活惰性（覆盖臂绕过 lookahead argmax）；1636–1639 认证配置本身不变，未来新配置可仅用 coverage_explore=True（advance_sim 对存活为冗余项）**。**2026-11-18 修复注记（D-2026-11-18-01④，1663/1664）：`_sim_view` 半径 quirk 已修（原读不存在属性 `_sensor_radius` 恒 None ⇒ sim 视图从不过滤、隐性乐观；现读构造常数 `_sensor_radius_cfg`）——R2/S2 两新带 120 命配对 0 分歧判 S1_inert 行为中性落地；默认分支零影响（_sim_view 仅 advance_sim=True 路径调用）**）。**真因果 RSI 最小闭环可选件：RSI = `RSILoopAgent(learner, mode="mechanism", horizon=3, advance_sim=True, rsi_enabled=True)`（显式配置，src/viability_agi/chain/rsi_loop.py，rsi_enabled 默认关）**（**2026-11-17 深夜采纳 docs/1648/1649/1650/1651，D-2026-11-17-05 通宵放权**——发现带 F2 7600000/G2 7650000（1649 判 S1_rsi_closed：自采纳 57/57≈oracle 58/57、off 全死、自检测 60/60 触发）＋确认带 H2 7700000/I2 7750000（1651 判 S1_adopted_optional：54/56 of 60，=oracle 94.7%/98.2%，自采纳 60/60），**四带 RSI/oracle ≥94.7%**；机制＝agent 自身 proprioception 检测静止不动点（无移动∧无可见资源∧能量下降）→从认证库 {coverage_explore} 自选修复→因果门自采纳→记 journal，**不读世界真值**；契约 tests/test_rsi_loop_contract.py 3 测（默认关逐位/仅静止触发/认证库不读真值）。**装置限定**：MechAgent＋make_world 单相位＋冻结 learner 2193000，**不外推 p_body/stage13**；**不切换默认值**。**边界**：最小闭环非完整 RSI（认证库仅 coverage、自检测仅静止）；四带自采纳 ≤ oracle 从不反超。**RSI v2 扩展（docs/1652/1653/1658/1659，2026-11-18，D-2026-11-17-05 放权）：`RSILoopV2Agent(rsi_v2_enabled=True)`（src/viability_agi/chain/rsi_loop.py 新类，默认关；注意起点 advance_sim=False 由 D1 自采纳）判 S1_v2_closed ＋ 确认带 P2/Q2 判 S1_adopted_optional**——双自检测器（D1 内省探针：镜像复算自身 lookahead 位置簿记检出 docs/1614 位置盲→自采纳 advance_sim；D2 静止不动点→自采纳 coverage）→双认证修复，J2 7800000/K2 7850000 两带 57/58 of 60（=oracle 100–103.6%），D1→D2 触发序 60/60×2 带，契约 tests/test_rsi_loop_v2_contract.py 5 锁全过；**附带发现：cov_only ≡ oracle_full 逐命一致（两带 60/60）⇒ advance_sim 在 coverage 开启下存活惰性（不改 COV 推荐配置，供 owner 简化参考）**；v2 vs oracle ±2 命差为混沌轨迹噪声不主张反超。**RSI v3 跨世界泛化可选件（docs/1656/1657/1660，2026-11-18，D-2026-11-17-05 放权＋D-2026-11-18-01① 采纳口径确认）：`RSILoopV3Agent(rsi_v3_enabled=True)`（同文件新类，默认关）判 S1_v3_transfer_closed，采纳为默认关可选件**——三自检测器（D2 静止 K=1＋D3 游走 K=5［经验冗余 0 触发］＋**D4 可见不可达空咬 K=3**：可见可用资源＋连续空咬＋无 meal＋能量净降）→ 同一认证修复 coverage；四族八带 L2/L3/M2/M3/N2/N3/O2/O3（layout/dynamics/vision/clean）全过门（v3 42–59/60，全部 ≥0.8×oracle，bare 全死），D4 在 layout 承重 54/120（D2 结构性失明场景的互补覆盖）；契约 tests/test_rsi_loop_v3_contract.py 6 测；**1649/1653 的「跨世界泛化未测」缺口在 MechAgent 装置内闭合**；FORAGE_K 敏感性单带附录（1660）邻域平坦 44–46/60、K=3 非孤立尖峰；装置限定 MechAgent 族不外推 p_body）。
2. **预注册先于执行**。登记文档必须先落盘，再跑实验。**2026-11-11 起 ≥24h 冷却已废除**（owner 决定台账 D-2026-11-11-01），登记完即可执行，但可行性预检三件套（效应量与分辨率、地板效应、先验与真值距离）仍必附。
3. **单种子带的优势不算结论**，必须换独立种子带复现。
4. **撤回/更正不改原文**。撤回的 headline 保留原样，另写新文档记负结果与机制诊断。
5. **确定性归约**：并行结果按 `(cond, seed_start)` 排序后累加，不依赖进程完成顺序。零漂移校验（重跑逐位一致）是标准操作。
6. **「预测不必可能，重放必须可能」**。判据写「自我预演无不动点」，不写「外部不可预测」。event_log 哈希链 + replay.py 是生成性与可审计共存的接口。
7. **日期诚实**。文档与文件名一律用真实本机日期，**禁止写未来日期**（2026-11 上旬曾出现文档内部日期写到 11-13~11-20 的事故，属检查点遗留问题）。
8. **文档编号接续** `auto-state-agi.md` 的 `docs_cursor`，先查预留号（如 859/860 曾被预留主题），不跳号不撞号。
9. **标量线封账**：不再做标量变体实验（携带者/密度/噪声/成本变体）；**L4 层级自指封存**，只作哲学讨论。
10. **「有空间」前置**：每族先验证 oracle − dflt ≥ 5pp 且 CI 下界 > 0，再判自测，否则只记「无空间」，不计成败。

## 工程惯例

- **算力**：大规模/并行实验默认 AC922（`ssh ac922`，ppc64le，176 核）；远端复杂操作走「写脚本 → scp → 执行」，`--conditions a,b,c` 整串加引号。**但资源限制以 `auto-state-agi.md` 的 `resources:` 行为准**（曾有「AC922 不得调用、只在本机 workers ≤6」的临时限制）。
- **band（种子带）分配**：从 `auto-state-agi.md` 的 `band_cursor`/`band_axisA`/`band_rsi` 取下一空窗，用完登记。
- **门禁**：每轮收工跑门禁（`run_all_gates.py --strict`；脚本现支持 `--skip-replay`/`--strict`，无 `--no-write` 参数——AGENTS.md 旧写法已过时，2026-11-18 通宵班核正），红灯 = 停手写审计等 owner 决定，参见 docs/858–859 的 perturbations.py 漂移（实为行尾）先例。
- **「全零」警觉**：测量结果出现整排 0.0000 时，先查装置（代理字段是不是真在测那个量），docs/848–850 是标准先例。
- **两份同名循环**：`scripts/causal_scm_ablate_run.py` 与 `causal_scm_v2_run.py` 曾有重复实现（854 已合一）；改生命循环相关代码时先确认调用方用的是哪份。

## 已知未决问题（2026-11-12 夜间审计后更新；owner 未全部拍板）

**门禁现状：9 项 5 绿 4 红**（2026-11-13 凌晨 C2 审计实测 `run_all_gates.py --strict` 含 replay：tests、replay 400/400、doc numbers、block vectors、symbols 绿；红见下），其中三红均为已诊断的记录性问题，**第四红为 C2 审计新记账（非今晚造成）**：
- `perturbations.py` 冻结条目红 = **CRLF 行尾**（docs/859 已诊断：内容与 HEAD 逐字节相同，A「重新冻结」/B「查来源」两选项都错位）。859 §6 的两条修法（`.gitattributes` 行尾归一化 / digest 语义归一化）涉及信任根，**等 owner 拍板**；在此之前「不拿它当停止实验的理由」。
- axisA identity 红 = anchor=50 不在词表（docs/861 记录的「词表缺口」）：death_race/search_arm 系产物的 comparison.anchor 是切点 50，而词表只收快照步 5/10/20，共 24 处 bad_value。修法需要区分 anchor 与 cutoff 两个语义，等 owner。
- strict digest 红 = 上一条的级联（读不到 digest 计数）。
- **avoidable-gaps 红（2026-11-13 凌晨 C2 审计新记账）= `scripts/avoidable_gap_check.py --strict` 39 violations（checked 84）**：31 项在今晚窗口前已存在（docs/900–969 共 18 份 + 1007–1021 共 13 份缺 `gaps_considered:` 行，docs/808/812 的硬性要求），今晚 8 份新预注册延续同一模式再加 8 项。**说明此前「8 项 5 绿 3 红」台账与本门实际输出不符**（或当时未跑/未计入）。处置三选项（补历史行 / 降级 warn 记账 / 确认笔误补红）**等 owner 拍板**；下一班起新预注册应自觉带 `gaps_considered:` 行。审计细节：`inbox/night_20261112/night_audit_report.md` §4.2。

**内容性未决（夜间审计新增/延续）**：
- docs/608 引用的「owner 2026-11-17 指示」授权无法核实（日期不可能）。
- RSI 4608 命/36s 那组实验产物缺 `host` 字段，宿主不可考。
- **日期事故已量化并定性（2026-11-12 夜，docs/870 + 锚定表）**：文档层 417 份/516+ 处未来日期
  （451–869 段系统性：451–650 196/200、651–772 120/121、773–869 97/97；63–145 与 203–450 与 1–62 干净）；
  **产物命名层 296 个**（`future_dated_artifacts.csv`）：自称日期比真实 mtime 超前 **+4~+9 天且递增**
  ——是「按批预排计划日期」的命名习惯，非恒定时钟漂移；检查器脚本的硬编码输出名仍在新鲜制造
  未来日期文件名（待 owner 处置）。**文档内部日期与产物文件名日期一律不作时间戳**，锚定用
  git/mtime（产物层用 CSV 的 mtime_real 列）。
- **夜间全量核对结论（docs/870–873，11 个审计代理）**：全库 869 份文档 100% 到访、~2500 项数值核对、
  **实 mismatch 仅 3 处**（424 散文 vs 自表、523 计数 off-by-one、711 显示舍入），另 861/869 散文精度
  2 处与 docs/710 编码损坏——全部不动摇判决；主线 Δ（861/865/869）与理论层（741）独立重算逐位命中；
  门禁 6 红 → 3 个已诊断红（859 CRLF、861 anchor 词表、级联）。引用纪律见 docs/870 §5。
- docs/203–772 抽样复核已做（2026-11-12 夜，见 `inbox/audit_20261112/`）：数值可信度 59/63（94%）；**引用纪律**：引表格+产物路径可信，散文综述句不可单独引用；**docs/424 散文与自身 §2 表矛盾（以表为准）**；**docs/710 文件字节损坏（无效 UTF-8，修复前不可引用）**；docs/398 存在命名漂移（所引产物实为 `matched_placebo_gates_20261110.json`）。
- **编号账实差异**：跳号 740（git 全历史从未存在；2026-11-12 夜查明其产物 `axisA_family_table_v2_20261120.json` 在而文档本体丢失）；重号 23/59/201/202；**docs 63–145 段（99 除外，99/201/202 有版本历史）+ 约 158 个 scripts + algo_lab 整体无 git 版本历史**——代理③核验：该区 44 项关键数字 0 mismatch、5 篇从原始 jsonl 逐位重算通过，但对外零已提交引用（「封闭的平行记录线」）；引用按「工作结论+产物路径」口径，进入基线/冻结前须先入库。两个执行痕迹待 owner 专项确认：`scripts/_patch_stride_plan.py` 曾原地改写已跟踪的 `curiosity_exploration.py`；`finalize_h1v2gen_remote.sh` 远端再生过正式产物（自带备份）。
- S4 探针产物（863/867）无 per-life `seed_rows` → 离线不可重算；867 的「逐位复现」依赖重跑而非存档。新探针类产物应带 seed_rows。
- search_arm 产物（869）的 delta 键名 `C_minus_A` 与其值的实际方向（control−arm）相反——869 §4 自己预言的 definition 字段缺口；后续结果 JSON 应带 `delta_definition` 字段。
- S2/S3 装置：非平稳世界发生器已有**可跑原型**（`scripts/_s2_nonstationary_prototype.py`，scripts 层、四项泄漏检查全过、原型种子保留区 3050000–3050199 仅限原型），正式 S2 预注册仍待写。

## 常用命令

```bash
# 测试与基线复验
.venv\Scripts\python.exe -m pytest
# 日志哈希链 + 逐步重放
.venv\Scripts\python.exe scripts\replay_event_log.py
# 文档与产物数字一致性
.venv\Scripts\python.exe scripts\check_doc_numbers.py
# 刷新 docs 索引
.venv\Scripts\python.exe scripts\gen_docs_index.py
```
