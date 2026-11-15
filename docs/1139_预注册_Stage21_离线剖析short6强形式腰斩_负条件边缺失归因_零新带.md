# 1139 预注册：Stage21 离线剖析 sparse_short6 强形式腰斩 —— 负条件边缺失归因（chain 线，零新带）

- 真实日期：2026-11-14（本机时钟 00:1x 落盘，**先于任何执行**）
- 线：**chain**（owner 北极星：架构能用优先，论文顺带）
- 类型：预注册（硬规则 2：本文落盘后才写分析脚本执行）
- 上游：1137/1138（Stage20：strong 池化 Δ+28.3pp 实质，但 **sparse_short6 holdout strong 92.9%→50.0% 腰斩**、sparse_8 非实质；机制假设未验证）→ 本文（离线归因）
- **零新带、零新生命**：只读 `results/stage20_strong_contrast_2228100_20261113.json`（含 120 命两臂 edges 全明细）。**不占带号、不入 band 账**。
- **资源（owner 2026-11-13 纪律）**：FreePhysicalMemory=**13.22 GB ≥8GB**（允许 workers≤4），但本轮为**纯离线读 JSON**，单进程、瞬时完成，**无需跑生命**；若需启动进程则设 BelowNormal + **ProcessorAffinity=0xFFFF**（只用前 16 逻辑处理器，后 16 留 owner 外部 GLM 清算）；**不结束或修改任何其他应用进程**。
- **防重叠**：开工核实**上轮门禁仍在运行**（PID 117336 + pytest 142592）⇒ **本轮不重复发起门禁**，待其完成后读取。
- 代码：**scripts 层新脚本** `scripts/stage21_strong_collapse_diag.py`。src/、registered_*、信任根一字不动。
- 产物：`results/stage21_strong_collapse_20261114.json`（拒绝覆盖，只追加）。

gaps_considered: none

本轮未引用 forward claims registry 的 claim ID（用 none）；十项空隙分析（硬规则2 可行性预检配套）：①动机——1138 的 short6 腰斩机制假设未验证，且这是最省算力的下一步；②数据可得性——已核实产物含每命 edges（id/when/lo/hi/support/refutations），**但不含 journal**，故原计划「读 accept/rollback」**不可行**，改用 edges 结构归因（**此偏差显式声明**）；③判别力——strong 失败可分解为「缺正条件边」/「缺负条件边」/「两者皆缺」，计数判别；④跨族对照——sparse_8 作对照族；⑤零新带零新生命；⑥不动 src/；⑦不改 1138 原文；⑧判词先冻结；⑨外部 GLM 报告经核验为占位无实质发现，不采纳；⑩编号 1139/1140 接续 docs_cursor=1138 已核唯一。

---

## 1. 背景与本轮唯一问题

Stage20（1138）测得 strong 在 holdout 臂大幅降低，且**几乎全部来自 sparse_short6**（92.9%→50.0%）。1138 §4 提出机制假设（short6 证据更密、留出与学习条件分布差异更大 ⇒ 候选更难胜出），但**未验证**。本轮唯一问题：

> **short6 在 holdout 臂的 strong 失败，是「负条件边缺失」还是「正条件边缺失」？（离线归因，零新带）**

## 2. 设计（冻结）

对 Stage20 产物中每条 **eligible** 学习命，按臂按族统计其觅食边集合：
- `pos_cond`：存在 `when` 非空且 `lo>0` 的边；
- `neg_cond`：存在 `when` 非空且 `hi<=0` 的边；
- `strong = pos_cond AND neg_cond`（与 1138 判据逐字一致）；
- **失败分解**（仅对 `strong=False` 的命）：`only_pos`（有正无负）、`only_neg`（有负无正）、`neither`（两者皆无）。
- 辅助量：每命觅食边总数、条件边数、`when` 长度分布、跨零加宽边数、support/refutations 总量。

**对照**：sparse_8 vs sparse_short6；self_val vs holdout_val。

**数据限制（显式声明）**：产物**不含 journal**，故**无法**直接测 accept/rollback 差异；本轮只能做**结构归因**（缺哪类边），不能断言「候选被回滚」。若需后者，须另跑带 journal 记录的实验（新预注册）。

## 3. 判词树（冻结，首个命中即判）

1. 数据缺失或 eligible 数为 0 ⇒ `data_insufficient_refused`。
2. **short6 holdout 的 strong 失败中 `only_pos`（缺负条件边）占比 ≥ 0.7** ⇒ **`stage21_negative_conditional_missing`**（腰斩主因=负条件边缺失）。
3. short6 holdout 失败中 `only_neg`（缺正条件边）占比 ≥ 0.7 ⇒ **`stage21_positive_conditional_missing`**（主因=正条件边缺失）。
4. 失败中 `neither` 占比 ≥ 0.7 ⇒ **`stage21_both_conditionals_missing`**（链几乎未条件化）。
5. 上述均不满足（失败模式混合）⇒ **`stage21_mixed_failure_modes`**（无单一主因，如实报分布）。

**边界**：纯结构归因，**不判存活、不判因果机制成因**（缺边是现象，回滚/证据不足是可能原因，本轮不区分）；不采纳、不改默认值、不触 src/。

## 4. 可行性预检三件套（硬规则 2）

1. **效应量与分辨率**：1138 中 short6 holdout strong=14/28 ⇒ **14 条失败命**可分解；计数分辨率 1/14≈7pp，70% 阈可判。
2. **地板效应**：若 14 条失败全为同一模式则判别明确；若均匀混合则判词 5，如实报。sparse_8 holdout 仅 2 条失败，**样本过小只作对照不作判据**。
3. **先验与真值距离**：1138 假设倾向「候选更难胜出」，若成立应表现为条件边整体减少（`neither` 或 `only_pos`）；但**不预设**，两侧都接受。

## 5. 已知代价与诚实声明

- **无 journal**：不能区分「候选被回滚」与「反例证据不足未提出候选」。**本轮结论只到「缺哪类边」为止**。
- **单带离线**：结论限于 Stage20 那一批数据，不外推。
- **sparse_8 失败样本仅 2**：不足以做族间统计检验，只作描述性对照。
- **外部清算**：`inbox/glm_audit_night_20261113.md` 经读取，**§1 核心发现/§2 总账/§3 行动清单均为占位符**，分报告未生成 ⇒ **本轮无实质发现可采纳**，按数据记录，不据其改状态、不代写编号文档。

## 6. 资源与纪律

- 纯离线读 JSON，单进程瞬时；不跑生命、不占带、不装依赖；AC922 禁用。
- results/ 只追加；src/ 与 registered_* 与信任根一字不动；不改 1138 原文。
- 日期诚实：真实本机日期 **2026-11-14**（已过午夜），禁未来日期。
- 防重叠：上轮门禁仍在跑，不重复发起。先预注册再执行。

## 7. 执行清单（落盘后按序）

1. 写 `scripts/stage21_strong_collapse_diag.py`（只读 Stage20 产物，按族按臂分解 strong 失败模式）。
2. 执行（纯离线，无需 running 长跑标记；仍按纪律写后清）。
3. 写结果文档 1140（判词 + 失败模式分布 + 族/臂对照 + 无 journal 限制）。
4. 更新 auto-state + 读取上轮门禁结果（不重复发起）+ 当日日志。