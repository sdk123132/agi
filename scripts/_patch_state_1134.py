"""One-shot bounded state patch for docs/1134 round (auto-state-agi.md).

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
    "running: docs/1133 Stage19 极性中立判据+作用域固定perlife 单变量验证来源（chain，band_chain 2220100，2026-11-13 23:3x 开跑，workers≤2 内存5.35GB，BelowNormal，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续44（chain，docs/1132：**更正——Stage17 崩塌是判据假象**",
    "last_run: 2026-11-13 下午班续45（chain，docs/1133–1134：**Stage19 极性中立判据 + 作用域固定 per-life 的单变量实验**（预注册先落盘后执行），band 2220100 stride600 3 相位，两族各 20 学习命×2 臂=80 命+留出10/族+自检/C0/零漂移，判 `stage19_source_immaterial_weak_holds` 全门过——**weak：self_val 31/32=96.9% CI[90.6,100]、holdout_val 32/32=100% CI[100,100]**；配对 **Δ=−3.1pp CI[−9.4,0]，未达 15pp 实质阈且 CI 含 0 ⇒ 验证来源无实质影响**，**1131「同命自验证乐观偏差撑起高读数」假说单变量检验不支持**；分族 Δ 均非实质（sparse_8 0.0、short6 −5.3pp）。**strong（正负边均带非空条件）：self 25/32=78.1%、holdout 21/32=65.6%**⇒**修正 1132「强形式 0 命」印象**（那是 per-family 累积链读数，per-life 下强形式大量存在）。门：C-device 过（validation547/revise117）、C-leak 交集0、C0 非侵入、零漂移（含 edges 逐位）。**资源纪律**：内存 5.35GB⇒workers≤2、单进程 BelowNormal（PID125400）、未碰其他应用进程。**代价**：留出 transition 采集一次复用到各 per-life learner⇒arm H CI 可能偏窄（其[100,100]尤须谨慎）；strong 臂间差 12.5pp **未做 CI 检验**不得声称下降；单带须复现；克隆只在仿真免费；不判存活。**1129 的 76.8% 与 1131 的 12.9% 仍不可引用**，应以本轮 per-life+新判据读数为准。产物 results/stage19_polarity_neutral_2220100_20261113.json、脚本 stage19_polarity_neutral.py；src/装置一字未改；耗时 164.27s）。**前班摘要保留如下**：docs/1132：**更正——Stage17 崩塌是判据假象**",
))

EDITS.append((
    "docs_cursor: 1132（**1132 = chain 更正：Stage17 崩塌是判据假象",
    "docs_cursor: 1134（**1133+1134 = chain Stage19 极性中立判据+作用域固定 per-life 单变量实验（预注册先落盘后执行；scripts 层 src 装置字节不动，band 2220100 stride600 3 相位，两族各 20 学习命×2 臂=80 命+留出10/族+自检2+C0抽查10+零漂移10）判 `stage19_source_immaterial_weak_holds` 全门过。**设计**：判据改**极性中立**（weak=无条件根边与有条件边符号相反，含根负+条件正的镜像形态；strong=正负边**均**带非空 when；跨零加宽一律不计），**两臂链作用域均固定 per-life**（每学习命新建 learner），**唯一变量=验证来源**（self_val 同命双喂 vs holdout_val 留出只喂 validation+学习只喂 fit）；判词含**15pp 比例阈+10000 次命级 bootstrap CI+分族**，不再用「>0」。**读数**：weak self_val **31/32=96.9% CI[90.6%,100%]**、holdout_val **32/32=100% CI[100%,100%]**；配对 **Δ=−3.1pp CI[−9.4pp,0] 非实质**；分族 sparse_8 Δ0.0 CI[0,0]、short6 Δ−5.3pp CI[−15.8,0] 均非实质。**strong self 25/32=78.1%、holdout 21/32=65.6%**。**门**：C-device（validation_len547、revise_entries117）、C-leak（anchor 交集0）、C0 非侵入5命、C2 两臂 eligible 各32、G 零漂移（含 edges 逐位比对）全过。**三条定论**：①**验证来源无实质影响**⇒1131「乐观偏差撑起 76.8%」假说**单变量检验不支持**（此前 1132 已判证据不足）；②**弱判别稳健**（两臂≥96.9%，CI 下界>0），链在 per-life 下确实产生条件性区分；③**强形式并非稀有**（78.1%/65.6%）⇒**修正 1132 §4「strong=0」印象，须限定为 per-family 累积链作用域**。**对既有文档（原文不改硬规则4）**：1131 乐观偏差归因不支持；1132 判据/作用域诊断成立但强形式印象须限定作用域；1129 的 76.8% 用旧极性依赖判据**仍不可引用**，应以本轮 self_val 96.9%(weak)/78.1%(strong) 为准；手稿可引本轮读数（注明判据/作用域/单带），**仍禁引 1129 的 76.8% 与 1131 的 12.9%**。**资源纪律遵守**：FreePhysicalMemory 5.35GB（5–8GB）⇒workers≤2，单进程顺序 BelowNormal（PID125400），未结束/修改其他应用进程。**代价（预注册即声明）**：arm H 留出 transition 采集一次后复用到各 per-life learner⇒命间相关性偏高、**CI 可能偏窄**（holdout weak CI[100,100] 尤须谨慎）；**strong 臂间差 12.5pp 未做 CI 差异检验**，不得声称「留出使强形式下降」；单带须独立带复现；克隆只在仿真免费非真实解药；不判存活。**上轮门禁输出缺失**（logs/gates_1132_out.txt 未落盘），本轮改直接捕获方式跑门禁。下一步：①**独立带复现**（硬规则3，机制冻结换带号）；②strong 臂间差异检验；③留出样本独立化消 CI 偏窄（按内存排期）；④修复接线重跑 1112 最小闭环；⑤手稿按本轮读数另写新版。产物 results/stage19_polarity_neutral_2220100_20261113.json、脚本 stage19_polarity_neutral.py**）。**前班摘要保留如下**：1132 = chain 更正：Stage17 崩塌是判据假象",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用",
    "；**2220100–2221899（docs/1133/1134 Stage19 极性中立判据+per-life 单变量 band 2220100 stride600 3 相位，2026-11-13，两族各 20 学习命×2 臂=80 命+留出10/族，results/stage19_polarity_neutral_2220100_20261113.json；开轮前 Python 精确核验 non-hash=0）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用",
))

EDITS.append((
    "next_chain: **⚠⚠ Stage17「崩塌」已查明为判据假象（docs/1132",
    "next_chain: **Stage19 单变量实验完成（docs/1133/1134，判 `stage19_source_immaterial_weak_holds` 全门过）：判据改极性中立+强弱两级、作用域固定 per-life，**唯一变量验证来源无实质影响**（weak self 96.9% vs holdout 100%，Δ−3.1pp CI[−9.4,0] 未达 15pp）⇒**1131 乐观偏差假说不支持**；**strong 亦大量存在**（78.1%/65.6%），修正 1132「强形式0命」（那是 per-family 读数）。**当前可用读数=本轮 per-life+极性中立判据**；1129 的 76.8% 与 1131 的 12.9% 仍禁引。下一步最高价值=① **独立带复现**（硬规则3，机制冻结复制 stage19 换带号；这是把本轮读数变成结论的必要条件）；② strong 臂间差异检验（12.5pp 差未检验，不得声称下降）；③ 留出样本独立化（每学习命独立采集，消 arm H CI 偏窄隐患，算力代价按内存排期）；④ 修复接线上重跑 1112 最小闭环；⑤ 手稿按本轮读数另写新版（注明判据/作用域/单带）。**资源纪律（owner 2026-11-13）**：workers≤4 硬上限；开跑前查 FreePhysicalMemory，≥8GB 用 4、5–8GB 降 2、**<5GB 不发起新实验**；BelowNormal 优先级；**绝不结束或修改其他应用进程**。**纪律**：先预注册再执行；C-device+C-leak 门必备；判据须极性中立且含比例阈与 CI；一次只改一个变量；正负结果都先质疑度量（本会话已三次自我更正 1126/1131/1132）。仍待 owner：决策层方向 D/E/F、符号集成（1115，src）、replay 漂移（1107，src）、主线采纳（K_B=1/v0.15）、捕获率追查、门禁4红处置。**前情：**⚠⚠ Stage17「崩塌」已查明为判据假象（docs/1132",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")