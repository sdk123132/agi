# 1193 — 结果：引文滚雪球——ExoPredicator 三上游核实 + Generative Agents 衰减一手确认 + VisualPredicator 部分重叠披露

gaps_considered: none

- 日期：2026-11-14（真实本机时钟，开工 04:13 实测）
- 线：chain（文献查新，只读，零新带零新生命，未跑实验）
- 预注册：docs/1192（先落盘后检索）
- 前序：docs/1183（ExoPredicator 精读）、docs/1191（手稿 v6）

## 判词：`snowball_verified_overlap_found`

四项待核全部核实、无一不存在、题录多源一致；**但发现 VisualPredicator 与本文存在部分重叠（best-so-far 接受-拒绝），按预注册「发现重叠必须披露并降级定位」分支处理**。同时 Generative Agents 衰减细节一手确认，v6 [14] 可从「转引」升级为「一手」。

**数据读数优先于标签**：本判词不是「定位被推翻」。本文三项核心要素（可作废认证 / 接受-回滚账本 / 可审计硬约束）仍未被任何上游覆盖；重叠仅在「接受-拒绝」这一较宽环节，与 1183 对 ExoPredicator「候选提出—评分同构」的承认属同一性质。下文 §5 给出精确划界。

## 1. 四项逐条核实

### S1 — Chitnis et al. 2022（NSRTs，cluster-and-intersect 算子学习）

- **Q-a 题录（多源一致）**：Rohan Chitnis, Tom Silver, Joshua B. Tenenbaum, Tomás Lozano-Pérez, Leslie Pack Kaelbling. *Learning Neuro-Symbolic Relational Transition Models for Bilevel Planning*. **IROS 2022, pp. 4166–4173**. arXiv:2105.14074（v1 2021-05-28，v3 2022-06-30 标注「IROS 2022 final version」）。
  - 来源：arXiv abs 一手页 + ExoPredicator 参考文献 bib8 + VisualPredicator 参考文献 bib4 + 作者主页 rohanchitnis.com + predicators 官方仓库（均列 IROS 2022）。页码 4166–4173 来自两篇下游论文参考文献（一致），IEEE Xplore 文献号 9981440。
- **Q-b 核心机制**：NSRTs = 符号组件（前提/效果，关系型）+ 神经组件（连续参数采样器）；外层符号 AI 规划引导内层神经连续规划；从数十至数百条演示学习；**cluster-and-intersect 算子学习**（按效果聚类、对可行状态取交集得前提）。
- **Q-c 三要素 + 修订循环**：可作废认证=**无**；接受-回滚账本=**无**；可审计硬约束=**无**（神经采样器是概率黑箱组件，与本文「拒绝概率黑箱」取向相反）；修订循环=从演示批量拟合，非离散反例驱动的 incumbent 比较。**它不建模外生过程**（外生过程是 ExoPredicator 的新增；ExoPredicator §A.4 继承的是其「每效果至多一个过程」的聚类约束）。
- **Q-d 对 v6 影响**：v6 §2.5 已引「每效果至多一个外生过程继承 Chitnis 2022」——**核实成立**，可补确切题录与页码。无新重叠。
- **核实层级**：[一手摘要] + [下游全文转述机制] + [题录多源]。**未读 Chitnis 2022 全文**（机制描述基于摘要 + 两篇下游论文对其 cluster-and-intersect 的转述，一致）。

### S2 — Silver et al. 2023（Predicate Invention，propose-then-select）

- **Q-a 题录（多源一致，含官方出版页）**：Tom Silver, Rohan Chitnis, Nishanth Kumar, Willie McClinton, Tomás Lozano-Pérez, Leslie Pack Kaelbling, Joshua B. Tenenbaum. *Predicate Invention for Bilevel Planning*. **AAAI 2023, Proceedings of the AAAI Conference on Artificial Intelligence, 37(10), 12120–12129**. DOI **10.1609/aaai.v37i10.26429**. arXiv:2203.09634（v1 2022-03-17，v3 2025-05-27）。出版日 2023-06-26。
  - 来源：AAAI OJS 官方出版页（一手，给出完整卷期页码与 DOI）+ arXiv abs + DBLP conf/aaai/SilverCKMLKT23 + ACM DL + 多篇下游参考文献（页码 12120–12129 一致）。
