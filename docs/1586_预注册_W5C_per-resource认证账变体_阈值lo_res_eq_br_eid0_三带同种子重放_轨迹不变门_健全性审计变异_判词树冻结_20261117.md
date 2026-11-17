gaps_considered: none

> **撞号改号注（2026-11-17 08:0x）**：本件原编号 1580（落盘 mtime 07:45:10），与并发执行者「协作续班」撞号（面值本件先落盘 07:45:10 vs 其 07:47:13——按其公布方案仍让号，事实留痕）；按其在 auto-state 公布的改号方案（1583-1586 预留 + 其后续接）改号为 **1586**。本件正文与判词不变；引用的产物/脚本/日志名保留创建时编号（如 `results/d7_w5c_perres_1580.json`），doc↔产物映射以本注为准。

> **本轮限定（须同引）**：①对象=1585 确认的污染链接的**候选修复检验**：认证阈值从全局 `lo_act` 换为 per-resource 下账 `lo_res = br[eid][0]`（1584/1585 已证明该账在 W1 per-resource 世界族内从未被污染——food-10 事件中 br 全程停在先验 0.6）；②**同种子重放**（三带 8100 命，零新种子零新带）；③**agent/probe 行为不变**：变体只改 cert 记账门（runner 内两行），agent.act 与 probe 目标（用 br）不动 → 轨迹不变门（energy_timeline 逐位）是本件 G0；④零 src 改动（变体 runner 是 scripts 层逐字拷贝 + 两行改动）；⑤**采纳归 owner**——本件是修复候选的检验轮，不是采纳轮；⑥冻结门槛（1e-4/0.8/0.9/30000）不动。

# 1586 — 预注册：W5C per-resource 认证账变体——阈值 lo_res=br[eid][0]，三带同种子重放，轨迹不变门 + 健全性审计变异（判词树冻结）

- 日期：2026-11-17（真实本机日期）
- 线：GLM 通宵续班二 / 战线 B（1585 下一座山条件的第一个具体候选）
- 前序：1576（strict_none）→ 1584/1585（chain_complete 构造性归因）→ **本件**
- 脚本：`scripts/d7_w5c_perres_1580.py`（新建；run_life_w5 逐字拷贝 + cert 门两行改动 + 无新增随机源）
- 产物：`results/d7_w5c_perres_1580.json`（只追加，拒绝覆写）

---

## 一、机制与预声明预测（冻结）

**变体定义**：runner 内 cert opp 记录门由 `sep > SEP_TOL and (fact or d_obs <= lo_act)` 改为 `sep > SEP_TOL and (fact or d_obs <= lo_res)`，记录字段 `lo_act` 改记 `lo_res`；其余（br/lo_act/lo_know/hi 的全部更新规则、agent、probe、env）逐字不动。离线评分沿用 score_with_energy（用记录的阈值字段），rescore/cell_stats/strict 逐字 import。

**健全性论证（预声明，供 T5 审计）**：W1 per-resource 世界族中 interaction_radius ~ U[0.6, 1.6] → 先验 lo0=0.6 ≤ r 恒成立；命中阈值 0.75·d_hit（MARGIN_REL=0.25）且 d_hit ≤ r → 0.75·d_hit < r 恒成立 → **lo_res ≤ r 对一切资源一切时刻恒成立**（阈值永不超过真半径）——全局账的污染通道（跨资源 max）在变体下结构性关闭。残余 wrong 只能来自噪声边缘（d_obs 的噪声把 d_true>lo_res 拉到门内）。

**量化预测（预冻结，来自 1585 读数）**：①旗舰 b0.30_n1_k2.00 在 C 带变体流下 **0 wrong**（trap 10 opp 的 mean_d ∈ [0.5125, 0.6884]，变体门 0.6−2σ=0.50 < 0.5125 全部不成 claim；步 123 d_obs=0.5642 也不成）；②A/B 带旗舰本就 0 wrong，变体下预测仍 0（A/B 流中 lo_act 恒 0.6=lo_res，**变体与全局只在 miss 下沉窗口有差异**——新记 opp 可能引入新 wrong，方向未知，如实报）；③变体 base（band0/n1/k0）预计 ≈ 94% × 原 opp 数（d_obs ≤ 0.6 占比 1585 实测 94.0–94.6%）；④购买格（n>1）near 门用记录阈值 → 触发减少 → 存活轻微上升、保留率结构变化，如实报。

## 二、设计（冻结）

