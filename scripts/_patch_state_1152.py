"""One-shot bounded state patch for docs/1150-1152 round (auto-state-agi.md).

Updates last_run / docs_cursor / running+round_line / next_chain and APPENDS the
new band registration to band_chain (append-only).  Refuses on non-unique anchors.
"""
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1150+1151+1152 = chain 三件：机制解释更正 + Stage25 评分集剂量预注册 + 结果"
    "（带2234100，判 `stage25_source_effect_only`，57.83s，六门全过，33对）。"
    "①**docs/1150 更正（本代理连续第二次机制解释错误，主动披露）**：1147 §4 的「链在命前被留出证据预加宽」"
    "**解释错误**——读码证实 `observe_validation`(learn.py:209–210) **只 append 到 validation、完全不碰 chain**，"
    "`revise()`(:314–316) 只在 `_pending` 非空（即 fit 产生反例）时才评分 ⇒ **预喂不改链，两臂初始链都是空的**；"
    "真正被改变的是**评分集**。1147 的**数值全部不受影响**，只有机制解释与「初始链状态不同」措辞需更正；"
    "1147 §5 第三混杂结论仍成立。**教训：提出机制解释前必须先读实现，不能从「预喂了数据」直觉推出「链被改了」**。"
    "②**Stage25 正交剂量设计**（docs/1151）：四条件 **S150/S600/H150/H600** 首次把「验证来源」与「评分集规模」拆开"
    "（固定来源比规模、固定规模比来源）；scripts 层子类**只重写 `_feed`** 加 validation 截断，"
    "**AST 冻结 7 函数**(__init__/act/learn_step/run_life/classify/boot_rate/boot_delta)逐字一致；"
    "**新增 C-fit 硬门：四条件喂入 fit 的 transition 数逐位相同（n_bad=0）**⇒单变量性得证。"
    "③**结果（判 stage25_source_effect_only）**：**H-size 假说方向被否证**——"
    "1150 预测「评分集越大⇒分裂子边errors越多⇒条件边越少」，**实测完全相反**："
    "**S150→S600 条件边 5.85→8.36（+43.0%，CI[−3.36,−1.73]）**、"
    "**H150→H600 4.36→5.21（+19.4%，CI[−1.39,−0.39]）**，两来源内部方向一致=**规模越大条件边越多**；"
    "strong率 S150 72.7%→S600 **90.9%**（+18.2pp CI排0）、H150 72.7%→H600 78.8%（不达标）。"
    "**来源效应稳健**：同规模下 **S150−H150 +25.4%（CI[+0.76,+2.27]）**、"
    "**S600−H600 +37.7%（CI[+2.09,+4.21]）**⇒**控制规模后来源差异依然成立**；同规模 strong 差均不显著。"
    "**⚠判词与数据方向差异（如实说明不掩盖）**：预注册 size_ok 要求 ΔD>0（H-size方向），实测 Δ 为负故落第8条，"
    "**但规模效应显著存在只是方向相反**，判词标签不代表规模无影响；"
    "**预注册设计不足：判词树未设「反向显著」分支，下轮起剂量实验须含正反双向**。"
    "④**新发现 short6 留出评分集 150 条即饱和**：H150 与 H600 最终链 **19/19 命逐位相同**"
    "（条件边70=70、strong13=13），而 **validation_len 19/19 确实不同(150 vs 600)**⇒截断真生效；"
    "revise_entries 18/19 相同、n_fit_fed 均600；**对照 sparse_8 仅 1/14 相同**⇒"
    "**按「全零警觉」核验为真实收敛非装置bug**。**分族**：sparse_8(14对) S150→S600 +51.2%、H150→H600 +37.8%、"
    "S150−H150 +13.9%(**CI含0**)、S600−H600 +21.5%、S600 strong **100%**；"
    "short6(19对) S150→S600 +36.5%、**H150→H600 Δ=0 CI[0,0]**、S150−H150 +34.6%、S600−H600 **+52.1%**。"
    "**机制重解（⚠定性推断未直接验证）**：rank=(−correct,errors,width) 且 correct=coverage−errors **领先**，"
    "分裂子边在原边答错/不覆盖处**新增答对**，大评分集下该绝对计数增益压过 errors 恶化⇒更易接受；"
    "同命评分与fit同分布同轨迹⇒子边恰覆盖这些点⇒correct增益大，跨命留出分布散⇒泛化不足。"
    "**下一步可直接读 journal 的 incumbent/proposed 的 errors/coverage/width 离线验证（零新带高价值）**。"
    "**影响**：1150 读码事实不受影响但其 H-size 假说被否证（原文不改）；1147 §5 第三混杂仍成立且进一步拆清"
    "=**来源与规模都有独立效应，过去两臂差异是两者叠加**；**引用纪律再加一层：引1134/1136/1138/1142/1144臂间差异"
    "须同引1147 §5 + 1150 + 1152**。1129的76.8%与1131的12.9%仍禁引。"
    "**限定**：单带须独立带复现；留出样本共享CI偏窄（八轮未解决）；S150冻结改变同命评分时序（预注册已声明）；"
    "机制解释未直接观测rank分量；不判存活。**资源**：内存12.38GB、单进程、**affinity=0xFFFF**、BelowNormal、"
    "**未碰其他应用进程**（开工查得两个外部 本地ai\\mtkenv python，未动）。"
    "产物 results/stage25_validation_dose_2234100_20261114.json、脚本 stage25_validation_dose.py + _mk_stage25.py；"
    "src/与装置字节不动**。"
)

