"""One-shot bounded state patch for docs/1153-1154 round (auto-state-agi.md)."""
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1153+1154 = chain Stage26 修订分量诊断（带2236100，判 `stage26_mechanism_not_explained`，"
    "53.39s，五门全过，34对）。**⚠判词与数据方向相反，必须并列看**："
    "①**先更正上轮未核实断言（本代理第三次同类错误）**：1152 §8 与状态称「journal 分量已存在、纯离线零新带可取」，"
    "**本轮开工打开产物核实：Stage25 产物只有 revise_entries 计数，没有 journal、没有 errors/coverage/width**"
    "⇒必须重跑记录，需新带；1152 原文不改，以 1153 §0 更正；"
    "**纪律加严：凡声称「某数据已存在/可离线取」必须先打开产物核实字段再写文档**。"
    "②**设计**：两条件 S600/H600（同规模600只差来源），scripts 层 **DiagLearner 只读包装 revise()**，"
    "**同时记录被接受与被回滚候选**（消幸存者偏差）；**AST 冻结 9 函数**"
    "(act/_feed/learn_step/run_life/classify/boot_rate/boot_delta/summarize/endpoint)逐字一致；"
    "**C-obs 硬门：包装 vs 原生 5 命 (alive,steps,edges) 逐位一致**⇒纯观测无副作用得证。"
    "③**关键读数（池化34对）**：**H600 split候选 3447 个 > S600 2109 个，但接受率 5.08% vs 15.41%（约3倍差）**"
    "⇒**条件边差异发生在「接受」环节不是「提出」环节**；最终条件边均值 9.38 vs 5.15；"
    "**接受组 mean d_correct：S600 +1.37 / H600 +27.37（20倍）**；"
    "**回滚组 mean d_correct：S600 −8.85 / H600 −29.95**（与接受组符号相反⇒correct 确是判别量）；"
    "接受组 mean d_errors：S600 −1.17 / H600 **−39.98**。"
    "**命级 mean_d_correct 差 +33.09 CI[+21.59,+45.38] 排0（辅助端点达标）**；"
    "**主检验 d_correct>0 比例 14.09% vs 5.58%，Δ+8.51pp CI[+6.06,+10.94] 排0 但 <15pp 阈⇒不达标**；"
    "mean_d_errors 差 +0.006 CI含0 不达标 ⇒ 判词落第8条 not_explained。"
    "**⚠判词设计缺陷（连续第二轮）**：该比例端点基线本就低(14%)，15pp 绝对阈等于要求翻倍以上**过严**；"
    "真正有判别力的 mean_d_correct 只是辅助未进判词。**教训：阈值须按端点基线量级设定，"
    "比例端点优先用相对差或分布检验；主检验应选判别力最强端点**。判词照冻结不改，但数据实际支持机制。"
    "④**分族方向完全一致**：sparse_8(15对) split 933/1795、接受率 **17.26%/4.79%**、条件边10.67/5.73、"
    "接受组dc +1.48/+23.29、mean_d_correct Δ**+18.82 CI[+6.41,+32.48]达标**；"
    "short6(19对) split 1176/1652、接受率 **13.95%/5.39%**、条件边8.37/4.68、接受组dc +1.25/+31.30、"
    "mean_d_correct Δ**+44.36 CI[+27.22,+61.81]达标**；两族 pos_correct_rate 均因绝对阈不达标。"
    "⑤**机制定论（数据支持非仅推断）**：**跨命臂不是提出得少而是接受得少**——跨命评分集分布散，"
    "单反例拟合的子边在其上大量答错⇒d_correct为负⇒回滚，只有真正普适的分裂获大正增益才过关；"
    "**这同时统一解释1152的规模效应**（评分集越大correct绝对计数越大⇒有效分裂增益被放大⇒更易过关）"
    "⇒**两现象由同一「绝对计数×correct领先」口径解释**。**⚠未做反事实**（改rank口径属src/owner边界）"
    "⇒「口径是因」是强支持解释非已证因果。⑥**幸存者偏差首次实证**：只看存活边会以为跨命分裂少，"
    "实际提得更多杀得更多。**影响**：1152 §5 定性解释获数据支持（原文不改）；"
    "**引用纪律累积：引1134/1136/1138/1142/1144臂间差异须同引 1147 §5 + 1150 + 1152 + 1154**；"
    "1129的76.8%与1131的12.9%仍禁引。**限定**：单带须独立带复现；留出样本共享CI偏窄（九轮未解决）；"
    "候选级同命内相关故主检验用命级配对；不判存活。**资源**：内存12.47GB、单进程、**affinity=0xFFFF**、"
    "BelowNormal、**未碰其他应用进程**（两个外部 本地ai\\mtkenv python 未动）。"
    "产物 results/stage26_rank_components_2236100_20261114.json、脚本 stage26_rank_components.py + _mk_stage26.py；"
    "src/与装置字节不动**。"
)

