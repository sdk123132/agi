# 1179 结果：剩余题录全部核实 —— 判词 `ttl_precedents_verified`；**Doyle/AGM 卷期页码补齐**；**de Kleer 标题须更正**；**Generative Agents 衰减细节属转引须标注**

- 真实日期：**2026-11-14**（开工实测 03:07:19；本轮 03:1x–03:2x）
- 线：chain / 成文支撑（投稿前必做项的剩余部分）
- 类型：**文献完整性核实结果**（预注册 docs/1178 先落盘后执行）
- **零新带、零新生命、零 src/ 改动、未跑实验**
- **只读查新**：仅访问公开 arXiv 页面与公开题录检索，**未上传任何本地内容、未投稿、未提交表单、未登录**
- **旧版手稿 v0–v4 一律不改**（硬规则 4）；本文只记更正建议

gaps_considered: none

---

## 0. 一句话结论

**12 条待核条目全部核实完毕，无一不存在。** 判词 **`ttl_precedents_verified`**（D 级三条均存在且确为时间驱动遗忘/衰减相关工作）⇒ **1177 的改引建议可执行**。

**三项须更正/标注**：
1. **[3] de Kleer 标题错误**：实际是 **「An Assumption-Based TMS」**，非手稿写的「An Assumption-based Truth Maintenance System」。
2. **Generative Agents 的 recency 加权细节属二手转引**：其 arXiv 摘要**未提** recency×importance×relevance，该描述来自 [9] 的转述，**本轮未一手验证**。
3. **FOREVER 是「回放调度」不是「证据 TTL」**：引用时须区分，否则误导。

**另有一条与本文高度相关的新发现**：**ExoPredicator（ICLR 2026）联合学习符号状态表示与内生/外生因果过程**——**与本文的符号因果链取向接近**，**应纳入相关工作的诚实定位讨论**。

## 1. D 级（决定 1177 改引建议能否执行）——**三条全部核实**

| 文献 | 核实结果 | 与「时间驱动遗忘」的关系 |
|---|---|---|
| **MemoryBank** | ✅ **arXiv:2305.10250**；**AAAI 2024**，DOI **10.1609/aaai.v38i17.29946**；作者 **Wanjun Zhong, Lianghong Guo, Qiqi Gao, He Ye, Yanlin Wang**（openreview + AAAI OJS + ACM 多源一致） | ✅ **直接**：多个独立来源明确其使用 **Ebbinghaus 遗忘曲线**管理记忆保留与强化 |
| **Generative Agents** | ✅ **arXiv:2304.03442**（v1 2023-04-07，v2 2023-08-06）；作者 **Joon Sung Park, Joseph C. O'Brien, Carrie J. Cai, Meredith Ringel Morris, Percy Liang, Michael S. Bernstein** | ⚠ **存在确证，但衰减细节未一手验证**：摘要讲记忆存储/反思/动态检索，**未提 recency 加权**；该细节来自 [9] §2.2 转述 |
| **FOREVER** | ✅ **arXiv:2601.03938**（v1 2026-01-07，v2 2026-04-20）；**ACL 2026 camera-ready**；作者 Yujie Feng 等九人 | ⚠ **相关但不同层**：用遗忘曲线安排**记忆回放调度**（model time = 优化器更新幅度），**不是证据过期/TTL** |

⇒ **判词 1 命中 `ttl_precedents_verified`**：**「时间驱动遗忘有先例」成立**，**MemoryBank 是最直接的一手先例**。

**⚠ 但改引建议须附两条限定**（见 §4）。

## 2. A 级经典文献（**卷期页码补齐，多源一致**）

| # | 手稿原记 | **核实后的完整题录** | 来源一致性 |
|---|---|---|---|
| **[2]** | Doyle, J. (1979). A Truth Maintenance System.（题录级） | **Doyle, J. (1979). A Truth Maintenance System. *Artificial Intelligence*, **12(3), 231–272**. DOI **10.1016/0004-3702(79)90008-0** | ScienceDirect + DBLP + PhilPapers **三源一致** |
| **[3]** | de Kleer, J. An Assumption-based Truth Maintenance System.（题录级） | ⚠ **标题须更正**：**de Kleer, J. (1986). An Assumption-Based TMS. *Artificial Intelligence*, **28(2), 127–162** | ScienceDirect + DBLP + J-STAGE **三源一致**（DBLP 权威题录为 "An Assumption-Based TMS"） |
| **[4]** | Alchourrón, Gärdenfors, Makinson. On the Logic of Theory Change (AGM).（题录级） | **Alchourrón, C. E., Gärdenfors, P., & Makinson, D. (1985). On the Logic of Theory Change: Partial Meet Contraction and Revision Functions. *Journal of Symbolic Logic*, **50(2), 510–530** | Cambridge + DBLP + Springer **三源一致** |

**⚠ 注意区分**：另有 **Alchourrón & Makinson (1985), "On the logic of theory change: Safe contraction", *Studia Logica* 44(4), 405–422** —— **是不同论文**，手稿引的 AGM 三元工作应指 **JSL 50(2) 510–530** 那篇。

## 3. B / C 级（全部存在）