EDITS = [
    ("last_run: 2026-11-14 00:0x–00:2x（**主线 main_algorithm**，docs/1148–1149：",
     "last_run: 2026-11-14 00:1x–00:3x（**chain**，docs/1150–1152：" + SUMMARY +
     "）。**前班摘要保留如下**：2026-11-14 00:0x–00:2x（**主线 main_algorithm**，docs/1148–1149："),
    ("docs_cursor: 1149（", "docs_cursor: 1152（" + SUMMARY + "**前班摘要保留如下**：1149（"),
    ("running: **Stage25 评分集规模剂量实验（chain，docs/1151 预注册已落盘，带2234100）"
     "——四条件正交拆「验证来源」与「评分集规模」，检验 docs/1150 的 H-size 假说；机制AST冻结已验证，仅_feed重写**\n"
     "round_line: main_algorithm",
     "running: 无\nround_line: chain（**本轮 1150–1152 实际推 chain**；上轮 1148/1149 推主线，两线交替正常。"
     "owner 2026-11-12 指示：要因果链框架不要统计学黑箱，见决定台账 D-2026-11-12-02）"),
    ("next_chain: **（本轮 1148/1149 推的是主线，chain 未动；下一轮应回 chain）chain 第一优先仍是 ",
     "next_chain: **Stage25 评分集剂量完成（docs/1151/1152，判 `stage25_source_effect_only`，带2234100）："
     "**H-size 方向被否证——规模越大条件边反而越多**（S内+43.0%、H内+19.4%，CI均排0）；"
     "**来源效应控制规模后仍稳健**（同规模 +25.4%/+37.7%）；**short6 留出评分集150条即饱和**（19/19命链逐位相同，"
     "已按全零警觉核验为真实收敛）。**下一步最高价值**=① **直接读 journal 的 rank 分量离线验证机制**"
     "（`incumbent`/`proposed` 的 errors/coverage/width **已存在于 journal**，纯离线零新带即可检验"
     "「大评分集下分裂新增答对的绝对计数压过errors」这一定性推断——**当前第一优先**）；"
     "② **独立带复现**来源效应与规模效应（硬规则3，单带不成结论）；③ **short6 饱和点定位**"
     "（评分集 50/100/150 剂量找阈值，新预注册）；④ 判词树改进：**剂量实验须含正反双向分支**（本轮设计不足）；"
     "⑤ 留出样本独立化（消CI偏窄，八轮未解决）；⑥ 修复接线重跑1112闭环；⑦ 手稿按三混杂+来源/规模双因素另写新版。"
     "**引用纪律（累积）**：引 1134/1136/1138/1142/1144 的臂间差异**须同引 1147 §5 + 1150 + 1152**；"
     "1129的76.8%与1131的12.9%仍禁引。**前情：**（本轮 1148/1149 推的是主线，chain 未动）chain 第一优先曾是 "),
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
            " || **新增 2234100–2235899 = docs/1151+1152 Stage25 评分集规模剂量"
            "（2026-11-14 00:2x，chain 轴；开轮前 grep results/*.json 核实 non-hash hits=0；"
            "2236100 经核实亦空闲，留后备）**")
        hit += 1
        break
if hit != 1:
    print("ABORT: band_chain line not found")
    raise SystemExit(3)
text = "\n".join(lines)

F.write_text(text, encoding="utf-8")
print("OK: 4 anchors replaced + band_chain appended (2234100-2235899)")