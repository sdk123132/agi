"""One-shot bounded state patch for docs/1194-1195 round (auto-state-agi.md)."""
import io
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1194+1195 = 论文手稿 v7（撰写预注册先落盘；成文质量修订，零新带零新生命、未跑实验、"
    "**不新增实验读数，R1–R22全部沿用v6**；**旧版v0–v6(1116/1119/1121/1161/1173/1181/1191)一字未改，"
    "收口核验字节数 14276/16955/21296/21310/20426/24699/24025 全部UNCHANGED**）。"
    "判 **`v7_written_corrections_applied`**。**⚠诚实定位：v7不是新科学进展，核心实验结论同v6，"
    "实质是把1193查新核实纳入手稿使划界更精确、引用更可靠，不借改版夸大贡献**。"
    "**C1–C6全部落实并逐条字符串核验命中（16项检查全OK）**："
    "**C1 §2.5新增VisualPredicator(Liang ICLR2025 Spotlight arXiv:2410.23156)六维划界表**，"
    "**承认best-so-far接受-拒绝部分重叠**（Algorithm 1维护ρ_best/ν_best仅当解题率更优才更新整模型，"
    "与本文proposed.rank<incumbent.rank在「不更优则拒绝」逻辑同构）；"
    "**C2 「接受-拒绝」不称首创**（摘要/§1/§2.5/§7四处），划界依据落到「有无per-proposal审计记录/有无支持撤回触发作废」；"
    "**C3 Silver2023(AAAI 37(10):12120–12129 DOI 10.1609/aaai.v37i10.26429)列为「候选提出—评分—选择」同构环节更早一手来源**；"
    "**C4 [14]Generative Agents从「转引」升级「一手全文§4.1」**（recency指数衰减因子0.995、importance LLM 1–10、"
    "relevance余弦相似度、加权求和α=1、UIST'23 DOI 10.1145/3586183.3606763），**保留「检索加权非证据作废」层次限定**；"
    "**C5 参考文献新增[20]Chitnis2022 IROS pp.4166–4173 arXiv:2105.14074 / [21]Silver2023 / [22]VisualPredicator**；"
    "**C6 §7维持外生过程缺口**（三上游均不建模外生过程，该能力ExoPredicator独占）。"
    "**核心三要素（可作废认证+逐条接受/回滚journal+可审计硬约束）仍未被任何最近邻覆盖**⇒"
    "判词不是定位被推翻，是降级「接受-拒绝首创」这一过宽表述。"
    "**附录A 15条产物路径逐条核实全在0缺失**。**不外发**：未投稿未上传未发送。"
    "**资源**：内存11.37GB、纯文档零实验、未碰其他应用进程。产物仅 docs/1194+1195，无新results**。"
)

EDITS = [
    ("last_run: 2026-11-14 04:13–04:2x（**chain文献查新轮**",
     "last_run: 2026-11-14 04:22–04:2x（**手稿轮**，docs/1194–1195：" + SUMMARY +
     "）。**前班摘要保留如下**：2026-11-14 04:13–04:2x（**chain文献查新轮**"),
    ("docs_cursor: 1193（", "docs_cursor: 1195（" + SUMMARY + "**前班摘要保留如下**：1193（"),
    ("next_chain: **⇒ 2026-11-14 04:2x（docs/1192/1193）：",
     "next_chain: **⇒ 2026-11-14 04:2x（docs/1194/1195）：**手稿 v7 已落盘**，判 "
    "`v7_written_corrections_applied`——**C1–C6全部落实并核验命中**：VisualPredicator部分重叠承认、"
    "接受-拒绝不称首创、Silver2023列为同构环节更早来源、[14]升级一手(0.995/α=1)、三上游参考文献补全、外生过程缺口维持；"
    "**七版旧手稿字节数全部UNCHANGED、附录15条产物全在**。**成文以v7(docs/1195)为准**。"
    "**下一步候选（按价值）**：① **其余未读文献一手验证**（[7]Pearl/[11]Forbus/[12]Huang、[1]卷期页码取期刊正式版）——只读查新；"
    "② **主线非阻塞项评估**（加带待owner、采纳待owner、p_body须换机制且无现成候选、换难度代理先验不高）；"
    "③ 构造因果结构真会变的世界检验作废适用边界——**属新装置须新预注册，留owner决定**；"
    "④ 排序口径反事实需owner批准改src/（只建议不执行）；⑤ 是否投稿须owner拍板。"
    "**⚠两线实验侧现状**：chain推断层欠账已清、决策层与作废路线均已两带关闭；主线候选全部受限或先验不高"
    "⇒**若无新的高价值实验方向，应如实记录并停止铺量，不为凑轮次开实验**。"
    "**引用纪律（累积）**：**成文以v7(docs/1195)为准**；VisualPredicator部分重叠与三上游题录按1193；"
    "作废结论须同引装置限定；决策层增益须同引1167+1169+1171；1152跨来源效应与short6饱和已降级；"
    "1112根因归属已被1165更正；1129的76.8%与1131的12.9%禁引；τ识别/D1-D8/mechanism_sound已被992/994否证禁引。"
    "**前情：**2026-11-14 04:2x（docs/1192/1193）："),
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
print("has_1195:", "1195" in t2)