- **Q-b 核心机制**：从演示学习谓词，免去手工状态抽象；**优化一个可处理但忠实于高效规划目标的代理目标（surrogate objective）**，在从语法抽取的谓词集上做**爬山搜索（hill-climbing）**；需约 50 条专家规划演示（VisualPredicator §5.3 转述）。
- **Q-c 三要素 + 修订循环**：可作废认证=**无**；接受-回滚账本=**无**（爬山是 argmax 式选择，无逐条 incumbent 比较与回滚记账）；可审计硬约束=**无**；修订循环=propose-then-select 批量选择。**这正是 1183 已承认的「候选提出—评分—选择」同构环节的更早来源**（ExoPredicator §5.3 明引 Silver 2023 为该方法论来源）。
- **Q-d 对 v6 影响**：v6 §2.5「候选提出—评分环节同构」的承认**应把 Silver 2023 列为该环节的更早一手来源**（比 ExoPredicator 更早）。无新重叠（属已承认环节的溯源）。
- **核实层级**：[一手摘要 + 官方出版页题录] + [下游全文转述机制]。**未读 Silver 2023 全文**。

### S3 — Liang et al. 2024/2025（VisualPredicator，在线 NSP 发明）⚠ 部分重叠

- **Q-a 题录（多源一致）**：Yichao Liang, Nishanth Kumar, Hao Tang, Adrian Weller, Joshua B. Tenenbaum, Tom Silver, João F. Henriques, Kevin Ellis. *VisualPredicator: Learning Abstract World Models with Neuro-Symbolic Predicates for Robot Planning*. **ICLR 2025 (Spotlight)**. arXiv:2410.23156（v1 2024-10-30，v2 2025-02-28）。
  - 来源：arXiv abs 一手页（标注 ICLR 2025 Spotlight）+ ICLR 2025 proceedings + DBLP conf/iclr/LiangK0WTSHE25 + Princeton 机构库。**注意年份**：arXiv 2024、会议 ICLR 2025；ExoPredicator 以「Liang et al. 2024」引用（按 arXiv 年）。
- **Q-b 核心机制（一手全文 §1–§8 + 附录 A/B/C 已读，C.2 后截断）**：Neuro-Symbolic Predicates（NSP）= 调用 VLM 的 Python 代码片段（感知）+ 算法逻辑（derived 谓词）；**在线**发明（无演示，从零探索）；三策略提议（Discrimination / Transition Modeling / Unconditional Generation）；谓词选择用分类准确率 + 简洁性目标做 GBFS；HLA 学习扩展 Chitnis 2022 cluster-and-intersect，加最小复杂度乐观前提。
- **Q-c 三要素 + 修订循环（关键）**：
  - 可作废认证=**无**。支持集是 transition dataset，无认证锚点、无证立追踪、无「支持被撤回则结论作废」的记账。
  - **接受-回滚账本=部分重叠（必须承认）**：Algorithm 1 第 1–2 行初始化 ρ_best=−∞（最佳训练解题率）、ν_best=∞（最少失败计划数）；第 6–7 行**仅当 ρ_i>ρ_best 或（相等且 ν_i<ν_best）才更新 best**；第 15 行返回 best。**这是一种 best-so-far 接受-拒绝：不优于现任就不接受**。与本文 revise() 的「proposed.rank < incumbent.rank 才接受」在「不更优则拒绝」这一逻辑上同构。**但它不是逐条 journal**（无每次接受/拒绝的审计记录）、**不是可作废**（best 模型不会被后续反例「作废」，只是被更优者替换）、**无回滚到历史版本的记账**。
  - 可审计硬约束=**无**。谓词是调用 VLM 的 Python 程序（概率黑箱感知）；无哈希链/重放/锚点/默认逐位复现；目标函数是 solve rate 与 planning budget，非可审计性。
  - 修订循环=**失败驱动**（§4 两类规划失败 Infeasible / Not satisficing 驱动学习；§5.2 在性能停滞时提议新谓词）——与本文「反例驱动修订」在动机上相近，但实现是批量重选谓词集 + 重学 HLA，非离散反例的逐条 incumbent 比较。
