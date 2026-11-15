"""One-shot bounded state patch for docs/1126 round (auto-state-agi.md).

Correction round: zero new band, zero new lives -> band_chain NOT touched.
Updates last_run / docs_cursor / next_chain (3 anchors).  Refuses if any anchor
is not unique.  Internal _-prefix script.
"""
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

EDITS = []

EDITS.append((
    "last_run: 2026-11-13 下午班续39（chain，docs/1124–1125：**Stage13b 选择偏差干预确证独立带复现**",
    "last_run: 2026-11-13 下午班续40（chain，docs/1126：**更正——Stage13/13b 确证被高估**（零新带零新生命，只读两份既有产物离线分层；不改 1123/1125 原文硬规则4），判 `no_meal_artifact_no_positive_life`——两带共 **160 个产生「没吃到」主张的 probe 生命，同时含正增益主张者为 0**（with_positive=0、mixed=0、all_negative=160、truncated=0）。结合归纳器「首见动作→单例外推建无条件根主张」路径，这些负主张**很可能只是该生命从未吃到的根主张**，非在有正例区域分出的负边⇒**原「排除归纳器限制」不成立，「干预确证/两带确立」降级为「未证明」**；两带复现的是同一个有缺陷的度量，复现不能修复度量缺陷。**第二异常**：负主张生命空点占比均值仅 0.435/0.405（多数确实吃到过）却仍无正主张，提示加宽/分裂候选可能被 revise 拒绝，须另查。**保留不变**：C0 非侵入性成立、离策空点证据确实存在、克隆只在仿真免费的边界不变。**不反向证伪**：只说未证明，不说选择偏差不是成因。产物 results/stage14_no_meal_shape_20261113.json、脚本 stage14_no_meal_shape_diag.py；src/装置一字未改；本机时钟 22:4x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1124–1125：**Stage13b 选择偏差干预确证独立带复现**",
))

EDITS.append((
    "docs_cursor: 1125（**1124+1125 = chain Stage13b 选择偏差干预确证独立带复现",
    "docs_cursor: 1126（**1126 = chain 更正：Stage13/13b 确证被高估（零新带零新生命，只读 stage13/stage13b 两份产物离线分层；**不改 1123/1125 原文**硬规则4）判 `no_meal_artifact_no_positive_life`。**发现**：两带共 160 个有「没吃到」主张的 probe 生命，**同时含正增益主张者 0**（with_positive=0、mixed=0、all_negative=160、区间截断 0）；observe 臂 0。负主张生命 steps 均值 198.9/215.3（min22/25，max300）、空点占比均值 0.435/0.405、空点=100% 者 18/12；按步数分箱每箱 with_positive 均 0；两族各 40 形态一致。**机制嫌疑**：归纳器首见动作走「单例外推建 when=() 根主张」路径，probe 臂第 1 步即喂离策觅食，若该步空点则根主张即负；此后从未被正例撑开或分裂⇒负主张很可能只是「该生命从未吃到」，非学到区分。**更正表**：①「归纳器有能力产生负主张、排除归纳器限制」⇒**不成立**；②「选择偏差干预确证」⇒降级**与选择偏差一致但未判别**（差异可由采集顺序解释）；③「两带确立」⇒两带复现的是**同一有缺陷度量**，复现不修复缺陷；④新增疑点：吃到过却无正主张，提示 revise 接受/回滚可能拒绝加宽分裂候选（未验证）。**保留**：C0 非侵入性成立、空点证据存在（4097/15909、4746/17227）、克隆只在仿真免费边界不变。**不反向证伪**：数据只支持「原命题未被证明」，不支持「选择偏差不是成因」；1112 观察性诊断仍可能正确但缺判别证据。**判据限制**：forage_ranges 每命上限 8（本次无截断）、when/origin 未记录⇒「单例外推」是基于代码路径的推断非直接观测。**真正判别设计（建议未执行）**：①只统计既有正例又有空点的生命（当前该子集为 0⇒原实验对目标命题零信息）；②门 C1′ 要求同时存在正区间活跃边与负区间活跃边或条件分裂结构，非单条跨零加宽；③产物须落 when/origin/support 数；④对照采集顺序（先真实后离策或随机化首步）排除顺序效应；⑤新度量先冻结再独立带复现。产物 results/stage14_no_meal_shape_20261113.json、脚本 stage14_no_meal_shape_diag.py。下一步：①按新度量重做判别实验（新预注册新带）；②查 revise 为何未撑开正例；③手稿按本文降级引用**）。**前班摘要保留如下**：1124+1125 = chain Stage13b 选择偏差干预确证独立带复现",
))

EDITS.append((
    "next_chain: **Stage13b 选择偏差干预确证两带确立（docs/1124/1125",
    "next_chain: **⚠ 前两轮结论已降级（docs/1126 更正，判 no_meal_artifact_no_positive_life）：Stage13/13b 的「干预确证/两带确立」**被高估**——160 个负主张生命**无一含正例**，疑为「从未吃到」的单例外推根主张，非学到区分；两带复现的是同一有缺陷度量。**「选择偏差是 1112 成因」现状态=未证明（非已证伪）**。下一步最高价值=① **按新度量重做判别实验**（新预注册新带：只统计既有正增益又有空点证据的生命；门 C1′ 要求正负活跃边并存或条件分裂而非单条跨零加宽；产物落 when/origin/support；对照采集顺序先真实后离策以排除首步空点顺序效应；新度量先冻结再独立带复现）；② **查 revise 为何未把正例撑开**（负主张生命空点占比仅 0.40–0.44 却无正主张，疑加宽/分裂候选被接受—回滚拒绝，可离线单命追踪 journal）；③ 手稿按 1126 降级引用（另写新版不改旧版）；④ 真实探索代价测量（1114 方向 D，须新预注册）。**纪律**：优先机制研究论文顺带；对自家正结果保持怀疑，度量缺陷须先修再复现。仍待 owner：决策层方向 D/E/F（1114）、符号集成（1115，src）、replay 漂移（1107，src）、主线采纳（K_B=1/v0.15）、捕获率追查、门禁 4 红处置。**前情：**Stage13b 选择偏差干预确证两带确立（docs/1124/1125",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (last_run / docs_cursor / next_chain); band_chain untouched (zero new band)")