"""One-shot bounded state patch for docs/1157-1158 round (auto-state-agi.md)."""
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1157+1158 = chain Stage26b 接受率差独立带复现（带2238100，判 "
    "`stage26b_replicated_accept_rate_gap`，37.48s，五门全过，33对）——**两带确立**。"
    "①**两带并列**：池化接受率 S600 **15.41%→16.74%**、H600 **5.08%→9.23%**（两带 H 均更低）；"
    "**H 的 split 候选两带都提得更多**（3447/1918 vs S 2109/1631）⇒**差异在接受环节非提出环节，两带一致**；"
    "条件边均值 S 9.38/8.06、H 5.15/5.36；**接受组Δcorrect S +1.37/+1.29（高度一致）、H +27.37/+21.38**；"
    "回滚组 S −8.85/−6.32、H −29.95/−45.75（**符号与接受组相反，两带一致**）；"
    "命级 mean_d_correct 差 +33.09 CI[+21.59,+45.38] / **+29.76 CI[+20.26,+40.10]** 两带均达标。"
    "**本带主端点（命级接受率相对差，预注册执行前冻结）**：mean_S 22.20% vs mean_H 13.59%，"
    "Δ**+8.61pp**、**相对+38.79%**、CI[+4.89,+12.36]pp **达标**（命级等权高于池化率，两口径同报不混用）。"
    "②**口径修正获确证（重要方法论）**：1154 原口径端点（d_correct>0 比例）用 **15pp绝对阈两带均不达标**"
    "（+8.51pp/+6.81pp），**改20%相对阈后两带均达标**（+60.4%/+38.27%）"
    "⇒**确证1154判not_explained系阈值与端点基线错配，非机制无证据**；"
    "**新口径执行前冻结于1157且同报原口径，非「换端点直到显著」**。"
    "③**分族两族主端点均达标**：sparse_8(14对) 池化接受率16.48%/7.15%、相对差**+48.12%** CI[+4.74,+17.06]、"
    "mean_dc +26.70 CI[+14.78,+38.57]；short6(19对) 16.99%/11.59%、相对差**+31.64%** CI[+2.42,+11.56]、"
    "mean_dc +32.01 CI[+17.81,+47.48]；两族原口径绝对阈均不达标、相对阈均达标。"
    "④**门**：C-device过(validation49/revise571，**自检命短如实记**)、C-leak 0、"
    "**C-obs过(DiagLearner vs 原生5命edges逐位一致)**、C-split过(1631/1918)、G零漂移过；"
    "**C-frozen：10函数AST逐字一致**(act/_feed/learn_step/run_life/classify/boot_rate/boot_delta/"
    "summarize/endpoint/revise)。留出池 sparse_8 2667/short6 4490。"
    "⑤**定论（两带支撑）**：跨命评分下分裂提得更多接受得更少；correct确为判别量；"
    "跨命接受组增益门槛远高⇒只有真正普适的分裂过关；**统一解释条件边差异与规模效应**"
    "（同一「绝对计数×correct领先」口径）。**⚠两带确立≠因果已证**（rank反事实需改src/属owner边界）。"
    "⑥**外部清算核验（inbox两份新报告 glm_audit_cert_value_20261114 / glm_audit_closed_evidence_20261114）**："
    "委派只读核查，**两份完整可读无乱码**；W7=认证「有空间但不活」账+v2手稿叙事审计+三协议骨架(建议)，"
    "W8=17条已关闭路线证据资格审查；**抽查约30项事实核实成立**（learn.py:311–316早退、stage14 "
    "no_meal_with_positive=0与160命全n_forage_claims=1、stage12否决0/5736与0/10417、stage11池化+10pp CI[+1,+19]、"
    "docs/1121摘要确写「根因是选择偏差」而1126已降级、_rho_field接线两处、1051全admissible=false等）；"
    "**未发现实质数字错误**（唯一不符是报告写docs_cursor=1147已过期，属写作时点值）；"
    "未能核实W2/W4转引与Stage19b–24数字及外部查新；**资格判语与根因归属属报告判断不作事实采纳**；"
    "**无越界执行要求**（改src schema/手稿v3/台账更正均明示只建议归owner）。"
    "**新登记两处待核实逻辑矛盾（报告指出，本循环尚未独立核实，不作结论）**："
    "**D5v2 区间[0,0.0628]却identified=true**；**D1 answered=0且pass=true与verdict=mechanism_sound并存**。"
    "**限定**：留出样本共享CI偏窄（**十轮未解决**）；**效应量有带间变异**（本带接受率差小于首带，"
    "不宜引单带点估计作定量结论）；候选级同命内相关故主检验命级配对；不判存活。"
    "**资源**：内存12.17GB、单进程、**affinity=0xFFFF**、BelowNormal、**未碰其他应用进程**。"
    "产物 results/stage26b_accept_rate_replicate_2238100_20261114.json、脚本 stage26b_accept_rate_replicate.py "
    "+ _mk_stage26b.py；src/与装置字节不动、不改1153/1154原文**。"
)

