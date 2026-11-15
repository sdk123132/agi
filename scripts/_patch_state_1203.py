"""One-shot bounded state patch for docs/1202-1203 round (auto-state-agi.md)."""
import io
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1202+1203 = 研究状态诚实评估轮（两线综合，只读，零新带零新生命、未跑实验、未产新手稿；"
    "预注册1202先落盘后评估；v0–v8原文一字未改、未写v9）**。判 **`plateau_confirmed_pause_recommended`**。"
    "**⚠本轮不强行产出，是硬规则7「如实记录并停止铺量不刷文档」的执行**。"
    "**五维评估确认无新高价值非阻塞方向**："
    "**A成文线已收敛**——v8(1199)参考文献22条全核实、新颖性划界精确（ExoPredicator11维+VisualPredicator部分重叠+三上游）、"
    "实验结论完整成文（推断层两带正+决策层否证+作废两带否证+自我否证方法论+14条局限）、附录15条产物全在；"
    "**E1–E4定性为边际润色不值得单独成版v9**（若owner决定投稿届时一次性纳入定稿，否则v8为权威版）；"
    "[7]Pearl/[11]Forbus数百页专著对本文组合层新颖性无直接支撑、边际价值低。"
    "**B实验线两线均达自然终点**——chain推断层两带确立（弱判别/接受率/留出独立化/同来源规模/来源效应）、"
    "决策层与作废路线均已两带关闭、推断层欠账已清；主线v0.15待追认、省带路径穷尽、候选全部受限。"
    "**C非阻塞候选穷尽**——v9润色/专著全文/R16复现/再滚雪球均边际；高价值候选（构造结构真变世界/排序口径反事实/投稿/主线加带采纳）全在owner边界。"
    "**D owner决策清单按价值**：①是否投稿（最直接产出出口）②构造因果结构真变世界（1201强化学术动机，新装置须新预注册）"
    "③排序口径反事实（改src/须指定单一owner blocking⑭）④主线加带/v0.15追认⑤门禁4红处置⑥重启决策层或作废方向。"
    "**E暂停建议**：建议暂停自主铺量；cron若继续触发每轮只做轻量状态核验（running/内存/进程+查新owner决定/新inbox发现），"
    "不强行产文档/开实验；恢复条件=owner对D清单拍板或inbox新高价值发现（先核验再采纳）。"
    "**⚠诚实声明：收敛是研究成熟标志不是失败**——两条路线完整否证+推断层两带正+可审计自我否证方法论已构成完整诚实可发表的研究周期。"
    "**资源**：内存11.11GB、纯文档零实验、未碰其他应用进程。产物仅 docs/1202+1203，无新results**。"
)

EDITS = [
    ("last_run: 2026-11-14 04:50–04:5x（**chain文献精读轮**",
     "last_run: 2026-11-14 04:57–05:0x（**两线状态评估轮**，docs/1202–1203：" + SUMMARY +
     "）。**前班摘要保留如下**：2026-11-14 04:50–04:5x（**chain文献精读轮**"),
    ("docs_cursor: 1201（", "docs_cursor: 1203（" + SUMMARY + "**前班摘要保留如下**：1201（"),
    ("next_chain: **⇒ 2026-11-14 04:5x（docs/1200/1201）：",
     "next_chain: **⇒ 2026-11-14 05:0x（docs/1202/1203）：⚠自主推进达自然收敛点，判 "
    "`plateau_confirmed_pause_recommended`，建议暂停自主铺量等owner决定**。"
    "**成文以v8(docs/1199)为权威版**（E1–E4边际润色，投稿时一次性纳入定稿，不单独成v9）。"
    "**两线实验侧均无高价值非阻塞方向**：chain推断层两带确立+两路线两带关闭+欠账已清；主线候选全部受限。"
    "**⚠cron暂停期间处理**：每轮只轻量核验（running/内存/进程+查新owner决定/新inbox发现），不强行产文档/开实验（硬规则7不刷文档）。"
    "**恢复条件**：owner对以下任一项拍板，或inbox新高价值发现（先核验再采纳）。"
    "**owner决策清单（按价值）**：①**是否投稿、投往何处**（最直接产出出口，v8已充分）；"
    "②**构造因果结构真会变的世界**（检验作废适用边界，1201精读强化学术动机：Huang机制漂移vs本文布局切换结构延续；新装置须新预注册+新带）；"
    "③**排序口径反事实**（改src/检验绝对计数rank是否接受率机制因果原因，须owner指定src/单一owner blocking⑭）；"
    "④**主线加带/v0.15追认**（省带路径穷尽，加带唯一出路）；⑤**门禁4红处置**（perturbations CRLF/axis-A anchor词表/avoidable-gaps历史存量/strict digest级联）；"
    "⑥**重启决策层或作废方向**（须重设计判据/换装置，新预注册+独立带+对照）。"
    "**引用纪律（累积）**：成文以v8(docs/1199)为准；[12]精读与精化按1201；剩余文献题录按1197；"
    "VisualPredicator部分重叠与三上游题录按1193；作废结论须同引装置限定；决策层增益须同引1167+1169+1171；"
    "1152跨来源效应与short6饱和已降级；1112根因归属已被1165更正；1129的76.8%与1131的12.9%禁引；"
    "τ识别/D1-D8/mechanism_sound已被992/994否证禁引。"
    "**前情：**2026-11-14 04:5x（docs/1200/1201）："),
    ("next_algorithm: **⇒ 2026-11-14 02:5x（docs/1172/1173）：",
     "next_algorithm: **⇒ 2026-11-14 05:0x（docs/1202/1203）：⚠主线自主推进达收敛点，候选全部受限待owner**——"
    "省带路径穷尽（1156），加带是唯一出路待owner；v0.15采纳待追认（D-2026-11-12-04）；"
    "p_body须换机制且无现成候选；换难度代理先验不高。**决策层判据不可用已固化**（误伤95–98%、链vs随机0/3带占优，任何存活增益不可引用）。"
    "**主线无高价值非阻塞方向，暂停自主铺量等owner**（加带/采纳/换机制）。详见docs/1203 owner决策清单④。"
    "**前情：**2026-11-14 02:5x（docs/1172/1173）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 4 anchors replaced; band lines untouched (zero new band); running was never set")
t2 = F.read_text(encoding="utf-8")
m = re.search(r"^docs_cursor:\s*(\d+)", t2, re.M)
print("cursor:", m.group(1) if m else "?")
m = re.search(r"^running:\s*(\S+)", t2, re.M)
print("running:", m.group(1) if m else "?")
print("has_1203:", "1203" in t2)