- **Q-d 对 v6 影响（两项更正建议）**：
  1. **§2.5 划界表须新增 VisualPredicator 一行并承认 best-so-far 接受-拒绝重叠**：本文「接受-拒绝」逻辑并非首创（VisualPredicator 已有）；本文独有增量精确为「**可作废认证 + 逐条接受/回滚 journal + 可审计硬约束**」，而非「接受-拒绝」本身。这与 1183 对 ExoPredicator 的承认一致，但 VisualPredicator 的重叠更靠近「接受」环节，须单独写明。
  2. **划界依据须落到具体差异**（沿用 1183 纪律，不能只说「不同」）：VisualPredicator 的 best 跟踪是「整模型解题率标量比较 + 无记账」；本文是「逐条候选的 rank 比较 + journal 留痕 + 支持集可作废」。差异可检验：有无 per-proposal 审计记录、有无支持撤回触发作废。
- **核实层级**：[一手全文 §1–§8 + 附录 A/B/C，C.2 后未读完] + [题录多源]。

### S4 — Generative Agents（arXiv:2304.03442）衰减细节一手确认

- **Q-a 题录（一手）**：Joon Sung Park, Joseph C. O'Brien, Carrie J. Cai, Meredith Ringel Morris, Percy Liang, Michael S. Bernstein. *Generative Agents: Interactive Simulacra of Human Behavior*. **UIST '23**（The 36th Annual ACM Symposium on User Interface Software and Technology, 2023-10-29–11-01, San Francisco）. DOI **10.1145/3586183.3606763**. arXiv:2304.03442。
- **Q-b 机制（§4.1 Memory and Retrieval 一手逐字核实）**：
  - **Recency**：「an exponential decay function over the number of sandbox game hours since the memory was last retrieved. Our decay factor is **0.995**」——指数衰减，因子 0.995，按「上次检索以来的游戏小时数」。
  - **Importance**：直接让 LLM 输出 1–10 整数分（mundane→poignant），在记忆创建时生成。
  - **Relevance**：记忆文本嵌入与查询嵌入的**余弦相似度**。
  - **最终评分**：三分量 min-max 归一化到 [0,1] 后**加权求和** score = α_recency·recency + α_importance·importance + α_relevance·relevance，**所有 α=1**。
- **Q-c 与本文关系**：这是**记忆检索加权**（决定哪些记忆进入 prompt），**不是证据 TTL/作废**（记忆不被删除或证立撤回，只是检索权重随时间衰减）。与本文「可作废认证因果链」层次不同——**不得把 Generative Agents 当作证据作废先例**（沿用 1179 对 FOREVER「回放调度非证据 TTL」的同类纪律）。
- **Q-d 对 v6 影响（一项升级）**：v6 [14] 的 recency×importance×relevance 细节此前标注「转引自 [9]，未一手验证」——**现已一手核实属实，可升级为 [一手全文 §4.1]**，并补确切衰减因子 0.995 与「加权求和 α=1」。**同时须保留层次限定**：它是检索加权而非证据作废。
- **核实层级**：[一手全文 §1–§6，§6.5 后截断；§4.1 完整读到]。

## 2. 判词树落点说明（预注册冻结分支）

预注册 1192 设五分支。本轮落 `snowball_verified_overlap_found`，理由：
- 四项全部核实 ⇒ 非 partial / blocked / refuted。
- VisualPredicator best-so-far 接受-拒绝构成「接受」环节的部分重叠 ⇒ 触发「发现重叠必须披露并降级定位」分支，**不落入 positioning_holds**（尽管核心三要素未被覆盖）。
- **诚实声明**：此判词不表示本文新颖性被推翻。被覆盖的是较宽的「接受-拒绝」环节；本文主张的可作废认证 + 逐条 journal + 可审计硬约束三项仍独有。降级的是「接受-拒绝首创」这一**过宽表述**，而非核心贡献。

## 3. 对 v6 的更正建议（只写入本文档，不改 v6 原文，硬规则 4）

