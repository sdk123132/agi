"""One-shot bounded state patch for docs/1121 round (auto-state-agi.md).

Manuscript-v2 round: zero new band -> band_chain NOT touched.  Updates
last_run / docs_cursor / next_chain (3 anchors).  Refuses if any anchor is not
unique.  Internal _-prefix script.
"""
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

EDITS = []

EDITS.append((
    "last_run: 2026-11-13 下午班续36（chain，docs/1120：**文献补全与 TTL 先例核实**",
    "last_run: 2026-11-13 下午班续37（chain，docs/1121：**论文手稿 v2**（第二修订版，本地撰写不跑实验不占新带不动 src **不外发不投稿**）——按硬规则4 **v0(1116)/v1(1119) 原文均未改**另写；落实 1120 §5 五条建议：①**时间失效诚实化**（§2.1 新增段：KG 自适应衰减 Karhade[9] velocity/volatility 三层学习+生存分析更精细，**本文固定窗口 TTL 明示为工程简化非改进，不主张时间衰减贡献**；§3.2 双通道失效标注；§6.2 表失效触发栏补注非新；摘要显式声明不声称撤回骨架与时间失效为新机制）；②**新增 §2.4 可审计立场段**引 Zheng/Verma/Gill/Dai/Spirtes/Zhang[8]（智能体只辅助流程、因果主张须扎根数据+显式假设+形式算法+诊断；与本文同向但须区分约束对象：LLM 证据来源 vs 归纳主张可重放可追溯，本文链由经验归纳落其允许侧）；③**相关工作补已发表综述与 DOI**（Almeida&Casals[1] EJAI 2026 SAGE DOI 10.1177/30504554261426170，其实现缺口为本文定位落点）；④**局限增至八项**（新增「时间失效为固定窗口简化，未做与自适应方案对比实验」）；⑤**参考文献 12 条题录补全与已读/未读分级**；引言新增新颖性范围声明（三项主张已放弃、剩余限组合与实证层、组合层未系统查证不作唯一性断言）。数值沿用已核实产物读数无新数值。本机时钟 22:0x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1120：**文献补全与 TTL 先例核实**",
))

EDITS.append((
    "docs_cursor: 1120（**1120 = chain 文献补全与 TTL 先例核实",
    "docs_cursor: 1121（**1121 = chain 论文手稿 v2 第二修订版（本地撰写不跑实验不占新带不动 src **不外发不投稿**；按硬规则4 v0=1116 与 v1=1119 原文均未改，另写修订版）：落实 1120 §5 五条修正建议。**①时间失效诚实化**：§2.1 新增段落引 Karhade[9]（KG 连续衰减面 velocity 观测频率+volatility 取值波动、域/上下文/实体三层学习、边寿命生存问题、合成KG+真实语料实证）与 Chronocept[10]，**明示本文固定窗口 TTL 是既有自适应方案的工程简化而非改进，不主张时间衰减机制贡献**；摘要与 §8 结论显式声明「不声称支持—撤回骨架或基于时间的失效为新机制」；§3.2 双通道（残差即时作废 + 固定窗口 TTL）标注后者为简化；§6.2 对照表失效触发栏补注「时间失效本身非新」。**②新增 §2.4 可审计因果主张的立场**：引 Zheng, Verma, Gill, Dai, **Spirtes**, **Zhang**[8]（arXiv:2606.23608）——批评 LLM 输出当因果边/方向/先验/约束掩盖证据来源，主张智能体只辅助流程不得提供因果结论，主张须扎根数据+显式假设+形式算法+诊断+专家决策；与本文取向同向可作动机支撑，**须区分约束对象**（其约束 LLM 不得当证据来源 vs 本文约束归纳主张可离线重判+证据可作废可追溯），本文链由交互经验归纳正落其允许的形式算法+数据侧，二者互补非同一命题。**③补已发表综述与 DOI**：Almeida & Casals[1] From Doyle to AGM，EJAI 2026 SAGE，**DOI 10.1177/30504554261426170**，65pp；其工程实现缺口为本文定位落点，§1 引言与 §2.1 均引。**④局限增至八项**：新增第6项「时间失效为固定窗口简化，较[9]明显简化，**未做二者对比实验**，不主张时间衰减贡献」；第7项查新非系统性补「组合层是否已有他人实现未系统查证」。**⑤参考文献 12 条题录补全**：✅全文已读1篇（[5]2606.22449）、✅摘要已读4篇（[1][6][8][9]）、⚠️未读/题录级7条（Doyle1979/deKleer/AGM/Pearl/Chronocept/Forbus&deKleer/B级5条合并为[12]）。**引言新增新颖性范围声明**：经三轮定向查新已放弃「可作废认证为新机制」「合流构想首创」「定时过期无先例」三项，剩余贡献 C1–C4 均为组合与实证层，组合层未系统查证不作唯一性/首创性断言。结果五节数值沿用已核实产物（三带 anchor23/rev23/acc18/roll849/errors939；forage 占98.2%；符号两带587→4、166→5；整合两带988→10、763→7；空间前置+27pp/−7pp/池化+10pp；闭环0/5736与0/10417）。附录A证据索引+附录B投稿前待办（精读⚠️条目补卷期页码/owner定去向语言署名/图表/是否补跨装置与TTL对比实验/外发须owner授权）。**手稿已达可交 owner 审阅状态**。下一步：①剩余精读（Doyle原文、[1][9]全文、B级5条）；②图表；③英文化（若owner定）；④owner定投稿去向。仍待owner：决策层D/E/F、符号集成1115、replay1107、主线采纳K_B=1/v0.15**）。**前班摘要保留如下**：1120 = chain 文献补全与 TTL 先例核实",
))

EDITS.append((
    "next_chain: **文献补全完成第三轮（docs/1120",
    "next_chain: **论文手稿 v2 已落盘（docs/1121，本地不外发；v0/v1 原文均未改硬规则4）：1120 五条建议全部落实——时间失效诚实化（固定 TTL 明示为工程简化不主张贡献）、新增可审计立场段（引 Spirtes/Zhang 等）、补已发表综述 DOI、局限增至八项（含未做 TTL 对比实验）、参考文献 12 条题录分级；引言新增新颖性范围声明（三项主张已放弃，剩余限组合与实证层）。**手稿已达可交 owner 审阅状态**。下一步最高价值=① 剩余精读补全引用（Doyle1979 原文、[1]综述全文、[9]衰减全文、B级5条 2510.12033/2602.23545/Huang2019/2607.13104/2509.26255，补卷期页码）；② 手稿图表（主张归因图/符号语义对照图/跨带一致性图，当前仅表格）；③ 英文化（若 owner 定英文投稿）；④ owner 定目标会议期刊/语言/署名。仍待 owner：决策层方向 D/E/F（1114）、符号判据正式集成（1115，src）、replay 漂移实施（1107，src）、主线采纳（K_B=1/v0.15）、捕获率追查（owner-gated）。**前情：**文献补全完成第三轮（docs/1120",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (last_run / docs_cursor / next_chain); band_chain untouched")