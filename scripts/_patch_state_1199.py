"""One-shot bounded state patch for docs/1198-1199 round (auto-state-agi.md)."""
import io
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1198+1199 = 论文手稿 v8（撰写预注册先落盘；成文质量修订，零新带零新生命、未跑实验、"
    "**不新增实验读数，R1–R22全部沿用v7**；**旧版v0–v7(1116/1119/1121/1161/1173/1181/1191/1195)一字未改，"
    "收口核验字节数 14276/16955/21296/21310/20426/24699/24025/30335 全部UNCHANGED**）。"
    "判 **`v8_written_refs_completed`**。**⚠诚实定位：v8不是新科学进展，核心实验结论同v7，"
    "实质是把1197剩余文献核实纳入参考文献+把[12]身份从推断升级为语境确认**。"
    "**D1–D5全部落实并逐条字符串核验命中（14项检查全OK）**："
    "**D1 [1]补全**副标题A Survey and an Implementation Roadmap for Belief Change、"
    "刊名The European Journal on Artificial Intelligence、**39(4)Nov2026**期页码691–947、"
    "保留arXiv编号2608(8月)与提交2026-05-29(5月)不符标注、文章级页码以DOI为准不编造；"
    "**D2 [12]身份确认+补全**=Huang/Zhang/Gong/Glymour(2019) Causal Discovery and Forecasting in "
    "Nonstationary Environments with State-Space Models, ICML2019 PMLR97:2901–2910；"
    "**⚠身份经v1(1119)/v2(1121)原始引用语境「非平稳因果发现Huang et al.2019(PMLR v97)」确认，非纯推断**"
    "（本轮自查早期手稿取得直接证据，不依赖owner）；"
    "**D3 [7]Pearl**补副标题Models Reasoning and Inference/2nd ed./Cambridge UP/ISBN9780521895606；"
    "**D4 [11]Forbus**补MIT Press/1993/ISBN9780262061575；"
    "**D5 §2.3补[12]机制对照句**（参数化状态空间+贝叶斯推断vs本文符号离散，同涉非平稳因果载体相反）。"
    "**附录A 15条产物路径逐条核实全在0缺失**。**不外发**：未投稿未上传未发送。"
    "**资源**：内存11.31GB、纯文档零实验、未碰其他应用进程。产物仅 docs/1198+1199，无新results**。"
)

EDITS = [
    ("last_run: 2026-11-14 04:33–04:4x（**chain文献查新轮**",
     "last_run: 2026-11-14 04:41–04:4x（**手稿轮**，docs/1198–1199：" + SUMMARY +
     "）。**前班摘要保留如下**：2026-11-14 04:33–04:4x（**chain文献查新轮**"),
    ("docs_cursor: 1197（", "docs_cursor: 1199（" + SUMMARY + "**前班摘要保留如下**：1197（"),
    ("next_chain: **⇒ 2026-11-14 04:4x（docs/1196/1197）：",
     "next_chain: **⇒ 2026-11-14 04:4x（docs/1198/1199）：**手稿 v8 已落盘**，判 "
    "`v8_written_refs_completed`——**D1–D5全部落实并核验命中**：[1]期刊卷期补全、"
    "**[12]身份经v1/v2原始引用语境确认（非纯推断）**、[7]Pearl/[11]Forbus专著题录补全、§2.3机制对照句；"
    "**八版旧手稿字节数全部UNCHANGED、附录15条产物全在**。**成文以v8(docs/1199)为准**。"
    "**下一步候选（按价值）**：① **[1][7][11][12]全文深度阅读**（题录已核，全文仍未读）——只读查新；"
    "② **主线非阻塞项评估**（加带待owner、采纳待owner、p_body须换机制且无现成候选、换难度代理先验不高）；"
    "③ 构造因果结构真会变的世界检验作废适用边界——**属新装置须新预注册，留owner决定**；"
    "④ 排序口径反事实需owner批准改src/（只建议不执行）；⑤ 是否投稿须owner拍板。"
    "**⚠两线实验侧现状**：chain推断层欠账已清、决策层与作废路线均已两带关闭；主线候选全部受限或先验不高"
    "⇒**若无新的高价值实验方向，应如实记录并停止铺量，不为凑轮次开实验**。"
    "**⚠成文线已高度完善**：v8参考文献22条全部题录核实、新颖性划界精确（三上游+VisualPredicator部分重叠承认）、"
    "引用分级可靠；**继续改版的边际价值递减，下一步应转向全文深度阅读或等owner对投稿/实验方向的決定**。"
    "**引用纪律（累积）**：**成文以v8(docs/1199)为准**；剩余文献题录按1197；VisualPredicator部分重叠与三上游题录按1193；"
    "作废结论须同引装置限定；决策层增益须同引1167+1169+1171；1152跨来源效应与short6饱和已降级；"
    "1112根因归属已被1165更正；1129的76.8%与1131的12.9%禁引；τ识别/D1-D8/mechanism_sound已被992/994否证禁引。"
    "**前情：**2026-11-14 04:4x（docs/1196/1197）："),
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
print("has_1199:", "1199" in t2)