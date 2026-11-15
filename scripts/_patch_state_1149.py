"""One-shot bounded state patch for docs/1148-1149 round (auto-state-agi.md).

Offline main-line round: zero new band -> band_algorithm / band_chain untouched.
Updates last_run / docs_cursor / next_algorithm / next_chain / running /
round_line.  Refuses if any anchor is not unique.  Internal _-prefix script.
"""
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1148+1149 = 主线捕获率递减分层再分解（零新带纯离线2.91s，判 "
    "`still_underpowered_after_stratification`）。**动机**：docs/1050 判 underpowered 是"
    "**分辨率不足非趋势证伪**，其 §1 称「确立需更多带」；本轮发现三带 main 产物含 "
    "**seed_rows per-life 明细**（4800/4224/4224 行，带 alive/steps/death_step/"
    "meals_per_phase/switches[].res_positions_sha）⇒ **试图不加带、靠分层降方差提分辨率**。"
    "**口径 import 复用** capdecl1049_decomp 的 load_band/paired/factor_table/separability/"
    "boot_means/pct_ci，**未改该脚本**（顶层仅常量、main 有 __main__ 保护，import 无副作用）。"
    "**门全过**：G0 对账三带×两族×(7因子 float+fraction + 9 counts + cap_exact + "
    "cap_judge_style) 逐位一致，**未分层 benefit CI 逐位复现 1050 的 [−0.0234,0.1873]**；"
    "G1 恒等式（未触发命 alive 差违例0、D_trig=rate_all×benefit Fraction 相等）；"
    "G2 层完备（层内命数和=400/352/352）；G3 确定性（固定 default_rng 种子 B=10000）。"
    "**三维结果（sparse_8 判决族）**：①**L1 世界布局不可分层**——布局哈希 "
    "**268/400(带1)、228/352(带3)** 近乎一命一世界，724层中**0层**满足三带 fired≥10（558层被剔）；"
    "②**L2 前段进餐完全退化**——**触发命 meals_per_phase[0] 实测 min 17–21 全落 m0≥3 一层**，"
    "而全部命含 **117/103 个零值**⇒**前段没吃到的命根本活不到触发（强选择效应）**，"
    "保留层 n=211/178/169=全部fired，CI 与未分层**逐位相同**零信息增量；"
    "③**L3 慢火 lag≥10**（修正口径后 n=100/90/86、means **0.24/0.2/0.1279** 与1050逐位一致）"
    "**Δ+0.1123 大于总体+0.0818，但 CI[−0.0326,0.2551] 仍含0**；"
    "lag3-9 n=85/62/50 Δ+0.0674 CI[−0.1365,0.2706] 非单调；"
    "lag0-2 n=26/25/33 Δ+0.0192 CI[−0.2424,0.2797] 非单调。"
    "**关键机制读数**：慢火层样本仅总体~47%⇒**分层不但没降方差反因样本减少升方差**"
    "（CI宽 0.2877 vs 总体 0.2107）。**首次给1050的描述性定位补上CI**。"
    "**⚠本轮自身执行偏差（主动披露）**：首跑 L3 用 `lag=ffs−100`，而1050 q2_slices:286–289 "
    "定义是 **`ffs−(ffs//100)*100`（相对所在相位起点）**且仅计 ffs>100，两者只对相位1等价"
    "⇒相位2火被错分，首跑得 n=123/117/111 与1050的100/90/86不符；"
    "**主动核对分箱样本数才发现（两次判词相同，若不对账会静默采信错读数）**；"
    "修正后重跑与1050逐位一致，**首跑产物保留不覆盖不采信**，以 **v2 为采信版**；"
    "**教训：复用历史口径须连分箱定义逐字核对；对账门应覆盖分组样本数而非只聚合值**（下轮起自加）。"
    "**定论**：1050 的 `decomposition_underpowered` 与 `capture_rate_declining_trend_warning` "
    "**原样维持不加强不撤回**；**两条省带路径被排除**（布局哈希过散、前段选择效应）是有信息量的负结果"
    "⇒**加带必要性上升**；唯一留下可救路径=**把布局映射为低维难度指标（资源间距/密度）再分箱**（需新预注册）。"
    "**限定**：L3 是处理后变量只作描述性未进判词；多重比较属探索性任何正结果须独立带确证；"
    "零新带零新生命不动src不改1049/1050原文。"
    "**资源**：内存12.54GB、单进程离线2.91s、**affinity=0xFFFF**、BelowNormal、未碰其他进程。"
    "产物 results/capstrat1148_stratified_v2_20261114.json（采信）+ "
    "capstrat1148_stratified_20261114.json（首跑保留不采信）；脚本 capstrat1148_stratified.py**。"
)

