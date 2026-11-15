"""One-shot bounded state patch for docs/1131 round (auto-state-agi.md).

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
    "running: docs/1130 Stage17 跨命留出判别 去同命自验证乐观偏差（chain，band_chain 2218100，2026-11-13 23:1x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续42（chain，docs/1128–1129：**Stage16 修复接线后的判别实验**",
    "last_run: 2026-11-13 下午班续43（chain，docs/1130–1131：**Stage17 跨命留出判别**（预注册先落盘后执行），band 2218100 stride600 3 相位，每族 20 学习命+10 留出命共 60 命+自检/C0/零漂移，判 `stage17_holdout_conditional_split_observed` 全门过——**但读数强不利**：跨命留出下 eligible 31/40 中条件分裂仅 **4 命=12.9%**（sparse_8 4/12=33.3%、**sparse_short6 0/19=0%**），对照 Stage16 同命自验证 **53/69=76.8%** ⇒ **下降约 64pp，1129 高读数主要由同分布评分的乐观偏差撑起**；31/31 eligible 都有正负边并存但 27 命负边为无条件根主张或跨零加宽（按判据不算判别，判据有效）；回滚压倒接受（sparse_8 accept19/roll428、short6 accept15/roll302）。门：C-device 过（validation600/revise13）、**C-leak 留出与学习 anchor 交集 0**、C0 非侵入过、零漂移过。**1129 定论①「链有判别能力」须降级**为「同分布评分下可出现条件分裂」，其 76.8% 不得作能力证据（原文不改硬规则4）。**自批判词过宽**：C1′ 设「>0」使 4/31 也判「观察到」，下轮须改比例阈+CI 下界+分族。脚本首跑因致死后仍对克隆觅食抛 cannot step a dead agent，加存活判断后重跑（只跳过末步探针，C0 过）。产物 results/stage17_holdout_discrimination_2218100_20261113.json、脚本 stage17_holdout_discrimination.py；src/装置一字未改；耗时 89.59s）。**前班摘要保留如下**：docs/1128–1129：**Stage16 修复接线后的判别实验**",
))

EDITS.append((
    "docs_cursor: 1129（**1128+1129 = chain Stage16 修复接线后的判别实验",
    "docs_cursor: 1131（**1130+1131 = chain Stage17 跨命留出判别（预注册先落盘后执行；scripts 层 src 装置字节不动，band 2218100 stride600 3 相位，每族 20 学习命+10 留出命=60 命+自检2+C0抽查20+零漂移20）判 `stage17_holdout_conditional_split_observed` 全门过，**但读数为强不利信号**。**接线**：留出命（seed100–109）只喂 observe_validation，学习命（seed0–19）只喂 observe_fit，种子不相交，候选在留出命上评分（去掉 1129 同命自验证的乐观偏差）。**门**：C-device 过（validation_len600、revise_entries13、accept2/rollback11）；**C-leak 过（留出与学习 anchor 交集 0）**；C0 非侵入过（5 命 probe vs no-probe 轨迹全等）；C2 eligible 31/40；G 零漂移过。**主读数（不利）**：条件分裂 **4/31=12.9%**；分族 **sparse_8 4/12=33.3%、sparse_short6 0/19=0.0%**；split_neg 合计 4、跨零加宽 55；**31/31 eligible 均有正负边并存但 27 命负边为无条件根主张或跨零加宽**（按 1128 判据不算判别⇒判据有效挡住了伪判别）；journal 回滚压倒接受（sparse_8 accept19/rollback428、short6 accept15/rollback302）。**跨接线对照：Stage16 同命自验证 53/69=76.8% → Stage17 跨命留出 4/31=12.9%，下降约 64pp（约 6 倍）**⇒**1129 的 76.8% 主要由「候选在其归纳来源同分布上评分」的乐观偏差撑起**。**修正（原文不改硬规则4）**：1129 §3 定论①「链有判别能力」**过强须降级**为「同命自验证下可出现条件分裂；跨命留出仅 12.9%、short6 归零」，其 76.8% **不得作为能力证据引用**；1127 真因诊断不受影响；不得因本轮反推「链能判别故 1112 惰性另有原因」——留出下判别本就很弱；手稿 C4 成因仍开放且禁引 1129 的 76.8%。**自批判词设计缺陷**：C1′ 设为「条件分裂命数>0」，4/31 也判「观察到」，统计上过宽（偶发非零≠能力），**下轮须改比例阈+bootstrap CI 下界+分族判定**，避免一族归零被另族掩盖；本轮照冻结判词执行不改。**代价**：留出仅 10 命/族评分噪声大可能低估，但也不得反称 12.9% 其实很高；单带须复现；克隆只在仿真免费非真实解药；不判存活。**脚本缺陷如实记**：首跑因真实动作致死后仍对克隆执行觅食抛 RuntimeError cannot step a dead agent，已加 obs.alive 判断后重跑（仅跳过末步探针，不影响轨迹）。下一步：①收紧判词+扩大留出（30 命/族）重做；②独立带复现；③剖析 short6 归零；④修复接线上重跑 1112 最小闭环。产物 results/stage17_holdout_discrimination_2218100_20261113.json、脚本 stage17_holdout_discrimination.py**）。**前班摘要保留如下**：1128+1129 = chain Stage16 修复接线后的判别实验",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用",
    "；**2218100–2219899（docs/1130/1131 Stage17 跨命留出判别 band 2218100 stride600 3 相位，2026-11-13，每族 20 学习命+10 留出命=60 命，results/stage17_holdout_discrimination_2218100_20261113.json；开轮前 Python 精确核验 non-hash=0）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用",
))

EDITS.append((
    "next_chain: **Stage16 修复接线后判别成立（docs/1128/1129",
    "next_chain: **⚠ Stage17 跨命留出后判别大幅退化（docs/1130/1131）：条件分裂 **76.8%（同命自验证）→ 12.9%（跨命留出）**，**sparse_short6 归零 0/19**；**1129「链有判别能力」定论已降级**，其 76.8% 不得作能力证据。C-leak/C-device/C0/零漂移均过，判据有效挡住 27 命伪判别（无条件根主张/跨零加宽）。**自批：C1′「>0」判词过宽**，4/31 也判「观察到」。下一步最高价值=① **收紧判词后重做**（C1′ 改为 eligible 中判别**比例阈 + bootstrap CI 下界>0 + 分族判定**，避免一族归零被掩盖；**留出扩到 30 命/族**降评分噪声；新预注册新带）；② 独立带复现（硬规则3）；③ **剖析 sparse_short6 归零**（该族证据结构是否使条件分裂无法在留出上胜出，可离线读现有产物 edges/journal）；④ 修复接线上重跑 1112 最小闭环；⑤ 手稿整体重审（C4 成因开放，**禁引 1129 的 76.8%**）。**纪律**：先预注册再执行；C-device 自检门+C-leak 泄漏门须写进每份链实验预注册；判词须含比例阈与 CI 不可只设「>0」；对自家正结果持续质疑（本会话已两次自我更正：1126 度量缺陷、1131 乐观偏差）。仍待 owner：决策层方向 D/E/F、符号集成（1115，src）、replay 漂移（1107，src）、主线采纳（K_B=1/v0.15）、捕获率追查、门禁4红处置。**前情：**Stage16 修复接线后判别成立（docs/1128/1129",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")