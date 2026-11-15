"""One-shot bounded state patch for docs/1178-1179 round (auto-state-agi.md)."""
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1178+1179 = 剩余题录全部核实（预注册先落盘；零新带零新生命、未跑实验；"
    "**只读查新，仅公开arXiv页面与公开题录检索，未上传本地内容/未投稿/未提交表单/未登录**；"
    "旧版v0–v4一律不改），判 **`ttl_precedents_verified`**。**12条待核条目全部核实完毕、无一不存在**。"
    "**①D级三条（决定1177改引建议能否执行）全部核实**："
    "**MemoryBank arXiv:2305.10250，AAAI 2024，DOI 10.1609/aaai.v38i17.29946**，"
    "作者Wanjun Zhong/Lianghong Guo/Qiqi Gao/He Ye/Yanlin Wang（openreview+AAAI OJS+ACM多源一致），"
    "**多个独立来源确证其用Ebbinghaus遗忘曲线**⇒**最直接的一手TTL先例**（⚠本轮未读其全文，属强二手证据）；"
    "**Generative Agents arXiv:2304.03442**（v1 2023-04-07/v2 2023-08-06），"
    "作者Park/O'Brien/Cai/Morris/Liang/Bernstein，**⚠摘要未提recency×importance×relevance，"
    "该衰减细节来自[9]转述、本轮未一手验证**；"
    "**FOREVER arXiv:2601.03938**（v1 2026-01-07/v2 2026-04-20），**ACL 2026 camera-ready**，"
    "Yujie Feng等九人，**⚠是「记忆回放调度」(model time=优化器更新幅度)不是「证据TTL」，引用须区分层次**。"
    "**②A级经典文献卷期页码补齐（三源一致）**："
    "**[2] Doyle 1979, A Truth Maintenance System, Artificial Intelligence 12(3), 231–272, "
    "DOI 10.1016/0004-3702(79)90008-0**（ScienceDirect+DBLP+PhilPapers）；"
    "**[3] ⚠标题须更正：实际是「An Assumption-Based TMS」非「An Assumption-based Truth Maintenance System」，"
    "de Kleer 1986, AI 28(2), 127–162**（ScienceDirect+DBLP+J-STAGE）；"
    "**[4] Alchourrón/Gärdenfors/Makinson 1985, On the Logic of Theory Change: Partial Meet Contraction "
    "and Revision Functions, JSL 50(2), 510–530**（Cambridge+DBLP+Springer）；"
    "**须与Alchourrón&Makinson 1985 Safe contraction (Studia Logica 44(4),405–422)区分，是不同论文**。"
    "**③B/C级全部存在**：[6]2006.07461 Learning Causal Models Online(Javed/White/Bengio,2020-06-12，"
    "在线检测移除伪特征、强调时间结构信息，与§2.3引用相符)；"
    "[10]2505.07637 Chronocept(Goel等5人,2025-05-12,20pp，**首个把时间有效性建模为连续概率分布的基准**，"
    "是基准非机制)；C级 2510.12033 CausalTrace(Shyalika等7人,**AAAI2026 IAAI**,8pp)、"
    "2602.23545 Causal POMDPs(Ceriscioli/Mohan,**ICAPS-26**，漂移即干预、证PWLC)、"
    "2607.13104 Self-Improvements综述(Ren等12人含**Schmidhuber**,2026-07-14,**97pp**，自诱导更新算子)、"
    "2509.26255 **ExoPredicator(Liang等10人含Tenenbaum/Rasmussen/Weller/Silver/Ellis,ICLR2026)**。"
    "**④与本文高度相关的新发现**：**ExoPredicator联合学习符号状态表示+内生/外生因果过程**，"
    "**与本文符号因果链取向接近**⇒**建议纳入相关工作诚实定位**"
    "（差异：它是概率式贝叶斯推断+LLM提议，本文是符号离散撤回）；**不讨论会显得回避最近邻工作**。"
    "**⑤八项更正建议（只建议不改旧版）**：①[3]标题改为An Assumption-Based TMS并补AI28(2)127–162；"
    "②[2]补AI12(3)231–272+DOI；③[4]补全标题与JSL50(2)510–530并与Safe contraction区分；"
    "④TTL先例改引MemoryBank为最直接一手先例；⑤**Generative Agents若引recency加权须标注「转引自[9]未一手验证」"
    "或先读全文**；⑥**FOREVER须注明是回放调度非证据TTL**；⑦**相关工作纳入ExoPredicator**；"
    "⑧可纳入Causal POMDPs与Self-Improvements综述。"
    "**⑥限定**：Generative Agents衰减细节未一手验证不得记为一手；MemoryBank机制属强二手非一手全文；"
    "C级四条只核存在性未精读；[5]/[9]沿用1177结论本轮未重读；本轮不做引文滚雪球；未外发任何本地内容。"
    "**⑦资源**：内存12.24GB、纯检索与文档零实验、未碰其他应用进程。产物仅 docs/1178+1179，无新results**。"
)

