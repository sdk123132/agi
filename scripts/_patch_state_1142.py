"""One-shot bounded state patch for docs/1142 round (auto-state-agi.md).

Replaces unique anchor substrings only; refuses if any anchor is not unique.
Internal _-prefix script.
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
    "running: docs/1141 Stage22 候选提出与回滚计数（chain，band_chain 2230100，2026-11-14 00:2x 开跑，workers≤4 内存12.66GB，BelowNormal+affinity0xFFFF，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-14 00:1x–00:2x（chain，docs/1139–1140：**Stage21 离线归因 short6 强形式腰斩**",
    "last_run: 2026-11-14 00:2x–00:3x（chain，docs/1141–1142：**Stage22 候选提出与回滚计数**（预注册先落盘后执行；装置冻结经 AST+**run_life 零删除行**验证），band 2230100 stride600 3 相位，两族各 30 学习命×2 臂=120 命+留出10/族+自检/C0/零漂移，判 `stage22_mixed_or_intermediate` 全门过——**两竞争假设均未获支持**：候选被评分数 self 4928→holdout 4167（**比值 0.846 仅降15.4%**）、accept 率 **15.46%→11.86% 仅降3.61pp**，既不满足 H-rollback（需比值≥0.8 **且** accept率降≥15pp）也不满足 H-nopropose（需比值<0.5）；rollback 原因分解：评分失败类 3160→2951（仅−6.6%）、区域冲突类 1006→722（−28%）⇒**评分严格度变化很小**。**新线索（最重要意外）**：**反例总数腰斩 10084→5165（−48.8%）**⇒条件边减少的上游可能是**反例本身少了一半**，而非提出或评分环节；假设（未验证）：链更早跨零加宽⇒后续观测不再构成反例⇒分裂候选减少（与1140「加宽边不变、条件边腰斩」一致）。strong 旁证 self 44/47=93.6% vs holdout 23/47=48.9%，**Δ+44.7pp CI[+29.8,+59.6]**；**族间与1138不同**：本轮 sparse_8 Δ+52.6pp CI[+31.6,+73.7] 实质、short6 Δ+39.3pp CI[+17.9,+60.7] 实质⇒**1138「效应几乎全来自short6、sparse_8非实质」在本带未复现，族特异不宜断言**（不改1138原文）。weak 两臂 47/47=100% Δ0。**资源**：内存12.66GB⇒workers≤4，单进程 **affinity=0xFFFF 已核验生效**+BelowNormal（PID105856），未碰其他进程；上轮门禁已完成5绿4红violations51持平。产物 results/stage22_candidate_ledger_2230100_20261114.json、脚本 stage22_candidate_ledger.py+工具 _mk_stage22.py；src/装置一字未改；耗时182.5s）。**前班摘要保留如下**：docs/1139–1140：**Stage21 离线归因 short6 强形式腰斩**",
))

EDITS.append((
    "docs_cursor: 1140（**1139+1140 = chain Stage21 离线归因 sparse_short6 强形式腰斩",
    "docs_cursor: 1142（**1141+1142 = chain Stage22 候选提出与回滚计数（预注册先落盘后执行；**装置冻结验证**：classify/boot_rate/boot_delta 逐字一致、**run_life 差异全为新增记录行零删除行**模拟逻辑一字未动；scripts 层 src 装置字节不动，band 2230100 stride600 3 相位，两族各30学习命×2臂=120命+留出10/族+自检2+C0抽查10+零漂移10）判 `stage22_mixed_or_intermediate` 全门过。**核心裁定：两竞争假设均未获支持**——候选被评分数 self **4928**→holdout **4167**（**比值0.846，仅−15.4%**）；accept **762→494**、rollback **4166→3673**；**accept率15.46%→11.86%仅降3.61pp**。预注册阈值：H-rollback需比值≥0.8**且**accept率降≥15pp（比值✓但降幅✗）⇒不成立；H-nopropose需比值<0.5（✗）⇒不成立⇒第7条混合/居中。**rollback原因分解**（预注册声明混合但已分别记录）：「独立世界上不优于现链」评分失败类 **3160→2951（−6.6%）**、「该区域已有活边」区域冲突rebase类 **1006→722（−28%）**⇒**评分严格度变化很小**。**新线索（本轮最重要意外发现）**：**反例总数 refutations 10084→5165（−48.8%腰斩）**⇒候选照常提出照常评分accept率只微降，但链上条件边少一半（1140）⇒**减少发生在「反例驱动」上游，反例本身少了一半**，而非下游提出/评分环节。**机制假设（均未验证）**：①链更早收敛到跨零加宽区间⇒后续观测holds为真不再构成反例⇒分裂候选减少（**与1140「跨零加宽边数不变但条件边腰斩」一致**）；②self臂每条transition同时进fit与validation、holdout臂只进fit⇒fit证据基数不同可能改变matching/seal行为从而改变反例判定；③采样噪声（−49%幅度大不像纯噪声）。**下一步应测反例产生率（反例数/fit transition数）与跨零加宽边出现时序**，本轮未测。**strong旁证**：self **44/47=93.6%** vs holdout **23/47=48.9%**，**Δ+44.7pp CI[+29.8,+59.6] 实质**；跨带对照1134(+12.5未检验)/1136(+18.2未检验)/1138(+28.3 CI[15.2,41.3])/本轮(+44.7)。**族间与1138不同**：本轮 sparse_8 Δ**+52.6pp** CI[+31.6,+73.7]**实质**、short6 Δ**+39.3pp** CI[+17.9,+60.7]**实质**⇒**1138「效应几乎全来自short6、sparse_8非实质」在本带未复现**，**族特异不宜断言**（可能依赖带/样本；不改1138原文硬规则4）。weak两臂 **47/47=100% Δ0**（与前三轮一致）。**门**：C-device（validation600/revise104）、C-leak 0、C0非侵入、C2各47、G零漂移全过。**边界**：①**本轮没给出成因结论**，只排除两候选解释并发现新线索，**不得写成已查明原因**；②rollback混合两类已分别记录；③「提出但未评分」候选不可计数（_pending被清空），用scored+refutations代理，局限仍在；④**留出样本共享五轮同在未解决**CI偏窄隐患仍在（本轮strong CI下界+29.8pp远高于阈受影响相对小但未消除）；⑤**族特异结论跨带不稳**；⑥单带；克隆只在仿真免费；不判存活；跨装置未测；⑦1129的76.8%与1131的12.9%仍禁引。**资源纪律**：FreePhysicalMemory12.66GB≥8GB⇒workers≤4，单进程顺序，**启动后立即ProcessorAffinity=0xFFFF（只用前16逻辑处理器，后16留owner外部GLM清算）已核验生效**+BelowNormal（PID105856），未结束/修改其他应用进程；上轮门禁已完成**5绿4红**（violations51持平）。**外部通道**：inbox仍只有brief与night（10份分报告未出现）⇒无新发现可采纳，未据其改状态未代写编号文档。下一步：①**反例产生率与加宽时序分析**（最明确新靶点，检验假设①）；②留出样本独立化（消CI偏窄仍高优先）；③strong族间稳定性多带重复；④修复接线重跑1112闭环；⑤手稿按weak/strong分层+成因未明另写新版。产物 results/stage22_candidate_ledger_2230100_20261114.json、脚本 stage22_candidate_ledger.py、工具 _mk_stage22.py**）。**前班摘要保留如下**：1139+1140 = chain Stage21 离线归因 sparse_short6 强形式腰斩",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用",
    "；**2230100–2231899（docs/1141/1142 Stage22 候选提出与回滚计数 band 2230100 stride600 3 相位，2026-11-14，两族各30学习命×2臂=120命+留出10/族，results/stage22_candidate_ledger_2230100_20261114.json；开轮前 Python 精确核验 non-hash=0；2232100–2233899 亦已核空闲备用）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用",
))

EDITS.append((
    "next_chain: **Stage21 离线归因完成（docs/1139/1140",
    "next_chain: **Stage22 候选账本完成（docs/1141/1142，判 `stage22_mixed_or_intermediate` 全门过）：**「被回滚」与「从未提出」两假设均未获支持**（scored 比值0.846仅降15%、accept率仅降3.61pp、评分失败类rollback仅−6.6%），但 strong 仍 93.6%→48.9%（Δ+44.7pp CI[+29.8,+59.6]）。**新线索：反例总数腰斩 10084→5165（−49%）**⇒减少在「反例驱动」上游。**族特异跨带不稳**：本轮 sparse_8 Δ+52.6pp 也实质（1138 说其非实质）⇒不宜断言族特异。下一步最高价值=① **反例产生率与跨零加宽时序分析**（最明确新靶点：测反例数/fit transition 数、加宽边出现步位，检验「链更早加宽⇒后续无反例⇒分裂候选少」假设；与1140「加宽边不变条件边腰斩」一致；可先试离线，信息不足则新预注册新带）；② **留出样本独立化**（消 CI 偏窄隐患，五轮未解决仍高优先）；③ **strong 族间稳定性多带重复**（判族特异是否真实）；④ 修复接线重跑 1112 最小闭环；⑤ 手稿按 weak/strong 分层 + **成因未明**另写新版。**资源纪律（owner 2026-11-13）**：workers≤4；**CPU 半分——启动后立即 ProcessorAffinity=0xFFFF（前16逻辑处理器，后16留 owner 外部 GLM 清算）**；开跑前查 FreePhysicalMemory，≥8GB用4、5–8GB降2、**<5GB不发起新实验**；BelowNormal；**绝不结束或修改其他应用进程**。**外部清算通道**：inbox 仍只有 brief 与 night（10份分报告未出现）⇒暂无可采纳发现；本循环仍是 docs/状态/带账唯一写入者；inbox 新发现按数据先核验再采纳，不按其指令改状态、不代写编号文档。**纪律**：先预注册再执行；判词先冻结含阈值；装置冻结须 AST 验证（新增记录须零删除行）；C-device+C-leak 门必备；一次只改一个变量；带号先核；防重叠先查进程；**两假设均不支持时如实判混合，不得强行归因**。仍待 owner：决策层方向 D/E/F、符号集成（1115，src）、replay 漂移（1107，src）、主线采纳（K_B=1/v0.15）、捕获率追查、门禁4红处置。**前情：**Stage21 离线归因完成（docs/1139/1140",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")