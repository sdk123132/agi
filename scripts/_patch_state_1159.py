"""One-shot bounded state patch for docs/1159 round (auto-state-agi.md).

Verification-only round: zero new band, zero new lives, no experiment run.
Updates last_run / docs_cursor / next_chain.  running was never set this round.
"""
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1159 = chain 证据资格核验（零新带零新生命、**未跑任何实验**，不产生新判词）："
    "**关闭 docs/1158 §6 登记的两处待核实逻辑矛盾——均已被既有更正完整覆盖**。"
    "**独立核实三步**：①读产物 chain_v05_identified_vs_truth_20261112.json，自带判词 "
    "**UNSOUND**，n_params14 / n_excludes_truth3 / claimed_identified3，三个FALSE括号="
    "**gate_miss_edge(真值1.2 区间[0.904,1.077])、interaction_radius(真值1.0 区间[0.904,0.904])、"
    "sensor_tolerance(真值0.2 区间[0,0.00905]，真值/上界22.09倍)**；v055 那份同为3/14。"
    "②Grep 查既有更正 ⇒ 命中 **docs/992（判词refuted，三个identified括号排除真值）** 与 "
    "**docs/994（判词refuted，D5v2恒真）**。③读两份更正确认覆盖："
    "**992 不仅覆盖三个括号，还指出 D1 的 answered_without_the_term=0 是 docs/948 §7 预先承诺"
    "关闭继承主张的地板效应，并做了11项文档↔产物核对(10项不成立)**；"
    "**994 用变异测试证明 D5v2 恒真——8种输入全PASS，含把14个括号全部推到真值之外那种，"
    "代码注释自写「这里总是PASS」**。⇒**既有更正比外部报告更深入（提供判别力证据与文档对账）**；"
    "**外部报告(glm_audit_cert_value/closed_evidence_20261114)关于D5v2/D1的部分属重述已更正历史，"
    "不构成新发现，采纳口径改为「与既有更正一致」，其余约30项已核实事实不受影响**。"
    "**处置**：关闭1158 §6待办；**不重复审计、不新开实验、不占带号**；992/994/1158原文一律不改。"
    "**附带检查（结果良好）**：Grep mechanism_sound|D1-D8|τ完全识别 于 docs/1000+ ⇒"
    "**唯一命中是1158 §6本身**⇒**992/994否证未被后续任何文档当作有效结论引用**；"
    "且**当前chain主线(Stage16–26b)判据是极性中立weak/strong与接受率分量，与被否证的旧认证体系无继承关系**。"
    "**两线现状**：chain **核心机制已两带确立**(1158 接受率差+38.79%两族达标)，可做手稿新版/留出样本独立化；"
    "主线 **省带路径已穷尽**(1156 §5)，加带待owner、换机制p_body须两道预门。"
    "**本轮未开实验的理由如实记**：完成独立核实+去重+引用检查三项实质工作，**避免一次重复审计**；"
    "按「不刷文档不铺量」纪律不为凑轮次开实验。**下一轮建议：chain 手稿新版**"
    "（核心结论两带确立具备成文条件，不属owner禁区）。**资源**：内存12.28GB、纯只读、"
    "未碰其他应用进程（两个外部 本地ai\\mtkenv python 未动）；产物仅本文档，无新results**。"
)

EDITS = [
    ("last_run: 2026-11-14 00:5x–01:0x（**chain**，docs/1157–1158：",
     "last_run: 2026-11-14 01:1x（**chain 核验轮**，docs/1159：" + SUMMARY +
     "）。**前班摘要保留如下**：2026-11-14 00:5x–01:0x（**chain**，docs/1157–1158："),
    ("docs_cursor: 1158（", "docs_cursor: 1159（" + SUMMARY + "**前班摘要保留如下**：1158（"),
    ("next_chain: **Stage26b 独立带复现成功（docs/1157/1158",
     "next_chain: **⇒ 2026-11-14 01:1x（docs/1159 核验轮）：**1158 §6 登记的两处待核实逻辑矛盾"
    "（D5v2区间含0却identified、D1 answered=0却pass与mechanism_sound并存）**已独立核实为「早已被 "
    "docs/992 与 docs/994 以 refuted 更正」，且既有更正更深入（992 含11项文档对账10项不成立 + D1地板效应；"
    "994 含变异测试8/8全PASS证明恒真）⇒**外部报告该部分属重述历史，不作新发现**；**待办已关闭**；"
    "**附带检查：992/994 否证未被 docs/1000+ 任何文档误引（唯一命中是1158自身），引用纪律良好**；"
    "**当前chain主线判据与被否证的旧认证体系无继承关系**。"
    "**下一轮第一优先 = chain 手稿新版**（核心机制已两带确立：接受率差+38.79%、两族达标、"
    "correct为判别量、统一解释规模效应；按「三混杂+来源/规模双因素+接受率机制」另写新版，"
    "**硬规则4旧版1116/1119/1121一律不改**；**论文撰写不属owner禁区**）。"
    "**其余候选**：留出样本独立化（消CI偏窄，**十轮未解决**）；修复接线重跑1112闭环；"
    "若证「口径是因」需owner批准改src/做反事实（只建议不执行）。"
    "**主线侧**：省带路径已穷尽（1156 §5），**加带待owner**；换机制类p_body须新预注册+决策出口/剂量两道预门。"
    "**⚠两线同时处于收口/待决状态，不为凑轮次铺量**（1159 已示范：核验去重也是实质工作）。"
    "**引用纪律（累积）**：引1134/1136/1138/1142/1144臂间差异须同引 1147 §5 + 1150 + 1152 + 1154 + 1158；"
    "1129的76.8%与1131的12.9%仍禁引；**τ识别/D1-D8/mechanism_sound 已被992/994否证，禁作有效结论引用**。"
    "**前情：**Stage26b 独立带复现成功（docs/1157/1158"),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (last_run/docs_cursor/next_chain); band lines untouched; running was never set")