"""One-shot bounded state patch for docs/1129 round (auto-state-agi.md).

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
    "running: docs/1128 Stage16 修复接线判别实验 装置自检门+条件分裂判据（chain，band_chain 2216100，2026-11-13 23:0x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续41（chain，docs/1127：**修订循环惰性判决性确证**",
    "last_run: 2026-11-13 下午班续42（chain，docs/1128–1129：**Stage16 修复接线后的判别实验**（预注册先落盘后执行，纠正 1127 偏差），band 2216100 stride600 3 相位，两族各 40 种子×2 臂=160 命+自检1+零漂移10，判 `stage16_conditional_split_observed` 全门过——**C-device 自检门通过**（validation_len=600、revise_entries=90、accept13/rollback77，装置级修复=fit+validation 双喂）；C0 两臂轨迹 80 对逐位全等；**eligible 69/80**（既有正增益又有空点证据），其中**53 命 76.8% 同时有正区间边与 when 非空的负区间边=条件分裂**（split_neg 141 条，跨零加宽 102 条**不计入**）；分族 sparse_8 22/32=68.8%、short6 31/37=83.8%；**两臂（先真实后离策 vs 先离策后真实）读数完全相同⇒采集顺序无影响**，排除 1126 的顺序效应解释；零漂移过。**三条定论**：①链有判别能力（修订真正运行时能按条件分正负边）；②**1112/1123/1125 失真主因是装置缺陷（revise 空转）不是链无能**，选择偏差假说失去原观察基础；③顺序无影响。**诚实代价**：validation 用本命历史非独立留出⇒评分偏乐观，**只证机制能发生不证泛化**；单带须复现；克隆只在仿真免费非真实解药；不判存活；16/69 未判别成功如实记。产物 results/stage16_wired_discrimination_2216100_20261113.json、脚本 stage16_wired_discrimination.py；src/装置一字未改；耗时 45.25s）。**前班摘要保留如下**：docs/1127：**修订循环惰性判决性确证**",
))

EDITS.append((
    "docs_cursor: 1127（**1127 = chain 修订循环惰性判决性确证",
    "docs_cursor: 1129（**1128+1129 = chain Stage16 修复接线后的判别实验（**预注册先落盘后执行**纠正 1127 偏差；scripts 层 src 装置字节不动，band 2216100 stride600 3 相位，两族各 40 种子×2 臂=160 命+自检1+零漂移10）判 `stage16_conditional_split_observed` 全门过。**装置级修复**：每条 transition 同时 observe_fit+observe_validation；**新增 C-device 自检门**开跑前断言 validation 非空且 revise 产非空 journal，实测 validation_len=600、revise_entries=90（accept13/rollback77）**通过**。**新判据**（替代 1126 指出的缺陷度量）：只统计 eligible 命（既有正增益又有空点证据），判别成功=同时存在正区间边与 **when 非空的负区间边（条件分裂）**，单条跨零加宽**不计入**。**读数**：C0 两臂 80 对 (steps,alive) 全等；eligible **69/80**；判别成功 **53 命=76.8%**；split_neg **141** 条、跨零加宽 102 条；分族 sparse_8 22/32=68.8%、sparse_short6 31/37=83.8%；**两臂 real_first 与 probe_first 各项读数完全相同⇒采集顺序无影响**（排除 1126 顺序效应竞争解释）；G 零漂移过。**三条定论**：①**链有判别能力**——修订循环真正运行时能按条件分出正负边，非只会单例外推；②**1112/1123/1125 失真主因=装置缺陷（revise 因 validation 空而空转）**，「链学不到」推断不成立，**选择偏差假说失去其原观察基础**；③顺序效应不成立。**诚实代价（预注册即声明）**：validation 用**本命历史非独立世界留出**⇒候选评分偏乐观，**本轮只证机制能发生不证泛化**；单带须独立带复现（硬规则3）；克隆探测只在仿真免费**非真实具身可行解药**；不判存活；**16/69（23.2%）eligible 未判别成功**如实记未剖析。**对既有文档影响（原文均不改）**：1112 解释须重审、闭环惰性待修复接线重测；1123/1125 确证作废；1126 降级正确但顺序解释被排除；1127 真因获正向验证；手稿 1116/1119/1121 引用须整体重审（C4 成因归属改回开放，不得引用任何 1123/1125 确证）。下一步：①独立带复现；②**跨命留出重做**去掉同命自验证乐观偏差；③**修复接线上重跑 1112 最小闭环**重判链反馈增量与选择偏差；④剖析 16/69 未成功命。产物 results/stage16_wired_discrimination_2216100_20261113.json、脚本 stage16_wired_discrimination.py**）。**前班摘要保留如下**：1127 = chain 修订循环惰性判决性确证",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用",
    "；**2216100–2217899（docs/1128/1129 Stage16 修复接线判别实验 band 2216100 stride600 3 相位，2026-11-13，两族各 40 种子×2 臂=160 命，results/stage16_wired_discrimination_2216100_20261113.json；开轮前 Python 精确核验 non-hash=0；**⚠ 首选段 2214100–2215899 经核验被 causal_scm_* 占用 29 处命中已避开**；2218100–2219899 亦已核空闲备用）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用",
))

EDITS.append((
    "next_chain: **⚠⚠ 装置级缺陷已查明（docs/1127",
    "next_chain: **Stage16 修复接线后判别成立（docs/1128/1129，判 `stage16_conditional_split_observed` 全门过）：C-device 自检通过（validation600/revise90），eligible 69/80 中 **53 命 76.8% 出现条件分裂式正负判别边**（split_neg141，跨零加宽不计入），**两臂顺序读数完全相同⇒顺序效应排除**。**链有判别能力；1112/1123/1125 失真主因是装置缺陷（revise 空转）**，选择偏差假说失去原观察基础。**代价**：同命自验证评分偏乐观⇒只证机制能发生不证泛化；单带；克隆只在仿真免费。下一步最高价值=① **跨命留出重做**（把 validation 换成独立命，去掉同命自验证乐观偏差，这是比单带复现更关键的确证条件；新预注册新带，机制其余冻结）；② 独立带复现（硬规则3）；③ **修复接线上重跑 1112 最小闭环**（重判链反馈是否有增量、选择偏差假说是否还成立）；④ 剖析 16/69 未判别成功命；⑤ 手稿整体重审引用（C4 成因改回开放，禁引 1123/1125 确证）。**纪律**：必须先预注册再执行（1127 偏差已纠）；**C-device 自检门须写进后续每份链实验预注册**；带号先核（本轮首选段被占用已避开）。仍待 owner：决策层方向 D/E/F、符号集成（1115，src）、replay 漂移（1107，src）、主线采纳（K_B=1/v0.15）、捕获率追查、门禁4红处置。**前情：**⚠⚠ 装置级缺陷已查明（docs/1127",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")