| 条目 | 核实结果 |
|---|---|
| **[6] arXiv:2006.07461** | ✅ **Learning Causal Models Online**，**Khurram Javed, Martha White, Yoshua Bengio**，2020-06-12。摘要：在线持续检测并移除**伪特征**（其相关性随时间变化），强调**时间结构信息**对在线检测的必要性 ⇒ **与手稿 §2.3 的引用相符** |
| **[10] arXiv:2505.07637** | ✅ **Chronocept: Instilling a Sense of Time in Machines**，Krish Goel 等五人，2025-05-12，20pp/8figs/18tables。**首个把时间有效性建模为连续概率分布的基准**（skew-normal 曲线）⇒ 与「知识何时过期」主题相关，**但它是基准不是机制** |
| **C: arXiv:2510.12033** | ✅ **CausalTrace: A Neurosymbolic Causal Analysis Agent for Smart Manufacturing**，Chathurangi Shyalika 等七人，2025-10-14，**AAAI 2026 IAAI 接收**，8pp |
| **C: arXiv:2602.23545** | ✅ **Planning under Distribution Shifts with Causal POMDPs**，**Matteo Ceriscioli, Karthika Mohan**，v1 2026-02-26 / v3 2026-08-18，**ICAPS-26**。把环境漂移表示为**因果 POMDP 上的干预**，证明增广信念空间下值函数仍 PWLC |
| **C: arXiv:2607.13104** | ✅ **Self-Improvements in Modern Agentic Systems: A Survey**，Zhe Ren 等十二人（含 **Jürgen Schmidhuber**），2026-07-14，**97pp/12figs**。把自改进形式化为**自诱导更新算子**（更新模型参数或 scaffold 组件） |
| **C: arXiv:2509.26255** | ✅ **ExoPredicator: Learning Abstract Models of Dynamic Worlds for Robot Planning**，Yichao Liang 等十人（含 Tenenbaum, Rasmussen, Weller, Tom Silver, Kevin Ellis），v1 2025-09-30 / v3 2026-03-15，**ICLR 2026** |

## 4. 更正建议（**只建议，不改旧版**）

| # | 建议 | 理由 |
|---|---|---|
| 1 | **[3] 标题改为「An Assumption-Based TMS」**，补 **AI 28(2), 127–162 (1986)** | 三源一致，原题录标题不准确 |
| 2 | **[2] 补 AI 12(3), 231–272 (1979) + DOI** | 三源一致 |
| 3 | **[4] 补全标题与 JSL 50(2), 510–530 (1985)**，并与 Studia Logica 的 Safe contraction 区分 | 避免混淆两篇不同论文 |
| 4 | **TTL 先例改引 MemoryBank（arXiv:2305.10250, AAAI 2024）为最直接一手先例** | 多源确证其 Ebbinghaus 遗忘机制 |
| 5 | **⚠ Generative Agents 若引其 recency 加权，须标注「转引自 [9]，未一手验证」或先读全文** | **摘要无此细节**；不标注等于把转引当一手 |
| 6 | **⚠ FOREVER 引用须注明是「回放调度」而非「证据 TTL」** | 两者层次不同，混用会误导 |
| 7 | **相关工作宜纳入 ExoPredicator（ICLR 2026）** | **它联合学习符号状态表示 + 内生/外生因果过程**，与本文取向接近；**不讨论会显得回避最近邻工作** |
| 8 | 可考虑纳入 **Causal POMDPs（ICAPS-26）** 与 **Self-Improvements 综述（97pp）** | 前者是「漂移即干预」的形式化处理，后者是自改进领域的系统综述，均与本文主题直接相关 |

## 5. 诚实边界

1. **Generative Agents 的衰减细节本轮未一手验证**（仅摘要级）⇒ **不得记为一手核实**。
2. **MemoryBank 的 Ebbinghaus 机制**由**多个独立二手来源**一致确认（含 AAAI/ACM 页面与多篇引用它的论文），**本轮未读其全文**；**属强二手证据，非一手全文核实**。
3. **C 级四条只核存在性与题录，未精读**（预注册已声明）。
4. **[5]/[9] 沿用 1177 的核实结论**，本轮未重读。
5. **本轮不做引文滚雪球**。
6. **未外发任何本地内容**：检索仅用公开标题、作者与 arXiv ID。
7. **不改手稿**：全部更正只写建议。

## 6. 下一步

1. **手稿新版**纳入本轮 8 项更正建议 + 1177 的 5 项 + 1175 的 R15 更新（**v0–v4 原文一律不改**）。
2. **若要引用 Generative Agents 的衰减细节**：须读其全文一手验证（arXiv:2304.03442 有 HTML 版）。
3. **ExoPredicator 的诚实定位**：建议精读后在相关工作明确本文与其差异（**它是概率式贝叶斯推断 + LLM 提议，本文是符号离散撤回**）。
4. **主线非阻塞项评估**：加带/采纳待 owner、换机制 p_body 须两道预门。
5. **若重启决策层**须重设计判据，**留 owner 决定**。

## 7. 纪律自查

- [x] 预注册 1178 先落盘后核实；判词树冻结照执行（第 1 条）
- [x] **只读查新**：仅公开 arXiv 页面与公开题录检索；**未上传本地内容、未投稿、未提交表单、未登录**
- [x] **12 条全部核实**，无一不存在；经典文献卷期页码**多源一致**
- [x] **发现并如实记标题错误**（de Kleer）
- [x] **转引依赖明确标注**（Generative Agents 衰减细节、MemoryBank 机制属强二手）
- [x] **FOREVER 层次差异明确区分**（回放调度 ≠ 证据 TTL）
- [x] **主动指出最近邻工作 ExoPredicator**，不回避
- [x] C 级只核存在性未精读，如实声明
- [x] 旧版 v0–v4 一律不改；只写更正建议
- [x] 零新带零新生命；不跑实验；src/ 与信任根不动；未碰其他应用进程
- [x] 日期真实 **2026-11-14**（实测 03:07:19）；编号 1179 接续 1178
- [x] gaps_considered 行首 none