EDITS = [
    ("last_run: 2026-11-14 00:4x–00:5x（**主线 main_algorithm**，docs/1155–1156：",
     "last_run: 2026-11-14 00:5x–01:0x（**chain**，docs/1157–1158：" + SUMMARY +
     "）。**前班摘要保留如下**：2026-11-14 00:4x–00:5x（**主线 main_algorithm**，docs/1155–1156："),
    ("docs_cursor: 1156（", "docs_cursor: 1158（" + SUMMARY + "**前班摘要保留如下**：1156（"),
    ("running: **Stage26b 接受率差独立带复现（chain，docs/1157 预注册已落盘，带2238100）"
     "——主端点改相对差20%修正1154阈值错配，机制10函数AST冻结**\nround_line: main_algorithm",
     "running: 无\nround_line: chain（**本轮 1157/1158 推 chain 并完成两带确立**；上轮 1155/1156 推主线，"
     "交替正常。**下一轮可推主线或 chain 收口项**：chain 侧接受率机制已两带确立，"
     "可转向手稿新版或核实 D5v2/D1 逻辑矛盾（零新带）；主线侧省带路径已穷尽、加带待 owner。"
     "owner 2026-11-12 指示见决定台账 D-2026-11-12-02）"),
    ("next_chain: **（本轮 1155/1156 推主线，chain 未动；**下一轮可回 chain**）chain 第一优先=",
     "next_chain: **Stage26b 独立带复现成功（docs/1157/1158，判 `stage26b_replicated_accept_rate_gap`，"
     "带2238100）——**接受率差两带确立**：池化接受率 S 15.41%/16.74% vs H 5.08%/9.23%；"
     "本带主端点相对差+38.79% CI[+4.89,+12.36]pp，**两族均达标**（sparse_8 +48.12%、short6 +31.64%）；"
     "**原口径改相对阈后两带均达标⇒确证1154阈值错配**。**⚠两带确立≠因果已证**（rank反事实需src/，owner边界）。"
     "**下一步最高价值**=① **手稿新版**（按「三混杂+来源/规模双因素+接受率机制」另写，硬规则4旧版不改；"
     "**chain 核心机制已两带确立，具备成文条件**）；② **核实 D5v2/D1 两处逻辑矛盾**"
     "（D5v2 区间[0,0.0628]却identified=true；D1 answered=0且pass=true与mechanism_sound并存；"
     "**外部报告指出、本循环尚未独立核实**，零新带离线可查）；③ **留出样本独立化**（消CI偏窄，**十轮未解决**）；"
     "④ 若证「口径是因」需 owner 批准改 src/ 做反事实（**只建议不执行**）；⑤ 修复接线重跑1112闭环。"
     "**注意效应量带间变异**（本带接受率差小于首带），**不宜引单带点估计作定量结论**。"
     "**引用纪律（累积）**：引 1134/1136/1138/1142/1144 臂间差异**须同引 1147 §5 + 1150 + 1152 + 1154 + 1158**；"
     "1129的76.8%与1131的12.9%仍禁引。**前情：**（1155/1156 推主线）chain 曾第一优先="),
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
            " || **新增 2238100–2239899 = docs/1157+1158 Stage26b 接受率差独立带复现"
            "（2026-11-14 00:5x，chain 轴；开轮前 grep results/*.json 核实 non-hash hits=0；"
            "2240100 经核实亦空闲，留后备）**")
        hit += 1
        break
if hit != 1:
    print("ABORT: band_chain line not found")
    raise SystemExit(3)
text = "\n".join(lines)

F.write_text(text, encoding="utf-8")
print("OK: 4 anchors replaced + band_chain appended (2238100-2239899)")