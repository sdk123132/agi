"""One-shot bounded state patch for docs/1176-1177 round (auto-state-agi.md).

Reference-verification round: zero new band, zero new lives, no experiment.
"""
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1176+1177 = 文献题录逐条核实（预注册先落盘；零新带零新生命、未跑实验；"
    "**只读查新，仅访问公开arXiv页面，未上传本地内容/未投稿/未提交表单/未登录**；"
    "旧版手稿v0–v4一律不改），判 **`refs_verified_narrowing_holds`**。"
    "**①A级两条均核实存在、标题作者逐字相符**："
    "**[5] arXiv:2606.22449** = Self-Evolving Cognitive Framework via Causal World Modeling "
    "for Embodied Scientific Intelligence，Yi Yu / Tetsunari Inamura，2026-06-21，18pp"
    "⇒摘要明确主张超越预测式世界建模、走向持续构建精炼内部因果表征的自演化认知系统，"
    "整合causal world modeling+intervention-driven reasoning+continual cognitive refinement"
    "⇒**「合流构想首创❌」收窄成立且依据直接**；"
    "**[9] arXiv:2604.26970** = Not All Memories Age the Same，Mandar Karhade，2026-04-22，"
    "27pp/2figs/19tables/under review，**本轮已读全文主体§1–§8（附录被截断未读完，如实标注）**。"
    "**②实质精确化（本轮最重要发现）**：**[9]本身不是固定窗口TTL的先例**——"
    "它提出的是**velocity+volatility两正交信号经生存分析学出的连续衰减曲面**"
    "τ(v,σ)=exp(θ0+θ1v+θ2σ+θ3vσ)+domain/context/entity三级贝叶斯分解，事件为value supersession，"
    "Weibull生存函数在检索时加权；**它反对的正是uniform decay（实测比不做时间加权差18倍）**；"
    "**但其§2.2明确列出既有uniform decay系统**：**MemoryBank(Zhong et al.2024,AAAI,Ebbinghaus遗忘曲线)、"
    "Generative Agents(Park et al.2023,UIST,recency×importance×relevance)、"
    "FOREVER(Feng et al.2026,arXiv:2601.03938,遗忘曲线用于回放调度)**"
    "⇒**「时间驱动遗忘有先例」成立但间接**；**建议TTL先例改引这三条一手文献，[9]改述为「自适应衰减近期进展」**；"
    "**收窄结论保留**（本文早已声明TTL是工程简化不主张新颖性）。"
    "**③B级核实**：**[1] arXiv:2608.14567 / DOI 10.1177/30504554261426170 存在**，"
    "From Doyle to AGM，Yuri Almeida/Arthur Casals，65pp/2figs，期刊The European Journal on AI(SAGE,2026)"
    "均一致；**⚠但编号月份2608(2026-08)与提交日期2026-05-29不符**（browse context亦标2026-08）"
    "⇒**如实记该不一致，不擅断成因，投稿前以期刊正式版为准**；"
    "**[8] arXiv:2606.23608 存在**，Causal Discovery in the Era of Agents，六位作者全一致，"
    "平台causal-learn+/causallearn.com一致，**摘要直接支持手稿§2.4引用**"
    "（agents不得提供edges/orientations/priors/constraints/因果结论）。"
    "**④未核条目明确列出（不冒充已核）**：**[2] Doyle 1979卷期页码本轮未核**；"
    "[6] arXiv:2006.07461、[10] arXiv:2505.07637、C级四条(2510.12033/2602.23545/2607.13104/2509.26255)"
    "本轮未核；**[5]本轮为摘要级支持**（手稿原标「全文已读」系前序会话所记，本轮未重读全文）。"
    "**⑤五项更正建议（只建议不改旧版）**：①TTL先例改引MemoryBank/Generative Agents/FOREVER一手文献、"
    "[9]改述为自适应衰减进展；②[1]以期刊正式版核对卷期页码并说明编号月份不一致；"
    "③[2]补卷期页码；④[9]标注「全文主体已读、附录未读完」替换原「全文未读」；"
    "⑤§2.1可补一句「本文固定窗口TTL与[9]学习型连续衰减机制不同」避免误读。"
    "**⑥判词推导**：A级两条均存在且支持⇒第1条命中；**未落integrity_failure**"
    "（无文献不存在或ID指向错误论文；[1]月份不一致属元数据问题单独记）。"
    "**⑦限定**：支持性判定基于摘要与相关工作节非逐句比对全文；本轮不做引文滚雪球；"
    "**未外发任何本地内容**（检索仅用公开标题与arXiv ID）。"
    "**⑧资源**：内存12.38GB、纯检索与文档零实验、未碰其他应用进程。产物仅 docs/1176+1177，无新results**。"
)

