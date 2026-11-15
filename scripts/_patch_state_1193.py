"""One-shot bounded state patch for docs/1192-1193 round (auto-state-agi.md)."""
import io
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1192+1193 = 引文滚雪球核实轮（chain 文献查新，只读，零新带零新生命、未跑实验；"
    "预注册1192先落盘后检索；v0–v6原文一字未改）**。判 **`snowball_verified_overlap_found`**。"
    "**四项待核全部核实、无一不存在、题录多源一致**："
    "**S1 Chitnis 2022** = Learning Neuro-Symbolic Relational Transition Models for Bilevel Planning, "
    "**IROS 2022 pp.4166–4173**, arXiv:2105.14074（NSRTs + cluster-and-intersect；无三要素；不建模外生过程）；"
    "**S2 Silver 2023** = Predicate Invention for Bilevel Planning, **AAAI 37(10):12120–12129, "
    "DOI 10.1609/aaai.v37i10.26429**, arXiv:2203.09634（surrogate objective + hill-climbing；"
    "**是「候选提出—评分—选择」同构环节的更早一手来源**）；"
    "**S3 VisualPredicator** = Liang et al., **ICLR 2025 Spotlight**, arXiv:2410.23156（一手全文§1–§8+附录A/B/C，C.2后截断）；"
    "**S4 Generative Agents** = Park et al., **UIST'23 DOI 10.1145/3586183.3606763**, arXiv:2304.03442"
    "（§4.1一手确认 recency=指数衰减因子**0.995**、importance=LLM 1–10、relevance=余弦相似度、加权求和**α=1**）。"
    "**⚠关键诚实发现（必须披露）**：**VisualPredicator Algorithm 1 含 best-so-far 接受-拒绝**"
    "（ρ_best/ν_best，仅当解题率更优才更新整模型）⇒**与本文「proposed.rank<incumbent.rank 才接受」在「不更优则拒绝」逻辑上同构**；"
    "**但它非逐条journal、非可作废认证（best只是被替换非作废）、无回滚记账、无可审计硬约束**⇒"
    "**本文独有增量精确为「可作废认证+逐条接受/回滚journal+可审计硬约束」，「接受-拒绝」本身不得声称首创**。"
    "**核心三要素仍未被任何上游覆盖**⇒判词不是定位被推翻，是降级过宽表述。"
    "**[14]Generative Agents 可从「转引」升级「一手」**（补0.995与α=1），**但须保留「检索加权非证据作废」层次限定**。"
    "**六条更正建议C1–C6只写入1193不改v6**（C1新增VisualPredicator划界行+承认重叠；C2接受-拒绝不称首创；"
    "C3 Silver2023列为同构环节更早来源；C4 [14]升级一手；C5补三上游卷期页码；C6外生过程缺口维持）。"
    "**核实层级如实标注**：Chitnis/Silver仅一手摘要+下游转述（未读全文）；VisualPredicator/Generative Agents一手全文（附录截断已标）。"
    "**资源**：内存11.71GB、纯文档零实验、未碰其他应用进程。产物仅 docs/1192+1193，无新results**。"
)

EDITS = [
    ("last_run: 2026-11-14 04:04–04:0x（**手稿轮**",
     "last_run: 2026-11-14 04:13–04:2x（**chain文献查新轮**，docs/1192–1193：" + SUMMARY +
     "）。**前班摘要保留如下**：2026-11-14 04:04–04:0x（**手稿轮**"),
    ("docs_cursor: 1191（", "docs_cursor: 1193（" + SUMMARY + "**前班摘要保留如下**：1191（"),
    ("next_chain: **⇒ 2026-11-14 04:0x（docs/1190/1191）：",
     "next_chain: **⇒ 2026-11-14 04:2x（docs/1192/1193）：**引文滚雪球核实完成**，判 "
    "`snowball_verified_overlap_found`——**三上游（Chitnis2022 IROS / Silver2023 AAAI / VisualPredicator ICLR2025）"
    "题录多源核实、Generative Agents衰减细节一手确认（0.995/α=1）**；"
    "**⚠披露VisualPredicator best-so-far接受-拒绝部分重叠**⇒本文「接受-拒绝」不称首创，"
    "独有增量精确为「可作废认证+逐条journal+可审计硬约束」；核心三要素仍未被覆盖。"
    "**下一步候选（按价值）**：① **手稿 v7** 纳入 C1–C6（**尤其VisualPredicator部分重叠承认与[14]升级一手**；v0–v6原文不改）"
    "——**当前最明确的非阻塞待办**；② 其余未读文献一手验证（[7]Pearl/[11]Forbus/[12]Huang、[1]卷期页码取期刊正式版）；"
    "③ **主线非阻塞项评估**（加带待owner、采纳待owner、p_body须换机制且无现成候选、换难度代理先验不高）；"
    "④ 构造因果结构真会变的世界检验作废适用边界——**属新装置须新预注册，留owner决定**；"
    "⑤ 排序口径反事实需owner批准改src/（只建议不执行）。"
    "**⚠两线实验侧现状**：chain推断层欠账已清、决策层与作废路线均已两带关闭；主线候选全部受限或先验不高"
    "⇒**若无新的高价值实验方向，应如实记录并停止铺量，不为凑轮次开实验**。"
    "**引用纪律（累积）**：**成文以v6(docs/1191)为准，v7待写**；**VisualPredicator部分重叠与三上游题录按1193**；"
    "作废结论须同引装置限定；决策层增益须同引1167+1169+1171；1152跨来源效应与short6饱和已降级；"
    "1112根因归属已被1165更正；1129的76.8%与1131的12.9%禁引；τ识别/D1-D8/mechanism_sound已被992/994否证禁引。"
    "**前情：**2026-11-14 04:0x（docs/1190/1191）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced; band lines untouched (zero new band); running was never set")
t2 = F.read_text(encoding="utf-8")
m = re.search(r"^docs_cursor:\s*(\d+)", t2, re.M)
print("cursor:", m.group(1) if m else "?")
m = re.search(r"^running:\s*(\S+)", t2, re.M)
print("running:", m.group(1) if m else "?")
print("has_1193:", "1193" in t2)