| 编号 | 位置 | 建议 |
|---|---|---|
| C1 | §2.5 划界表 | 新增 VisualPredicator（Liang 2024/ICLR2025, arXiv:2410.23156）一行；承认 best-so-far 接受-拒绝重叠；本文独有增量精确为「可作废认证 + 逐条接受/回滚 journal + 可审计硬约束」 |
| C2 | §2.5 / §6 新颖性表述 | 凡「接受-拒绝」字样不得声称首创；划界依据落到「有无 per-proposal 审计记录 / 有无支持撤回触发作废」 |
| C3 | §2.5 候选提出—评分同构 | 把 Silver 2023（AAAI 37(10):12120–12129, DOI 10.1609/aaai.v37i10.26429）列为该环节更早一手来源 |
| C4 | 参考文献 [14] | Generative Agents 从「转引」升级为「一手全文 §4.1」；补衰减因子 0.995、加权求和 α=1、UIST'23 DOI 10.1145/3586183.3606763；保留「检索加权非证据作废」层次限定 |
| C5 | 参考文献新增/补全 | Chitnis 2022 IROS pp.4166–4173 arXiv:2105.14074；Silver 2023 AAAI 37(10):12120–12129；VisualPredicator ICLR2025 arXiv:2410.23156（三条若 v6 已引则补全卷期页码） |
| C6 | §7 局限 | 维持「本文不建模外生自主过程与随机延迟」（1183 已列）；本轮无新增能力缺口（三上游均不建模外生过程，该缺口仍由 ExoPredicator 独占） |

## 4. 诚实定位（本轮不是新科学进展）

本轮是**成文支撑线的查新核实**，与 1176–1183 同性质：零新带、零新生命、未跑实验、未改任何旧文档。产出是「四项题录与机制核实 + 一项部分重叠披露 + 一项引用升级 + 六条更正建议」。**不夸大**：发现重叠是诚实划界的必要部分，不是贡献被削弱；核心三要素仍未被覆盖。

## 5. 精确划界（本文 vs VisualPredicator，可检验差异）

| 维度 | VisualPredicator | 本文 | 是否重叠 |
|---|---|---|---|
| 接受-拒绝逻辑 | best-so-far：ρ_i>ρ_best 才更新整模型 | proposed.rank<incumbent.rank 才接受逐条候选 | **部分重叠**（「不更优则拒绝」同构） |
| 接受/拒绝审计记录 | 无（只留 best 标量） | 逐条 journal 留痕 | 本文独有 |
| 可作废认证 | 无（best 被更优者替换，非「作废」） | 支持集撤回触发作废 | 本文独有 |
| 可审计硬约束 | 无（VLM 概率感知 + solve rate 目标） | 哈希链/重放/锚点/默认逐位复现 | 本文独有 |
| 修订驱动 | 规划失败（Infeasible/Not satisficing） | 离散反例 | 动机相近、实现不同 |
| 外生过程+随机延迟 | 无 | 无 | 双方均缺（ExoPredicator 独占） |

## 6. 边界与资源

- 只读查新：检索词只用公开标题/作者/arXiv ID，未在任何外部请求中包含本地文件名、路径、内部编号或未发表结论。
- 零新带、零新生命、未跑实验、未改 src/ 与 registered_* 与信任根；v0–v6 原文一字未改。
- 不外发：未投稿、未上传、未发送。
- 资源：纯文档轮，无实验进程；未碰其他应用进程（外部 mtkclient python 与 GLM 清算均避让）。开工内存 11.71GB。
- 阅读完整性如实标注：VisualPredicator 附录 C.2 后截断、Generative Agents §6.5 后截断；Chitnis 2022 / Silver 2023 仅一手摘要 + 下游转述（未读全文），已在各条核实层级标明。

## 7. 收口

- 更新 auto-state（docs_cursor 1191→1193、next_chain；零新带不动带账；running 始终为无）。
- run_all_gates.py --strict 如实记录（已知 4 红为待 owner 项）。
- 追加 .workbuddy-ai/memory 当日日志。
- 下一步候选：① 手稿 v7 纳入 C1–C6（尤其 VisualPredicator 部分重叠承认与 [14] 升级）；② 其余未读文献一手验证（[7]Pearl/[11]Forbus/[12]Huang、[1]卷期页码取期刊正式版）；③ 主线非阻塞项仍受限待 owner。