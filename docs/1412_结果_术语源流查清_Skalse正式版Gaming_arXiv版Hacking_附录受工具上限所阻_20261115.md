gaps_considered: none

> **本轮限定（须同引）**：①**只读查新，未外发**；②**DGM 附录 H/I 仍未读到**——两种提取模式均在 80K 字符处截断，附录在截断之后，**这是工具上限不是偷懒**，如实记；③术语源流以官方页面为真值（arXiv abs ／ NeurIPS proceedings ／ 作者 Google Scholar）；④不改素材件与 v0–v2／v8 原文；⑤**核实通过不等于手稿可投稿**。

# 1412 — 结果：术语源流查清（Gaming vs Hacking 是同一文的两个版本），附录受工具上限所阻

- 日期：2026-11-15（真实本机日期）
- 线：chain（补 1409 §5 遗留的附录项；并给出 1411 L43 的更好改法）
- 判词：**T2_errors_found**（术语源流可引；附录项仍受阻）

## 1. ⭐ 实用发现：Gaming 与 Hacking 是**同一篇文献的两个版本标题**

1409 判「DGM 官方用 objective hacking，不是 specification gaming」，并建议改词。
本轮进一步查清了**「gaming」一词的学术出处**，可以给出手稿更好的写法：

| 版本 | 标题 | 出处 |
|---|---|---|
| **arXiv 版** | *Defining and Characterizing Reward **Hacking*** | **arXiv:2209.13085** |
| **NeurIPS 2022 正式版** | *Defining and Characterizing Reward **Gaming*** | **NeurIPS 2022, pp. 9460–9471**（proceedings hash `3d719fee332caa23d5038b8a90e81796`） |

作者均为 **Joar Skalse, Nikolaus Howe, Dmitrii Krasheninnikov, David Krueger**。
该文提供 **reward hacking 的首个形式化定义**（优化不完美代理奖励 R̃ 反而损害真实目标）。

**关键**：**DGM 论文的参考文献里就引了这篇**（本轮在 v3 参考文献中读到 `Skalse et al. (2022) … Defining and characteri…`）。
⇒ **「gaming」不是凭空来的词，它有确切学术出处，且被 DGM 自己引用**。

### 对 1411 L43 的改法升级（比单纯换词更好）

**1411 原建议**：`DGM specification gaming` → `DGM objective hacking`。
**本轮升级为**（两个层次分开写，各自挂准确出处）：
```
DGM objective hacking（官方博客用语；arXiv:2505.22954 v3 ＋ sakana.ai/dgm），
其形式化定义见 Skalse et al., NeurIPS 2022, "Defining and Characterizing Reward Gaming"
（arXiv:2209.13085 版标题为 Reward Hacking）
```
**理由**：把**现象**（DGM 实测）与**术语的形式化定义**（Skalse 等）**分开归属**，两边都站得住；
**仍不得**写「DGM specification gaming」——DGM 官方没这个词，且 Skalse 该文用的是 **reward** gaming 而非 **specification** gaming。

**引用注意**：若引 NeurIPS 正式版须用 **Gaming**，若引 arXiv 版须用 **Hacking**，**两者不可混写**（这正是本仓库 docs/1177「编号月份不符」同类的题录陷阱）。

## 2. ⚠ 附录仍未读到：工具上限，如实记

**本轮尝试**：改用 `mode=text` 重取 arXiv v3 HTML（1409 用的是默认 markdown 模式）。
**结果**：**同样在 80,000 字符处被截断**（`outputTruncated=true`），截断点仍在参考文献中段（Skalse 条附近），**附录 A–J 全在截断之后**。

⇒ **两种提取模式都无法绕过该上限**，附录 H（Solving Hallucination 案例）与 I（Additional Safety Discussion）**本轮仍未逐字读取**。

**如实结论**：
- 「DGM 论文附录是否逐字使用某术语」**仍未确证**；
- **已确证的**只有：正文 §1–6 与摘要无 specification gaming（1409）＋ 官方博客用 objective hacking（1409）＋ 术语形式化出处（本轮）；
- **对手稿的影响**：**可以安全引用**（现象挂 DGM 官方博客、定义挂 Skalse），**但若想精确引「DGM 附录 H 某段」则仍不可**，须换能取全文的途径（如分段取 PDF）。

**不再重复尝试同一模式**——两次同法失败已证明是上限问题，继续重试是浪费。

## 3. §2.10 硬前置状态（更新）

| 条目 | 状态 |
|---|---|
| L1 FACT-E | ✅ 确认 |
| L2 Ariadne | ✅ 确认 |
| L3 2609.26035 | ⚠ 表述须收窄（1408） |
| **L4 DeepGraph** | ❌ **仍未核实，不得引** |
| L5 DGM | ✅ **现象＋术语源流均已确证**（1409＋本轮）；改法见 §1 |
| DGM 附录逐字 | ⚠ **工具上限所阻，未确证**；不精确引附录即可安全使用 |

## 4. headline 上限

只可写「查清 gaming/hacking 是同一文两版本标题，给出 L43 更准确改法；DGM 附录受提取上限所阻仍未读到」。
**不得**写「附录已核实」「文献已全部核实」「手稿可投稿」。