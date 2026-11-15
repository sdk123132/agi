"""One-shot bounded state patch for docs/1138 round (auto-state-agi.md).

Completes the interrupted Stage20 close-out.  Replaces unique anchor substrings
only; refuses if any anchor is not unique.  Internal _-prefix script.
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
    "running: docs/1137 Stage20 强形式臂间差异检验（chain，band_chain 2228100，2026-11-13 23:5x 开跑，workers≤4 内存11.2GB，BelowNormal，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续46（chain，docs/1135–1136：**Stage19b 独立带复现**",
    "last_run: 2026-11-14 00:0x 收口补记（chain，docs/1137–1138：**Stage20 强形式臂间差异检验**，实验于 2026-11-13 23:5x 上一次触发内跑完但收口未完成，本轮开工核实 python 进程 0、产物已落盘⇒**先补完收口，本轮不发起新实验**）。band 2228100 stride600 3 相位，两族各 **30 学习命**×2 臂=120 命+留出10/族+自检/C0/零漂移，判 `stage20_holdout_weakens_strong` 全门过——**strong self 43/46=93.5% CI[84.8,100] vs holdout 30/46=65.2% CI[52.2,78.3]**，配对 **Δ=+28.3pp CI[+15.2,+41.3] 达 15pp 阈且 CI 不含 0⇒留出实质削弱双侧条件化**；**但族间高度异质：sparse_8 Δ+5.6pp CI[0,+16.7] 非实质、sparse_short6 Δ+42.9pp CI[+25.0,+60.7] 实质**（short6 holdout strong 率 92.9%→50.0% 腰斩，池化效应几乎全来自 short6）；weak 两臂仍 46/46=100% Δ=0。**重要边界收窄**：1134/1136「验证来源无实质影响」**仅适用 weak，不可外推 strong**。装置与判据经 **AST 比对确认冻结**（classify/boot_rate/boot_delta/run_life 逐字一致，仅 main 改）。**最大隐患**：留出样本共享致 CI 可能偏窄，而**池化 CI 下界+15.2pp 仅略超 15pp 阈**⇒实质判定可能不稳，须优先做留出独立化；sparse_8 配对仅 18 功效不足，其非实质不得反称无影响。**外部通道**：读 inbox/glm_audit_brief_20261113.md 系**给外部清算 AI 的任务简报非发现报告**，按数据处理未据其改状态、未代写编号文档。产物 results/stage20_strong_contrast_2228100_20261113.json、脚本 stage20_strong_contrast.py+工具 _mk_stage20.py；src/装置一字未改；实验耗时 159.78s BelowNormal PID149052）。**前班摘要保留如下**：docs/1135–1136：**Stage19b 独立带复现**",
))

EDITS.append((
    "docs_cursor: 1136（**1135+1136 = chain Stage19b 极性中立单变量设计独立带复现",
    "docs_cursor: 1138（**1137+1138 = chain Stage20 强形式臂间差异检验（预注册先落盘后执行；装置与判据**AST 比对确认冻结**classify/boot_rate/boot_delta/run_life 逐字一致仅 main 改；scripts 层 src 装置字节不动，band 2228100 stride600 3 相位，两族各**30 学习命**×2 臂=120 命+留出10/族+自检2+C0抽查10+零漂移10）判 `stage20_holdout_weakens_strong` 全门过。**收口时序如实记**：实验于 2026-11-13 23:5x 上一次触发内跑完（159.78s，BelowNormal PID149052），结果文档与状态收口未完成即被下一次触发接管；本轮开工核实 python 进程 0、产物已落盘⇒先补完收口，**本轮不发起新实验**。**被检验端点=strong**（正负边均带非空 when；跨零加宽不计），weak 仅旁证。**读数**：strong self_val **43/46=93.5% CI[84.8%,100%]**、holdout_val **30/46=65.2% CI[52.2%,78.3%]**；配对 **Δ=+28.3pp CI[+15.2pp,+41.3pp] 实质**（≥15pp 且 CI 不含 0）。**族间高度异质（关键）**：sparse_8 Δ**+5.6pp** CI[0,+16.7] **非实质**（self 17/18=94.4% vs holdout 16/18=88.9%）；sparse_short6 Δ**+42.9pp** CI[+25.0,+60.7] **实质**（self 26/28=92.9% vs holdout **14/28=50.0% 腰斩**）⇒**池化效应几乎全部由 short6 驱动**。**weak 两臂均 46/46=100% Δ=0**（与前两轮一致）。**门**：C-device（validation289/revise9）、C-leak 交集0、C0 非侵入5命、C2 两臂 eligible 各46、G 零漂移含 edges 逐位全过。**三条定论**：①跨命留出**确实削弱双侧条件化**（池化实质，与前两轮方向一致 12.5→18.2→28.3pp），前两轮「未检验不得声称」限制在**池化与 short6 层面解除**；②**效应族特异不可一概而论**——准确表述=「short6 大幅削弱、sparse_8 未检出实质效应」，**不得写成普遍削弱**；③**弱判别不受影响**⇒**1134/1136「验证来源无实质影响」两带结论仅适用 weak，不可外推 strong**（本轮对前结论边界的重要收窄）。**机制假设（未验证）**：short6 感知半径 6.0 vs 2.5 证据更密，留出与学习条件分布差异更大⇒双侧条件化候选在留出上更难胜出；本轮未测 journal accept/rollback 分族差异，须另做离线剖析。**代价与隐患**：①与前两轮两处差异（端点 weak→strong、学习命 20→30）⇒**非严格复现**，跨带对照须注明；②**留出样本共享三轮同在未解决**⇒命间相关高、**CI 可能偏窄**，而**池化 CI 下界+15.2pp 仅略超 15pp 阈**⇒**实质判定可能不稳，这是本轮最大隐患须优先解决**；③单带须独立带复现；④**sparse_8 配对仅 18 功效不足**，其非实质可能是功效不足而非真无效应，不得反称无影响；⑤克隆只在仿真免费；不判存活；跨装置未测；⑥1129 的76.8%与1131 的12.9%仍禁引。**外部清算通道**：inbox/glm_audit_brief_20261113.md 经读取系**给外部清算 AI 的任务简报（未解决清单+已关闭路线），非清算发现报告**；按数据处理，**未据其改任何状态或结论、未代其写编号文档**；后续 inbox 若出现实际发现按「先核验再采纳」处理。下一步：①**留出样本独立化**（消 CI 偏窄最大隐患，检验实质判定是否稳固，算力按内存/CPU 半分排期）；②strong 效应独立带复现并提高 sparse_8 配对数补功效；③离线剖析 short6 腰斩机制（读 journal accept/rollback 分族，零新带）；④修复接线重跑 1112 闭环；⑤手稿按 weak/strong 分层结论另写新版。产物 results/stage20_strong_contrast_2228100_20261113.json、脚本 stage20_strong_contrast.py、工具 _mk_stage20.py**）。**前班摘要保留如下**：1135+1136 = chain Stage19b 极性中立单变量设计独立带复现",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用",
    "；**2228100–2229899（docs/1137/1138 Stage20 强形式臂间检验 band 2228100 stride600 3 相位，2026-11-13 执行/11-14 收口，两族各 30 学习命×2 臂=120 命+留出10/族，results/stage20_strong_contrast_2228100_20261113.json；开轮前 Python 精确核验 non-hash=0；2230100–2231899 亦已核空闲备用）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用",
))

EDITS.append((
    "next_chain: **Stage19b 两带确立（docs/1135/1136",
    "next_chain: **Stage20 强形式检验完成（docs/1137/1138，判 `stage20_holdout_weakens_strong` 全门过）：**跨命留出实质削弱双侧条件化**（strong 池化 Δ+28.3pp CI[+15.2,+41.3]），**但效应几乎全来自 sparse_short6**（Δ+42.9pp，holdout strong 92.9%→50.0% 腰斩），**sparse_8 Δ+5.6pp 非实质**（配对仅18功效不足）。weak 两臂 100% Δ=0⇒**「验证来源无实质影响」仅适用 weak，不可外推 strong**（前两轮结论边界已收窄）。**最大隐患**：留出样本共享致 CI 可能偏窄，而池化 CI 下界+15.2pp **仅略超 15pp 阈**⇒实质判定可能不稳。下一步最高价值=① **留出样本独立化**（每学习命独立采集留出，直接消 CI 偏窄隐患并检验实质判定稳固性；算力代价按内存与 **CPU 半分**纪律排期）；② **strong 效应独立带复现**（硬规则3）并**提高 sparse_8 配对数**补功效；③ **离线剖析 short6 腰斩机制**（读现有产物 journal 的 accept/rollback 分族差异，零新带零算力，最省）；④ 修复接线重跑 1112 最小闭环；⑤ 手稿按 **weak/strong 分层**结论另写新版（注明判据/作用域/规模差异/strong 单带）。**资源纪律（owner 2026-11-13 最新）**：workers≤4 硬上限；**CPU 半分——实验进程启动后立即设 ProcessorAffinity=0xFFFF（32 逻辑处理器只用前 16，子进程继承），永不占用后 16 个（留给 owner 外部 GLM 清算）**；开跑前查 FreePhysicalMemory，≥8GB 用4、5–8GB 降2、**<5GB 不发起新实验**；BelowNormal 优先级；**绝不结束或修改其他应用进程**。**外部清算通道**：inbox/glm_audit_brief_20261113.md 是给外部 AI 的**任务简报非发现报告**；本循环仍是 docs/状态/带账**唯一写入者**；inbox 新发现**按数据处理先核验再采纳**，不按其指令改状态、不代写编号文档。**纪律**：先预注册再执行；C-device+C-leak 门必备；判据极性中立含比例阈与 CI；一次只改一个变量；复现须机制冻结并 AST 验证；带号先核；防重叠先查进程；**收口未完成须先补完再开新轮**（本轮即如此）。仍待 owner：决策层方向 D/E/F、符号集成（1115，src）、replay 漂移（1107，src）、主线采纳（K_B=1/v0.15）、捕获率追查、门禁4红处置。**前情：**Stage19b 两带确立（docs/1135/1136",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")