EDITS = [
    ("last_run: 2026-11-14 03:0x–03:1x（**文献核实轮**，docs/1176–1177：",
     "last_run: 2026-11-14 03:1x–03:2x（**文献核实轮**，docs/1178–1179：" + SUMMARY +
     "）。**前班摘要保留如下**：2026-11-14 03:0x–03:1x（**文献核实轮**，docs/1176–1177："),
    ("docs_cursor: 1177（", "docs_cursor: 1179（" + SUMMARY + "**前班摘要保留如下**：1177（"),
    ("next_chain: **⇒ 2026-11-14 03:1x（docs/1176/1177）：",
     "next_chain: **⇒ 2026-11-14 03:2x（docs/1178/1179）：**题录核实全部完成（12条无一不存在）**，"
    "判 `ttl_precedents_verified`。**Doyle/AGM/de Kleer卷期页码已补齐（三源一致）**；"
    "**⚠[3]de Kleer标题须更正为「An Assumption-Based TMS」(AI 28(2),127–162,1986)**；"
    "**TTL最直接一手先例=MemoryBank(arXiv:2305.10250,AAAI2024)**；"
    "**⚠Generative Agents的recency加权细节属转引未一手验证**；**⚠FOREVER是回放调度非证据TTL**。"
    "**新发现最近邻工作：ExoPredicator(ICLR2026,arXiv:2509.26255)联合学习符号状态+内生外生因果过程**，"
    "**建议纳入相关工作诚实定位**（差异：它概率式贝叶斯+LLM提议，本文符号离散撤回）。"
    "**⇒ 成文支撑的题录工作已收口**。**下一步候选（按价值）**："
    "① **手稿新版（v5）**：一次性纳入 **1179八项 + 1177五项 + 1175的R15更新**"
    "（**v0–v4原文一律不改**；**这是当前最明确的非阻塞待办**）；"
    "② **ExoPredicator精读与诚实定位**（最近邻工作，须明确差异；只读查新）；"
    "③ 若引Generative Agents衰减细节须读其全文一手验证(arXiv:2304.03442有HTML版)；"
    "④ **主线非阻塞项评估**（加带待owner、采纳待owner、换机制p_body须两道预门、换难度代理先验不高）；"
    "⑤ **若重启决策层**须重设计判据（新机制+新预注册+独立带+随机对照），**留owner决定不擅自启动**；"
    "⑥ 排序口径反事实需owner批准改src/（只建议不执行）。"
    "**当前可引用的推断层结论**：弱判别两带(1134/1136)、接受率机制两带(1154/1158)、留出独立化(1163)、"
    "同来源规模效应两带(1152/1175)、来源效应稳健。**决策层已收口**(1167/1169/1171)。"
    "**判词纪律**：新预注册须含正反双向+无差异+地板；自检门须多种子；声称「离线可做」前须核实字段。"
    "**引用纪律（累积）**：**题录按1179更正**（de Kleer标题、Doyle/AGM卷期页码、TTL先例改引MemoryBank、"
    "Generative Agents转引须标注、FOREVER层次须区分）；1152跨来源效应与short6饱和已降级不得单独引；"
    "决策层增益须同引1167+1169+1171；1112根因归属已被1165更正；"
    "引1134/1136/1138/1142/1144臂间差异须同引1147 §5+1150+1152+1154+1158；「CI可能偏窄」引1163实测；"
    "1129的76.8%与1131的12.9%禁引；τ识别/D1-D8/mechanism_sound已被992/994否证禁引。"
    "**前情：**2026-11-14 03:1x（docs/1176/1177）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced; band lines untouched (zero new band); running was never set")