EDITS = [
    ("last_run: 2026-11-14 02:5x–03:0x（**chain推断层**，docs/1174–1175：",
     "last_run: 2026-11-14 03:0x–03:1x（**文献核实轮**，docs/1176–1177：" + SUMMARY +
     "）。**前班摘要保留如下**：2026-11-14 02:5x–03:0x（**chain推断层**，docs/1174–1175："),
    ("docs_cursor: 1175（", "docs_cursor: 1177（" + SUMMARY + "**前班摘要保留如下**：1175（"),
    ("next_chain: **⇒ 2026-11-14 03:0x（docs/1174/1175）：",
     "next_chain: **⇒ 2026-11-14 03:1x（docs/1176/1177）：**文献核实完成，判 `refs_verified_narrowing_holds`**——"
    "**A级两条均存在**（[5]2606.22449合流构想、[9]2604.26970自适应衰减），**新颖性收窄整体成立**；"
    "**实质精确化：[9]本身不是固定TTL先例**（它是学习型连续衰减），**直接先例是其§2.2所引 "
    "MemoryBank(Zhong2024)/Generative Agents(Park2023)/FOREVER(Feng2026,arXiv:2601.03938)**"
    "⇒**建议TTL先例改引这三条一手文献**；**[1]2608.14567编号月份(2608)与提交日期(2026-05-29)不符**，"
    "投稿前以期刊正式版为准。**[8]2606.23608存在且摘要直接支持§2.4引用**。"
    "**下一步候选（按价值）**：① **补齐剩余未核题录**（**[2]Doyle 1979卷期页码**、[6]2006.07461、"
    "[10]2505.07637、C级四条2510.12033/2602.23545/2607.13104/2509.26255）——**投稿前必做，只读查新**；"
    "② **手稿新版**纳入1177五项更正建议 + 1175的R15更新（**v0–v4原文一律不改**）；"
    "③ **主线非阻塞项评估**（加带待owner、采纳待owner、换机制p_body须两道预门、换难度代理先验不高）；"
    "④ **若重启决策层**须重设计判据（新机制+新预注册+独立带+随机对照），**留owner决定不擅自启动**；"
    "⑤ 排序口径反事实需owner批准改src/（只建议不执行）。"
    "**当前可引用的推断层结论**：弱判别两带(1134/1136)、接受率机制两带(1154/1158)、留出独立化(1163)、"
    "同来源规模效应两带(1152/1175)、来源效应稳健。**决策层已收口**（1167/1169/1171）。"
    "**判词纪律**：新预注册须含正反双向+无差异+地板；自检门须多种子；"
    "声称「离线可做」前须打开产物核实字段。"
    "**引用纪律（累积）**：1152跨来源效应与short6饱和已降级不得单独引；决策层增益须同引1167+1169+1171；"
    "1112根因归属已被1165更正；引1134/1136/1138/1142/1144臂间差异须同引1147 §5+1150+1152+1154+1158；"
    "「CI可能偏窄」引1163实测；1129的76.8%与1131的12.9%禁引；τ识别/D1-D8/mechanism_sound已被992/994否证禁引；"
    "**TTL先例引用须按1177精确化**；v4读数清单见1172（R15须按1175更新）。"
    "**前情：**2026-11-14 03:0x（docs/1174/1175）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced; band lines untouched (zero new band); running was never set")