"""One-shot bounded state patch for docs/1155-1156 round (auto-state-agi.md).

Offline main-line round: zero new band -> band lines untouched.
"""
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1155+1156 = 主线世界难度低维化再分层（零新带纯离线2.32s，判 "
    "`still_underpowered_after_difficulty_stratification`）。**还交替欠账**（chain连推1150–1154后必回主线）。"
    "**方法上成功、统计上仍不足**：①**G-recon 新硬门：723 条命的重建布局哈希与产物记录逐位一致、0 不符**"
    "（由 switches[0].phase_seed 经确定性 transfer_world 重建，按 device:152–155 同口径算 sha1[:12]）"
    "⇒**「离线确定性重建世界」被证实可用，是可复用方法资产**；另 381 命无 switches 经核实为"
    "**未活到100步切换即死亡、必然非fired**，且三层 fired 数之和 211/178/169 与1050逐位相同⇒覆盖无遗漏。"
    "②**难度分层确实分开了**：nn_mean 三层难度均值 **1.674/2.788/3.892** 梯度清晰、**3层全过样本门**"
    "（对比1149哈希分层724层0层可用）；spread 三层 5.765/7.186/8.449。"
    "③**但6个层的 b1−b3 差 CI 全部含0**：nn_mean high Δ+0.0887 CI[−0.1109,0.2828]单调降、"
    "mid Δ+0.0150 CI[−0.1674,0.1948]非单调、**low Δ+0.1535 CI[−0.0084,0.3148]非单调(b2反弹)**；"
    "spread high Δ+0.0450 CI[−0.1526,0.2420]、mid Δ+0.1033 CI[−0.0858,0.2910]、"
    "low Δ+0.0934 CI[−0.0655,0.2579]单调降。**low层下界−0.0084最接近0但仍跨0，不得称接近显著**。"
    "④**反直觉读数（⚠定性非结论）**：**衰减不集中在高难度层反而在低难度(资源密集)层最大**"
    "（nn_mean low +0.1535 vs high +0.0887；spread 亦 low 层单调降）；可能因密集时切换前策略更顺手、"
    "切换后落差更大；**但该层非单调且CI含0，不构成结论，不得声称衰减由低难度世界驱动**。"
    "⑤**路线收口（本轮最重要）**：**省带路径已全部走完**——布局哈希过散(1149)、前段选择效应退化(1149)、"
    "**难度低维化分层成功但仍不可分离(本轮)**⇒**不加带已无可见提分辨率手段**；"
    "**1050「确立趋势需更多带」现由三轮独立尝试支撑，非初始推测**；**加带成唯一出路且属owner决策**。"
    "**本循环不擅自加带**：三轮均判underpowered后继续加带属铺量，应先由owner决定是否值得投入。"
    "**门**：G-recon 723检查0不符、G0对账逐位一致(**未分层CI复现[−0.0234,0.1873]**)、G1恒等式、"
    "G2层完备(两维均=723)、G3确定性。**依赖声明**：transfer_world 属 perturbations.py（门禁已知红项CRLF，docs/859），"
    "**只读调用未修改**，723条零不符反证其语义与产物生成时一致。"
    "**定论**：1050 的 underpowered 与趋势警示词**原样维持**；**难度代理无效≠世界难度无关**（预注册已声明）；"
    "2维×3层=6检验属探索性，正结果须独立带确证。**资源**：内存12.52GB、单进程离线2.32s、"
    "**affinity=0xFFFF**、BelowNormal、**未碰其他应用进程**（两个外部 本地ai\\mtkenv python 未动）。"
    "产物 results/capdiff1155_worlddiff_20261114.json、脚本 capdiff1155_worlddiff.py；"
    "src/与装置字节不动、不改1049/1050/1148/1149原文**。"
)

EDITS = [
    ("last_run: 2026-11-14 00:3x–00:4x（**chain**，docs/1153–1154：",
     "last_run: 2026-11-14 00:4x–00:5x（**主线 main_algorithm**，docs/1155–1156：" + SUMMARY +
     "）。**前班摘要保留如下**：2026-11-14 00:3x–00:4x（**chain**，docs/1153–1154："),
    ("docs_cursor: 1154（", "docs_cursor: 1156（" + SUMMARY + "**前班摘要保留如下**：1154（"),
    ("running: **主线世界难度低维化再分层（main_algorithm，docs/1155 预注册已落盘，零新带纯离线）"
     "——离线重建世界坐标算间距/密度分层，G-recon 哈希逐条对账**\nround_line: chain",
     "running: 无\nround_line: main_algorithm（**本轮 1155/1156 推主线，已还交替欠账**；"
     "**下一轮可回 chain**，首选独立带复现 Stage26 接受率差（docs/1154 最明确正结果，硬规则3）。"
     "owner 2026-11-12 指示见决定台账 D-2026-11-12-02）"),
    ("next_algorithm: **⇒ 2026-11-14 00:2x（docs/1148/1149）",
     "next_algorithm: **⇒ 2026-11-14 00:5x（docs/1155/1156）：世界难度低维化再分层判 "
     "`still_underpowered_after_difficulty_stratification`（零新带）——**方法成功但统计仍不足**。"
     "**G-recon 723条重建哈希零不符**⇒离线确定性重建世界可用（**可复用方法资产**）；"
     "难度分层确实分开（nn_mean 层均值1.674/2.788/3.892，3层全过样本门），**但6层CI全含0**；"
     "**反直觉：衰减反而集中在低难度层**（nn_mean low Δ+0.1535 CI[−0.0084,0.3148]，非单调，**不构成结论**）。"
     "**⚠路线收口：省带路径已全部走完**（哈希过散1149 / 前段选择效应1149 / 难度低维化本轮）"
     "⇒**不加带已无可见提分辨率手段；1050「需更多带」现由三轮独立尝试支撑**；"
     "**加带成唯一出路且属 owner 决策；本循环不擅自加带**（三轮underpowered后继续加带属铺量）。"
     "**下一主线候选**：① **加带决策交 owner**（附本轮§5为依据）；② 换机制类 p_body 候选"
     "（须新预注册+决策出口/剂量两道预门）；③ 等 owner 采纳意向（v0.15追认、K_B=1 sparse_8三带稳健/short6薄）；"
     "④ 换难度代理（可达性/能量密度梯度）仍可能有效但**先验不高，属新探索非当前优先**。"
     "**方法资产**：由 switches[0].phase_seed 经 transfer_world 离线重建世界 + 按 device:152–155 同口径"
     "sha1[:12] 逐条对账（723条零不符）⇒**后续任何需世界结构的离线分析均可用，无需重跑生命**。"
     "**⇒ 前情：2026-11-14 00:2x（docs/1148/1149）"),
    ("next_chain: **Stage26 分量诊断完成（docs/1153/1154",
     "next_chain: **（本轮 1155/1156 推主线，chain 未动；**下一轮可回 chain**）chain 第一优先="
     "**独立带复现 Stage26 的接受率差**（docs/1154：跨命接受率5.08% vs 同命15.41%、"
     "接受组d_correct +27.37 vs +1.37，两族方向一致；**单带不成结论，硬规则3**；"
     "复现须机制冻结+AST验证，判词应改用相对差或分布检验以修正1154阈值错配）。**前情：**Stage26 分量诊断完成（docs/1153/1154"),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced; band lines untouched (zero new band)")