EDITS = [
    ("last_run: 2026-11-13 23:4x 开工 → 2026-11-14 00:0x 收口（**跨日如实标注**；chain，docs/1145–1147：",
     "last_run: 2026-11-14 00:0x–00:2x（**主线 main_algorithm**，docs/1148–1149：" + SUMMARY +
     "）。**前班摘要保留如下**：2026-11-13 23:4x 开工 → 2026-11-14 00:0x 收口（**跨日如实标注**；chain，docs/1145–1147："),
    ("docs_cursor: 1147（", "docs_cursor: 1149（" + SUMMARY + "**前班摘要保留如下**：1147（"),
    ("running: **主线捕获率递减分层再分解（main_algorithm，docs/1148 预注册已落盘，零新带纯离线，"
     "只读三带产物）——检验世界布局/前段成功分层能否分离 fired_benefit**\nround_line: chain",
     "running: 无\nround_line: main_algorithm（**本轮 1148/1149 实际推主线**；两线交替依据：chain 已连推 "
     "1130–1147 十余轮、主线自 1106 后未动。**下一轮应回 chain**，首选 docs/1147 §7 的两臂初始状态对齐实验。"
     "owner 2026-11-12 指示：要因果链框架不要统计学黑箱，见决定台账 D-2026-11-12-02）"),
    ("next_algorithm: **⇒ 2026-11-13 下午（docs/1076/1077）",
     "next_algorithm: **⇒ 2026-11-14 00:2x（docs/1148/1149）：捕获率递减分层再分解判 "
     "`still_underpowered_after_stratification`（零新带纯离线）——**分层未提够分辨率**。"
     "**两条省带路径被排除**：①世界布局哈希过散（268/400、228/352 近乎一命一世界，724层0层可用）；"
     "②前段进餐分层完全退化（触发命 m0 min17–21 全落一层，全部命含117/103个0 ⇒ **前段没吃到的命活不到触发**，强选择效应）。"
     "**慢火 lag≥10 首次有 CI**：Δ+0.1123（大于总体+0.0818）但 **CI[−0.0326,0.2551] 仍含0**，"
     "且样本仅总体47%⇒**分层反而升方差**（CI宽0.2877 vs 0.2107）。"
     "⇒ **1050 的 underpowered 与趋势警示词原样维持；加带必要性上升**。"
     "**下一主线候选（按价值）**：① **世界难度低维化后再分层**（把布局映射为资源间距/密度等连续指标再分箱，"
     "绕开哈希过散——**本轮唯一留下的可救路径**，需新预注册，零新带可试）；② **加带确立趋势**（owner 处置）；"
     "③ 换机制类 p_body 候选（须新预注册+决策出口/剂量两道预门）；④ 等 owner 采纳意向。"
     "**本轮方法教训（须沿用）**：复用历史口径**须连分箱定义逐字核对**（首跑 L3 用 ffs−100 错分相位2火，"
     "1050 定义为 ffs−(ffs//100)*100）；**对账门须覆盖分组样本数而非只聚合值**（下轮起自加）；"
     "首跑产物保留不采信，以 v2 为准。**⇒ 前情：2026-11-13 下午（docs/1076/1077）"),
    ("next_chain: **Stage24 边演化时序完成（docs/1146/1147",
     "next_chain: **（本轮 1148/1149 推的是主线，chain 未动；下一轮应回 chain）chain 第一优先仍是 "
     "**两臂初始状态对齐实验**（消除 docs/1147 §5 发现的**预喂第三混杂**：holdout 臂命前预喂 2781/4355 条留出证据、"
     "self 臂从零开始⇒两臂初始链状态不同，「验证来源」非纯单变量；可选设计：self 臂也预喂等量同命早期证据，"
     "或两臂都不预喂改命内分流；需新预注册新带）。**前情：**Stage24 边演化时序完成（docs/1146/1147"),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (last_run/docs_cursor/running+round_line/next_algorithm/next_chain); "
      "band lines untouched (zero new band)")