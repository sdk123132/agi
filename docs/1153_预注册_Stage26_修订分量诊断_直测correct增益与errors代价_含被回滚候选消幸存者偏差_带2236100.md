# 1153 预注册：Stage26 **修订分量诊断** —— 直测 `Δcorrect` 与 `Δerrors`，**同时记录被回滚候选以消幸存者偏差**（带 2236100）

- 真实日期：**2026-11-14**（开工实测 `Get-Date` = **00:31:42**；本文 00:3x 落盘，**先于任何执行**）
- 线：**chain**（上轮亦 chain，但本轮是**机制确证**不是铺量；主线候选均阻塞于 owner 或需新预注册，见 §6）
- 类型：**机制确证实验预注册**（硬规则 2）
- 上游：1150（更正：预喂不改链）→ 1152（**H-size 方向被否证**：规模越大条件边越多；提出定性解释待验证）→ **本文**
- 新带：**2236100–2237899**（chain 轴；grep results/*.json 核实 **non-hash hits = 0**；2238100 亦空闲留后备）
- 产物（预定）：`results/stage26_rank_components_2236100_20261114.json`（拒绝覆盖）
- 代码（预定）：`scripts/stage26_rank_components.py` + `scripts/_mk_stage26.py`
- **src/ 与装置字节不动**；不改 1150/1152 原文。

gaps_considered: none

---

## 0. 先更正上一轮的一处未核实断言（**本代理第三次同类错误**）

docs/1152 §8 与状态 `next_chain` 称「journal 的 rank 分量**已存在**，**纯离线零新带**即可验证」。

**本轮开工核实：该说法不成立。** Stage25 产物 `stage25_validation_dose_2234100_20261114.json` 的每条记录只有
`eligible/steps/n_fit_fed/D_cond_edges/n_edges/weak/strong/validation_len/revise_entries`——**没有 journal，没有 errors/coverage/width**。
`revise_entries` 只是**计数**，不含分量。

⇒ **必须重跑命并记录分量，需要新带**。**1152 原文不改**（硬规则 4），以本节为更正。

**这是本代理连续第三次「未核实就下断言」**（1147 预加宽解释 → 1150 更正；1152 的「离线可取」→ 本文更正）。**纪律加严：凡声称「某数据已存在/可离线取」，必须先打开产物核实字段，再写进文档。**

## 1. 要回答的唯一问题

docs/1152 §5 的定性解释：`rank = (−correct, errors, width)`，`correct = coverage − errors` **领先**；分裂子边在原边答错/不覆盖处**新增答对**，**大评分集下该绝对计数增益压过 errors 恶化** ⇒ 更易被接受。

**本轮直接测这个机制**，不再靠推断。

## 2. 设计：两条件（S600 vs H600），机制冻结，纯观测包装

沿用 Stage25 的 S600/H600 两条件（**同规模 600，只差来源**——1152 已证该对比来源效应最强 +37.7%）。每族 **20 种子 × 2 条件 = 40 命**，2 族共 **80 命** + 留出采集 20 + 门核验 ≈ **112 命**。

**观测包装（scripts 层，src/ 不动）**：子类 `DiagLearner(ChainLearner)` **只重写 `revise()`**：
1. 调 `super().revise()` 得到 entries（**行为完全由原实现决定**）；
2. 对每个 `kind in {accept, rollback}` 且 `proposed is not None` 的 entry，从 `candidate` 解析出 **kind（widen/split）**，并**在当时的评分集快照上**重算该候选的分量贡献；
3. **只读不改**：不修改 `self.chain`、不修改 entries、不影响接受决策。

**关键实现细节**：`super().revise()` 内部已改变链，故**不能事后用最终链重算**。采用**在调用前后捕获 `self.validation` 快照 + 逐个候选用 `_rebase` 的等价只读构造**：
- 对 **split**：取 `candidate.new_claim`，在快照上算 `coverage_child / errors_child`；
- 对 **widen**：取 `candidate.new_effect` 覆盖到 `target_id` 的**副本链**上算总分量差；
- **为避免改动原链，一律在 `self.chain.copy()` 上操作**。

**若无法在包装内无副作用地重建候选**（例如 `_pending` 已被清空），则**降级为只记录 journal 已有的 `incumbent`/`proposed` 分量差**（这两个字段**确实存在于 entries**，见 learn.py:339/340/355），并在产物中标注 `component_source: "journal_only"`。**两条路径都预先声明，执行时如实标注走了哪条。**

## 3. 观测量（每条候选一行，**含被回滚者**）

| 字段 | 含义 |
|---|---|
| `kind` | widen / split |
| `accepted` | True/False（**被回滚的也记**） |
| `val_len` | 该次 revise 时的评分集规模 |
| `d_correct` | proposed.correct − incumbent.correct |
| `d_errors` | proposed.errors − incumbent.errors |
| `d_coverage` | proposed.coverage − incumbent.coverage |
| `d_width` | proposed.width − incumbent.width |

**消幸存者偏差**：1152 的解释只看了「最终存活的条件边」，**被回滚的候选从未被观测**。本轮**两类都记**，可直接比较「接受组 vs 回滚组」的分量结构。

## 4. 判词树（**冻结，自上而下首个命中**；**含正反双向**，修正 1152 的设计不足）

**主检验**：split 候选中，**`d_correct > 0` 的比例**在 S600 与 H600 之间的差（命级配对 bootstrap B=10000，阈 **15pp** 且 CI 排除 0）；**辅助**：`d_errors > 0` 的比例差、`d_correct` 均值差。

1. C-device 失败 ⇒ `device_selfcheck_failed_refused`
2. C-leak 泄漏 > 0 ⇒ `holdout_leak_refused`
3. **C-obs 失败**（包装改变了接受决策：与未包装对照的 edges 不逐位一致）⇒ `observation_invasive_refused`
4. 任一条件无 split 候选 ⇒ `no_split_candidates_zero_information`
5. **S600 的 split `d_correct>0` 比例显著高于 H600**（≥15pp，CI 排 0）⇒ **`stage26_correct_gain_explains_source`**（**1152 解释获支持**）
6. **反向显著**（H600 高于 S600）⇒ **`stage26_correct_gain_reversed`**（**解释被否证，须另找**）
7. 比例差不显著，但 **`d_errors` 结构显著不同**（接受组 vs 回滚组的 errors 分布差异，CI 排 0）⇒ **`stage26_errors_side_dominant`**
8. 其余 ⇒ **`stage26_mechanism_not_explained`**（**如实记：定性解释未获数据支持**）

**分族一并报**；族级达标不升格为池化结论。

## 5. 门（必备）

- **C-device**：自检命 validation 非空且 revise 产非空 journal。
- **C-leak**：H 条件留出 anchor 与学习 anchor 交集 = 0。
- **C-obs（本轮核心）**：**包装 vs 未包装**在同种子下 `(alive, steps, edges)` **逐位一致**（5 命）⇒ 证明纯观测无副作用。**这是本轮最重要的门**——若包装改了决策，全部读数作废。
- **G 零漂移**：同种子重跑逐位一致（5 命）。
- **C-frozen**：AST 比对 `run_life`/`classify`/`boot_*`/`LifeAgent` 全部方法与 Stage25 逐字一致（**只有 learner 类被替换为子类**）。

## 6. 可行性三件套（硬规则 2）

1. **效应量与分辨率**：1152 实测 S600 条件边 8.36 vs H600 5.21（+37.7%）。每命 split 候选数约与 revise_entries 同量级（Stage25 自检 19 条/命，实际学习命更多）。**40 命/条件 × 每命数十候选 ⇒ 候选级样本充足**；命级配对 40 对，15pp 阈可检出（1137 用 30 命检出 28.3pp）。
2. **地板效应**：若某条件 split 候选极少（<5/命）则比例估计不稳 ⇒ **同时报候选绝对数**；若任一条件总 split 候选 <30 则判 `no_split_candidates_zero_information`。
3. **先验与真值距离**：1152 的解释是**定性推断**，从未测过分量；**判词树含 reversed 与 not_explained 两条否证分支**，不预设成功。

## 7. 为什么本轮仍推 chain（两线交替说明）

主线当前候选：①**世界难度低维化再分层**（1149 留下的唯一可救路径，需新预注册，可做）；②加带（owner）；③换机制 p_body（需两道预门）；④采纳（owner）。
chain 当前候选：**本轮的机制确证**——它**决定 chain 的核心解释是否成立**，且 1152 刚否证了一个假说，**若不查清机制就换线，会留下一个悬空的错误解释**。
**判断：先做机制确证（一轮），下轮回主线做世界难度低维化。** 如实记此权衡，不假装严格交替。

## 8. 资源与纪律

- 实测 FreePhysicalMemory **12.47GB ≥ 8GB ⇒ workers ≤ 4**；单进程顺序。
- **CPU 半分**：`ProcessorAffinity = 0xFFFF`；`BelowNormal`；**绝不结束或修改其他应用进程**（开工查得两个 `本地ai\mtkenv` python，**不碰**）。
- 规模约 112 命（Stage25 为 202 命/57.8s，预计本轮更快）。
- **日期纪律**：开工实测 00:31:42；全部文档与产物名用 **20261114**。
- **新增纪律（本轮教训）**：声称「数据已存在/可离线取」前**必须打开产物核实字段**。

## 9. 代价与限制（预先声明）

1. **单带**：正结果须独立带复现（硬规则 3）。
2. **留出样本共享**（每族一次采集复用）⇒ CI 可能偏窄（**九轮未解决**）。
3. **包装可能降级为 journal_only**（§2），届时分量粒度较粗，如实标注。
4. **候选级样本非独立**（同命内多候选相关）⇒ **主检验用命级配对 bootstrap**，候选级只作描述。
5. 不判存活；不声称决策层收益；**1129 的 76.8% 与 1131 的 12.9% 仍禁引**。

## 10. 预注册自查

- [x] 先落盘后执行；编号 1153 接续 1152，落盘前验唯一
- [x] gaps_considered 行首 none
- [x] **主动更正上轮未核实断言**（journal 不在产物中），并加严纪律
- [x] **含被回滚候选**，消幸存者偏差
- [x] **C-obs 硬门**证明包装无副作用；两条实现路径预先声明
- [x] 判词树冻结，**含 reversed / not_explained 否证分支**（修正 1152 设计不足）
- [x] 可行性三件套齐备；候选级非独立性已声明，主检验用命级配对
- [x] 两线权衡如实说明，不假装严格交替
- [x] 带号 grep 核实空闲；资源 12.47GB、affinity 0xFFFF、BelowNormal、不碰他人进程
- [x] 日期真实 2026-11-14（实测 00:31:42）