EDITS = [
    ("last_run: 2026-11-14 00:1x–00:3x（**chain**，docs/1150–1152：",
     "last_run: 2026-11-14 00:3x–00:4x（**chain**，docs/1153–1154：" + SUMMARY +
     "）。**前班摘要保留如下**：2026-11-14 00:1x–00:3x（**chain**，docs/1150–1152："),
    ("docs_cursor: 1152（", "docs_cursor: 1154（" + SUMMARY + "**前班摘要保留如下**：1152（"),
    ("running: **Stage26 修订分量诊断（chain，docs/1153 预注册已落盘，带2236100）"
     "——直测 correct/errors 分量，含被回滚候选消幸存者偏差；DiagLearner 只读包装，C-obs 门验无副作用**\n"
     "round_line: chain",
     "running: 无\nround_line: chain（**本轮 1153/1154 推 chain 机制确证**；**⚠两线交替欠账：chain 已连推 "
     "1150–1154，下一轮必须回主线**做世界难度低维化再分层（docs/1149 留下的唯一可救路径，零新带可试）。"
     "owner 2026-11-12 指示见决定台账 D-2026-11-12-02）"),
    ("next_chain: **Stage25 评分集剂量完成（docs/1151/1152",
     "next_chain: **Stage26 分量诊断完成（docs/1153/1154，判 `stage26_mechanism_not_explained`，带2236100）："
     "**判词与数据方向相反**——主检验比例端点 Δ+8.51pp 排0 但<15pp阈故不达标，"
    "**而辅助 mean_d_correct Δ+33.09 CI[+21.59,+45.38] 达标**；"
    "**核心发现：跨命臂 split 候选更多(3447 vs 2109)但接受率仅 5.08% vs 15.41%**"
    "⇒**差异在接受环节非提出环节**；接受组 d_correct +27.37 vs +1.37、回滚组 −29.95 vs −8.85（符号相反）"
    "⇒**1152 定性解释获数据支持，且统一解释了规模效应**（同一「绝对计数×correct领先」口径）。"
    "**幸存者偏差首次实证**。**⚠未做反事实**（改rank属src/owner边界）⇒口径是因是强支持解释非已证因果。"
    "**下一轮必须回主线**（chain 已连推1150–1154，交替欠账）。chain 后续最高价值="
    "① **独立带复现接受率差**（硬规则3，最明确正结果）；② **判词设计改进**：比例端点用相对差或分布检验、"
    "主检验选判别力最强端点（**连续两轮设计不足：1152未设反向分支、1154阈值与端点错配**）；"
    "③ 留出样本独立化（消CI偏窄，九轮未解决）；④ 若证「口径是因」需 owner 批准改 src/ 做反事实（**只建议不执行**）；"
    "⑤ 修复接线重跑1112闭环；⑥ 手稿按三混杂+来源/规模双因素+接受率机制另写新版。"
    "**引用纪律（累积）**：引 1134/1136/1138/1142/1144 臂间差异**须同引 1147 §5 + 1150 + 1152 + 1154**；"
    "1129的76.8%与1131的12.9%仍禁引。**新增纪律（1153教训）**：**凡声称「某数据已存在/可离线取」，"
    "必须先打开产物核实字段再写文档**（本代理第三次未核实断言：1147预加宽解释、1152离线可取说法）。"
    "**前情：**Stage25 评分集剂量完成（docs/1151/1152"),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

lines = text.split("\n")
hit = 0
for i, ln in enumerate(lines):
    if ln.startswith("band_chain:"):
        lines[i] = ln + (
            " || **新增 2236100–2237899 = docs/1153+1154 Stage26 修订分量诊断"
            "（2026-11-14 00:3x，chain 轴；开轮前 grep results/*.json 核实 non-hash hits=0；"
            "2238100 经核实亦空闲，留后备）**")
        hit += 1
        break
if hit != 1:
    print("ABORT: band_chain line not found")
    raise SystemExit(3)
text = "\n".join(lines)

F.write_text(text, encoding="utf-8")
print("OK: 4 anchors replaced + band_chain appended (2236100-2237899)")