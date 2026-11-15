"""One-shot bounded state patch for docs/1136 round (auto-state-agi.md).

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
    "running: docs/1135 Stage19b 极性中立单变量独立带复现（chain，band_chain 2226100，2026-11-13 23:4x 开跑，workers≤4 内存13.16GB，BelowNormal，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续45（chain，docs/1133–1134：**Stage19 极性中立判据 + 作用域固定 per-life 的单变量实验**",
    "last_run: 2026-11-13 下午班续46（chain，docs/1135–1136：**Stage19b 独立带复现**（预注册先落盘后执行；机制**机械复制 + AST 函数体比对验证冻结**，仅 main 的引用/判词名不同），band 2226100 stride600 3 相位，两族各 20 学习命×2 臂=80 命+留出10/族+自检/C0/零漂移，判 `stage19b_replicated_source_immaterial` 全门过——**weak 两臂均 32/33=97.0% CI[90.9,100]**，配对 **Δ=0.0pp CI[0,0]**，分族 Δ 亦全 0（sparse_8 16 配对、short6 17 配对）⇒**验证来源无实质影响两带确立（硬规则3）**（首带 Δ−3.1pp、独立带 Δ0.0 均非实质）；**strong self 31/33=93.9%、holdout 25/33=75.8%**（首带 78.1%/65.6%）⇒强形式两带均大量存在。门：C-device（validation49/revise9，自检命较短如实记）、C-leak 交集0、C0 非侵入、零漂移含 edges 逐位。**1131 乐观偏差假说经两带单变量检验均不支持**。**代价**：strong 臂间差两带方向一致（12.5pp/18.2pp）但**均未做 CI 检验**不得声称下降；留出样本共享致 CI 可能偏窄（独立带两臂 CI 全同、Δ CI[0,0] 须谨慎）；克隆只在仿真免费；不判存活；跨装置未测。**1129 的 76.8% 与 1131 的 12.9% 仍禁引**。**资源**：内存13.16GB≥8GB⇒workers≤4、单进程 BelowNormal（PID137088）、未碰其他进程；**防重叠**：开工核实上轮门禁仍在跑（PID121720+pytest127728）⇒未重复发起。产物 results/stage19b_polarity_neutral_2226100_20261113.json、脚本 stage19b_polarity_replicate.py+工具 _mk_stage19b.py；src/装置一字未改；耗时 126.82s）。**前班摘要保留如下**：docs/1133–1134：**Stage19 极性中立判据 + 作用域固定 per-life 的单变量实验**",
))

EDITS.append((
    "docs_cursor: 1134（**1133+1134 = chain Stage19 极性中立判据+作用域固定 per-life 单变量实验",
    "docs_cursor: 1136（**1135+1136 = chain Stage19b 极性中立单变量设计独立带复现（预注册先落盘后执行；**机制机械复制+AST 函数体比对验证冻结**：函数集合全同，唯一差异函数 main 且差异全为预注册引用/判词名/产物标签，classify/boot_rate/boot_delta/run_life 逐字一致；scripts 层 src 装置字节不动，band 2226100 stride600 3 相位，两族各 20 学习命×2 臂=80 命+留出10/族+自检2+C0抽查10+零漂移10）判 `stage19b_replicated_source_immaterial` 全门过。**读数**：weak **两臂均 32/33=97.0% CI[90.9%,100%]**；配对 **Δ=0.0pp CI[0,0]**；分族 sparse_8 Δ0.0（16 配对）、sparse_short6 Δ0.0（17 配对）CI 均[0,0]。**strong self 31/33=93.9%、holdout 25/33=75.8%**。**门**：C-device（validation_len49、revise_entries9；自检命较短致读数偏小，如实记，门仍过）、C-leak（anchor 交集0）、C0 非侵入5命、C2 两臂 eligible 各33、G 零漂移（含 edges 逐位）全过。**跨带对照（硬规则3 两带确立）**：weak 首带 2220100 self96.9%/holdout100% Δ−3.1pp CI[−9.4,0] 非实质 vs 独立带 2226100 self97.0%/holdout97.0% Δ0.0 CI[0,0] 非实质⇒**验证来源（同命自验证 vs 跨命留出）无实质影响两带确立**；**弱判别两带稳健**（两带两臂均≥96.9%，CI 下界>0）⇒链确实产生条件性区分，此结论现有两带支撑；strong 首带78.1%/65.6% vs 独立带93.9%/75.8%⇒**强形式两带均大量存在**，1132「strong=0」印象已限定为 per-family 累积链作用域。**1131「同命自验证乐观偏差撑起 76.8%」假说经两带单变量检验均不支持**（其 12.9% 原读数已由 1132 判为判据极性假象）。**代价与边界**：①**strong 臂间差两带方向一致（self>holdout，12.5pp/18.2pp）但均未做 CI 差异检验**⇒**不得声称「留出使强形式下降」**，这是最明确的后续靶点；②留出 transition 采集一次复用到各 per-life learner⇒命间相关高、**CI 可能偏窄**（独立带两臂 CI 完全相同、Δ CI[0,0] 的「精确相等」须谨慎解读）；③C-device 自检读数偏小（49/9 vs 首带547/117）系自检命较短；④克隆探测只在仿真免费非真实具身解药；⑤不判存活、跨装置泛化未测；⑥**1129 的 76.8% 与 1131 的 12.9% 仍不可引用**，当前可引用=首带+本轮 per-life+极性中立读数。**资源纪律**：FreePhysicalMemory 13.16GB≥8GB⇒workers≤4，单进程顺序 BelowNormal（PID137088），未结束/修改其他应用进程。**防重叠**：开工核实上轮门禁仍在运行（PID121720 run_all_gates+127728 pytest，输出未落盘）⇒**本轮不重复发起门禁**，待其完成后读取。**带号纪律**：候选段 2222100–2223899 被 rho1021 占用（2223415）、2224100–2225899 被 causal_scm_ladder3 占用（2225000），均避开，改用 2226100。下一步：①**strong 臂间差异检验**（两带方向一致，最明确靶点；新预注册配对 bootstrap CI+比例阈+分族）；②留出样本独立化消 CI 偏窄（按内存排期）；③修复接线重跑 1112 最小闭环；④手稿按两带读数另写新版（注明判据/作用域/两带/strong 未检验）。产物 results/stage19b_polarity_neutral_2226100_20261113.json、脚本 stage19b_polarity_replicate.py、工具 _mk_stage19b.py**）。**前班摘要保留如下**：1133+1134 = chain Stage19 极性中立判据+作用域固定 per-life 单变量实验",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用",
    "；**2226100–2227899（docs/1135/1136 Stage19b 极性中立单变量独立带复现 band 2226100 stride600 3 相位，2026-11-13，两族各 20 学习命×2 臂=80 命+留出10/族，results/stage19b_polarity_neutral_2226100_20261113.json；开轮前 Python 精确核验 non-hash=0；**⚠ 2222100–2223899 被 rho1021 占用（2223415）、2224100–2225899 被 causal_scm_ladder3 占用（2225000），均已避开**）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用",
))

EDITS.append((
    "next_chain: **Stage19 单变量实验完成（docs/1133/1134",
    "next_chain: **Stage19b 两带确立（docs/1135/1136，判 `stage19b_replicated_source_immaterial` 全门过）：**验证来源无实质影响两带确立**（weak 首带Δ−3.1pp、独立带Δ0.0，两臂率均≥96.9% CI 下界>0）；**弱判别稳健有两带支撑**；strong 两带均大量存在（78.1%/65.6% → 93.9%/75.8%）。1131 乐观偏差假说两带检验均不支持。**当前可引用读数=首带1134+本轮1136（per-life+极性中立判据）**；1129 的76.8%与1131 的12.9%仍禁引。下一步最高价值=① **strong 臂间差异检验**（两带方向一致 self>holdout：12.5pp/18.2pp，**但均未检验**，是最明确靶点；新预注册：对 strong 做配对 bootstrap CI+15pp 比例阈+分族，机制其余冻结）；② **留出样本独立化**（每学习命独立采集留出，消 arm H CI 偏窄隐患；算力代价按内存纪律排期）；③ 修复接线上重跑 1112 最小闭环（判链反馈增量）；④ 手稿按两带读数另写新版（注明判据/作用域/两带/strong 未检验）。**资源纪律（owner 2026-11-13）**：workers≤4 硬上限；开跑前查 FreePhysicalMemory，≥8GB 用4、5–8GB 降2、**<5GB 不发起新实验**；BelowNormal；**绝不结束或修改其他应用进程**。**纪律**：先预注册再执行；C-device+C-leak 门必备；判据须极性中立含比例阈与 CI；一次只改一个变量；复现须**机制冻结并验证**（本轮用 AST 函数体比对）；带号先核（本轮两候选段被占用已避开）；防重叠先查门禁进程不重复发起。仍待 owner：决策层方向 D/E/F、符号集成（1115，src）、replay 漂移（1107，src）、主线采纳（K_B=1/v0.15）、捕获率追查、门禁4红处置。**前情：**Stage19 单变量实验完成（docs/1133/1134",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")