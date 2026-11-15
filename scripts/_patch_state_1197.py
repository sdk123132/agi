"""One-shot bounded state patch for docs/1196-1197 round (auto-state-agi.md)."""
import io
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1196+1197 = 剩余文献一手验证轮（chain 文献查新，只读，零新带零新生命、未跑实验；"
    "预注册1196先落盘后检索；v0–v7原文一字未改）**。判 **`refs_remaining_corrected`**。"
    "**四项全部核实、无一不存在**："
    "**L1 [1]Almeida&Casals** 完整标题 *From Doyle to AGM: A Survey and an Implementation Roadmap for Belief Change*，"
    "**The European Journal on Artificial Intelligence（SAGE）39(4), November 2026**，期页码691–947，"
    "DOI 10.1177/30504554261426170；**文章级页码未公开取得，以DOI为准不编造**；"
    "**arXiv:2608.14567提交2026-05-29而编号2608(8月)不符属实**（提交5月编号8月，如实记不推断原因）；"
    "**L2 [12]身份从「不明」确认**（一手BibTeX）= **Huang, Zhang, Gong & Glymour (2019) "
    "*Causal Discovery and Forecasting in Nonstationary Environments with State-Space Models*, "
    "ICML 2019, PMLR 97:2901–2910**（PMLR v97=ICML2019）；"
    "**⚠身份系按主题契合认定（非平稳因果+状态空间），v7原无标题，须与原始引用语境核对**；"
    "机制=参数化状态空间+贝叶斯推断（概率取向，与本文符号离散相反）；"
    "**L3 [7]Pearl** *Causality: Models, Reasoning, and Inference* 2nd ed., Cambridge UP, 2009, ISBN 9780521895606（多源）；"
    "**L4 [11]Forbus&de Kleer** *Building Problem Solvers*, MIT Press, 1993, ISBN 9780262061575（多源）。"
    "**四条更正建议D1–D4只写入1197不改v7**（D1补[1]副标题/刊名on/卷期；D2补全[12]身份+注明推断性质；"
    "D3补[7]副标题/版次/ISBN；D4补[11]出版社/ISBN）。"
    "**核实层级如实标注**：[1][12]一手摘要+题录（未读全文）；[7][11]专著题录（未读全文）；"
    "[1]SAGE主站超时改用DOI解析镜像取卷期（一手）。"
    "**资源**：内存11.43GB、纯文档零实验、未碰其他应用进程。产物仅 docs/1196+1197，无新results**。"
)

EDITS = [
    ("last_run: 2026-11-14 04:22–04:2x（**手稿轮**",
     "last_run: 2026-11-14 04:33–04:4x（**chain文献查新轮**，docs/1196–1197：" + SUMMARY +
     "）。**前班摘要保留如下**：2026-11-14 04:22–04:2x（**手稿轮**"),
    ("docs_cursor: 1195（", "docs_cursor: 1197（" + SUMMARY + "**前班摘要保留如下**：1195（"),
    ("next_chain: **⇒ 2026-11-14 04:2x（docs/1194/1195）：",
     "next_chain: **⇒ 2026-11-14 04:4x（docs/1196/1197）：**剩余文献核实完成**，判 "
    "`refs_remaining_corrected`——**[1]补全期刊卷期39(4)Nov2026+澄清编号月份不符实情**、"
    "**[12]身份确认为Huang/Zhang/Gong/Glymour ICML2019 PMLR97:2901–2910（按主题契合认定，须核对原始引用语境）**、"
    "[7]Pearl与[11]Forbus专著题录补全；四条更正建议D1–D4。"
    "**下一步候选（按价值）**：① **手稿 v8** 纳入 D1–D4（参考文献补全；v0–v7原文不改）——最明确非阻塞待办；"
    "② **[12]身份须与原始引用语境核对**（若owner提供v7引用[12]的实际语境）；"
    "③ **主线非阻塞项评估**（加带待owner、采纳待owner、p_body须换机制且无现成候选、换难度代理先验不高）；"
    "④ 构造因果结构真会变的世界检验作废适用边界——**属新装置须新预注册，留owner决定**；"
    "⑤ 排序口径反事实需owner批准改src/（只建议不执行）；⑥ 是否投稿须owner拍板。"
    "**⚠两线实验侧现状**：chain推断层欠账已清、决策层与作废路线均已两带关闭；主线候选全部受限或先验不高"
    "⇒**若无新的高价值实验方向，应如实记录并停止铺量，不为凑轮次开实验**。"
    "**引用纪律（累积）**：**成文以v7(docs/1195)为准，v8待写**；剩余文献题录按1197；"
    "VisualPredicator部分重叠与三上游题录按1193；作废结论须同引装置限定；决策层增益须同引1167+1169+1171；"
    "1152跨来源效应与short6饱和已降级；1112根因归属已被1165更正；1129的76.8%与1131的12.9%禁引；"
    "τ识别/D1-D8/mechanism_sound已被992/994否证禁引。"
    "**前情：**2026-11-14 04:2x（docs/1194/1195）："),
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
print("has_1197:", "1197" in t2)