| 项 | 冻结值 |
|---|---|
| 世界/带 | 与 1570/1574 全同：σ=0.05、passive=0.5；Band A=2416000/2417000/2418000、B=2419000/2421000/2422000、C=2425000/2426000/2427000，各 2700 命同种子 |
| 变体 runner | 逐字拷贝 + cert 门两行（lo_res）；br 更新规则逐字不动 |
| G0（轨迹不变） | 每命 energy_timeline 与存档 new_rows_full 对应条目**逐位**；alive/meals 与存档 rows[] 摘要相等 |
| 评分 | 变体流上 rescore 108 格 ×3 带；base=变体流 baseline_pooled；retention=cell/base_variant（族内口径，预声明）；**跨规则投降比** base_variant/base_global 只报不判 |
| strict 判据 | 同 1570（CP ≤1e-4、ret ≥0.8、surv ≥0.9、n_cert ≥30000） |
| 家族 | **family45 = 1570 全局规则下的 strict_common_cells**（跨规则检验：变体是否让这 45 格在三带全 strict）；另算变体内部三带 strict 家族（次读数） |

## 三、判词树（冻结，序即互斥序）

```
W5C_G0_drift_fail          任一命轨迹不变门败，或变体 base==0
W5C_G5_no_denominator      候选格 n_cert 全 0
W5C_RES_below_30k          候选格最大 n_cert < 30000
W5C_flagship_strict_three  旗舰 b0.30_n1_k2.00 三带 strict（变体读数）→ headline=「per-resource 账修复使主端点三带严格达标」
W5C_flagship_two           旗舰恰两带 strict
W5C_flagship_one           旗舰恰一带 strict
W5C_family_majority        旗舰不过但 family45 中 ≥23 格三带 strict
W5C_family_minority        family45 中 1–22 格三带 strict
W5C_strict_none            family45 0 格三带 strict（修复候选判死——也是硬结论）
```

**判前解读预声明（冻结）**：flagship_strict_three ⇒ 修复候选成立、呈 owner 采纳评审（**不等于采纳**，且 headline 必须带「W1 世界族内可证健全」限定）；family_majority/minority ⇒ 部分修复，按格归因（小 k 边缘 vs 污染格）；strict_none ⇒ 变体在 A/B 引入的新 wrong 超过它在 C 移除的 wrong（如实判死）。

## 四、变异（冻结）

- T1 轨迹不变：8100 命 energy_timeline 逐位 + alive/meals 相等（G0 的变异化）。
- T2 变体流自洽：每 opp 记录的 lo_res == 该命重放时 br[eid][0]（两路：runner 记录 vs 1584 插桩规则重推导——抽样 1000 opp 核对）。
- T3 **健全性审计（oracle 只作审计不作判据）**：变体流每 opp 的记录阈值 ≤ 世界重建 r_i（1585 r_map 逐位法）；预声明违例预期 0，任何违例 → 记入 limits 并降级 headline。
- T4 零漂移：变体 rescore 两遍逐位。
- T5 H8 树可达 8 case GREEN → `results/w5c_h8_schema_1580.json`。
- T6 CP 自检（0/45000 闭式 + 1/2734）。
- T7 跨规则投降表（三带 base_variant/base_global，只报）。
- T8 无回退披露（购买语义未动）。
- T9 零 src 改动声明。

## 五、可行性三件套

1. **效应量与分辨率**：旗舰 C 带 9 wrong 的移除预测（§一.①）来自 1585 已锁定读数；变体 base 预计 ~4.4 万/带，RES 门 30000 余量充足；率轴变化方向在 A/B 有不确定性（miss 下沉窗口新增 opp），判词树对此已有 strict_none 兜底分支。
2. **地板**：变体流非空（94% 占比实测）；无全零风险。
3. **先验与真值距离**：本件判据全部 agent 侧（变体流）；oracle（r_i）只进 T3 审计变异；轨迹不变门用存档逐位对照，无先验盲区。

## 六、执行纪律

预注册先落盘 → H8 --schema-only → 全量执行（workers 8、below-normal、预计 ~10 分钟；与门禁套件并存时让 CPU 正常竞争）→ 产物落盘 → 结果文档（测量期间不写 docs）。确定性归约 (band,seed)；产物只追加。

## 七、诚实边界

只可写：三带变体流全读数（含新增/移除 opp 统计、失败格）、判 W5C_*、健全性审计结果、跨规则投降表。
**不得**写：「修复已采纳」（owner 决定）；「变体可部署/在线健全」（本件是 scripts 层离线装置检验，非 src 基线改动，硬规则 1 流程未走）；「三带严格=普适」（W1 per-resource 世界族限定；σ=0.2 基线世界下 0.75d<0.4σ+kσ 关系未检验——headline 必须带世界族限定）；「全局账规则被证伪」（1585 已确认它是冻结装置设计原样）。
