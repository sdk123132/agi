"""One-shot bounded state patch for docs/1200-1201 round (auto-state-agi.md)."""
import io
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1200+1201 = [12]Huang2019全文精读轮（chain 文献精读，只读，零新带零新生命、未跑实验；"
    "预注册1200先落盘后精读；v0–v8原文一字未改）**。判 **`deepread_positioning_refined`**。"
    "**一手全文PMC6730644 §1–§8+41条参考文献完整读到（无截断）；补充材料证明PDF未读如实标注**；arXiv镜像1905.10857。"
    "**六问全答**：Q1模型=时变线性因果X_t=B_tX_t+E_t，因果系数b_ij,t与对数噪声方差h_i,t各服从AR潜过程；"
    "**⚠「非线性」须限定=观测变量线性、潜变量非线性**；Theorem1可识别条件=无环+系数AR(1)+平稳白噪声，不要求Gaussian/faithfulness；"
    "Q2「非平稳助识别」机制=因果方向P(cause)与P(effect|cause)独立变化（软干预视角），即使线性Gaussian可定向；"
    "Q3预测=Markov blanket+MCMC(Metropolis-Hastings)，估计=SAEM+CPF-AS(M=15)；"
    "**Q4本文三要素+修订循环均无覆盖**（无作废认证/无接受-回滚journal/无可审计硬约束/无离散反例修订；是批量参数估计+连续自适应）⇒**无新重叠**；"
    "Q5装置=合成ER图5变量+美国宏观经济季度数据；**⚠「非平稳」本体论不同**：Huang=因果机制本身漂移，本文=布局切换+结构延续；"
    "Huang无跨带复现/无随机对照/无自我否证链。"
    "**四处精化建议E1–E4只写入1201不改v8**（E1非线性限定；E2补独立变化机制；"
    "E3补呼应——Huang预设机制漂移vs本文§5.10结构延续故作废有害，「非平稳」须区分机制漂移vs布局切换；E4 [12]升级一手+arXiv）。"
    "**⚠有价值学术呼应（定性判断非新实验结论）**：Huang「非平稳助识别」与本文§5.10「作废有害」表面矛盾实则互补——"
    "关键在「非平稳」本体论：机制真变时利用变化可识别结构，布局切换结构延续时作废误删正确知识；"
    "本文负结果为「利用变化vs作废知识」适用边界提供实证一侧。**不作新实验结论传播**。"
    "**资源**：内存11.17GB、纯文档零实验、未碰其他应用进程。产物仅 docs/1200+1201，无新results**。"
)

EDITS = [
    ("last_run: 2026-11-14 04:41–04:4x（**手稿轮**",
     "last_run: 2026-11-14 04:50–04:5x（**chain文献精读轮**，docs/1200–1201：" + SUMMARY +
     "）。**前班摘要保留如下**：2026-11-14 04:41–04:4x（**手稿轮**"),
    ("docs_cursor: 1199（", "docs_cursor: 1201（" + SUMMARY + "**前班摘要保留如下**：1199（"),
    ("next_chain: **⇒ 2026-11-14 04:4x（docs/1198/1199）：",
     "next_chain: **⇒ 2026-11-14 04:5x（docs/1200/1201）：**[12]Huang2019全文精读完成**，判 "
    "`deepread_positioning_refined`——**六问全答、无新重叠**；定位方向准确但两处精化（非线性须限定观测线性/潜变量非线性；"
    "补「非平稳助识别」机制）；**有价值呼应：Huang机制漂移vs本文§5.10布局切换结构延续，「非平稳」本体论不同**（定性非新实验结论）；"
    "四处精化建议E1–E4。**下一步候选（按价值）**：① **手稿 v9** 纳入 E1–E4（§2.3精化+[12]升级一手；v0–v8原文不改）；"
    "② **[1][7][11]全文深度阅读**（[7]Pearl/[11]Forbus是专著篇幅大）；"
    "③ **主线非阻塞项评估**（加带待owner、采纳待owner、p_body须换机制且无现成候选、换难度代理先验不高）；"
    "④ 构造因果结构真会变的世界检验作废适用边界——**属新装置须新预注册，留owner决定**（⚠本轮精读强化了该方向的学术价值：Huang预设机制漂移，本文装置结构延续，构造结构真变世界可检验作废适用边界）；"
    "⑤ 排序口径反事实需owner批准改src/（只建议不执行）；⑥ 是否投稿须owner拍板。"
    "**⚠两线实验侧现状**：chain推断层欠账已清、决策层与作废路线均已两带关闭；主线候选全部受限或先验不高"
    "⇒**若无新的高价值实验方向，应如实记录并停止铺量，不为凑轮次开实验**。"
    "**引用纪律（累积）**：**成文以v8(docs/1199)为准，v9待写**；[12]精读与精化按1201；剩余文献题录按1197；"
    "VisualPredicator部分重叠与三上游题录按1193；作废结论须同引装置限定；决策层增益须同引1167+1169+1171；"
    "1152跨来源效应与short6饱和已降级；1112根因归属已被1165更正；1129的76.8%与1131的12.9%禁引；"
    "τ识别/D1-D8/mechanism_sound已被992/994否证禁引。"
    "**前情：**2026-11-14 04:4x（docs/1198/1199）："),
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
print("has_1201:", "1201" in t2)