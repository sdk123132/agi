# 神经栈 × FEMA-akoff 跨世界记忆移植 pilot：预注册

登记时间：2026-11-01。状态：**已登记（诊断级 pilot）**。来源：docs/56 §下一步（H1-v2 平价 + 跨世界记忆收益的合成检验）。

## 1. 命题

把 episodic 线已确证的 FEMA 跨世界危险规避（k=3、damage_ge_safe、action_key 对齐关闭）移植到神经个体（table_reflex 快层 + WM 否决），跨世界危险记忆是否在神经栈上产生存活增益。

## 2. 设计

- **BASE 臂**：神经个体 v0.5（checkpoint `neural_train_mlp_v5/life.json`），`--proposal-source table_reflex` + WM 否决（现役 H1-v2 配置），目标世界直接评测。
- **XPLANT 臂**：同 BASE + **跨世界 FEMA 否决**——每对先跑一条训练生命（训练世界 seed 998000+i，BASE 行为，horizon 300，log 留档），从训练日志挖掘损伤原子（integrity 下降步：position、动作扇区、distance_band 按 v4 口径），构成 FEMA 记忆（k=3、damage_ge_safe、v1 无生命周期/TTL——如实披露）；目标生命（seed 999000+i）中提议动作被 FEMA 否决时回退 = REST（v1 最简，如实披露）。
- 训练/目标世界构造与 episodic 线探针逐字镜像（p_hazard 条件、998000/999000 段——该段为 factor decomposition 已消费块，跨线复用配对合法）。
- n=200 对；BASE/XPLANT 的目标世界同种子配对。

## 3. 判据（机械）

- 主终点：存活配对差（XPLANT − BASE）三态；次终点：损伤事件配对差、early20 四件套。
- 机制活动性：FEMA 否决次数 >0（参与门）； veto 后 REST 的存活代价如实报告。
- 判读：pass → 跨线移植成立，进 H1c 正式（更大 n + 因素网格）；confirmed_failure → 跨线移植登记负结果（REST 回退代价 vs 否决收益的分解如实报告）；不可判定 → 扩样或机制分化。

## 4. 实现与验证要求

- 训练日志→原子的挖掘复用 episodic 线既有读取路径（episodic_journal 的日志读取 + 损伤判定口径 `damage_event_count`/integrity 下降）；FEMA 查询复用 `episodic_fema.FemaVeto`（构造参数原样）。
- **BASE 臂必须与 h1v2/neval_h1retest_C 的同 seed 行为一致性可验证**（同 checkpoint 同提议源——若 eval 管线不同需逐 act 对账），XPLANT 的否决钩子默认关闭时逐位还原 BASE。
- 服务器全套 pytest exit 0；dev 冒烟（4 对）先行；实现报告含原子挖掘口径与 veto 钩子 file:line。
- 禁止：改冻结文件；不可判定 ≠ 无差异；pilot 数字不进结论。

## 5. 诚实边界

- v1 回退 = REST 可能引入"否决→站桩"的存活代价——判决时必须分解（否决收益 vs 回退代价），机制四件套支持该分解。
- 训练生命的行为 = BASE 策略（无探索加成）——原子覆盖度由 BASE 行为决定，如实报告覆盖统计。

## 6. 修订（2026-11-01，外部审查裁决后；本节取代 §2 的臂定义）

1. **主臂改为 FEMA-rel（坐标无关）**：XPLANT-rel = BASE + 跨世界 FEMA 否决，召回 = **EpisodeKey 精确匹配（相对几何，无绝对坐标存储/比较——原登记边界合规）**，投票 = damage_ge_safe。原子键 = (扇区[提议动作方向或 stationary-None], distance_band[预期落点])。
2. **诊断对照臂**：XPLANT-akoff = BASE + 原始坐标 k-NN 否决（跨世界位置记忆的 diagnose 上界，不进登记）。
3. **三臂**：BASE / XPLANT-rel / XPLANT-akoff（各 200 对）；比较 = XPLANT-rel vs BASE（主判据）+ XPLANT-akoff vs BASE（诊断）+ XPLANT-rel vs XPLANT-akoff（坐标贡献）。
4. **输入前提撤回**：不预设"H1-v2 平价 + 记忆收益可相加"——合成增量由本 pilot 直接测量。
5. 其余（训练生命、原子挖掘、REST 回退、判据结构）不变；实现报告须包含坐标审计（FEMA-rel 路径零绝对坐标读写的证明）。

## 7. 判决（2026-11-01，结构性无信号；`results/xplant_pilot_comparisons.json`）

- **800 条生命全部完成、操纵活性证明在案**（999112 唯一被否决生命的轨迹确实改变）——但**全部配对比较退化为 +0.000 [0,0]**：BASE 训练行为在 p_hazard 仅产生 **20 个损伤原子/200 命**（15/200 命有任何损伤；安全原子 14,054），FEMA 否决率 3/15,474 = 0.02%，被操纵方差趋零。
- **登记口径（docs/51 §8-4 先例）**：实验未成功操纵自变量——跨线移植价值**未被检验（也未被证伪）**，不得写成无效。
- **结构性洞察（今日实验链汇合）**：损伤记忆的价值需要损伤通道；**校准快层 + WM 否决已把 p_hazard 跨世界损伤通道关闭**（h1b3 零损伤、本 pilot 20 原子/200 命互证）——跨世界危险记忆在其上无增益空间；其登记价值（episodic 线 +3.44）只对损伤率 8.13/100 的会挨打控制器成立。
- 工程资产（诚实遗留）：坐标无关的 rel 原子管线（平移不变性测试钉死、akoff 对照随坐标改变）、BASE 对账逐位一致、505 测试 exit 0——移植机制本身已建成待用，缺的只是有方差的目标场景。
- **下一步方向（登记，不执行）**：移植价值检验需要**损伤通道开放的目标场景**（更高危险密度/更低快层覆盖的世界家族）——与 H2 开放环境线在此汇合；p_hazard 带上不再重试。
