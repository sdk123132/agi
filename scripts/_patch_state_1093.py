"""One-shot bounded state patch for docs/1093 round (auto-state-agi.md).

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
    "running: docs/1092 Stage6b 相位局部化独立带复现（chain，band_chain 2204900，2026-11-13 17:5x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续14（chain，docs/1090–1091：Stage6 漂移因果链过拟合诊断+相位局部化改进，fit/val 带 2204700–2204799 fit60+val40 漂移 3 相位×100 步两臂对照 200 命，判 `stage6_phase_local_reduces_overfit` 全门过",
    "last_run: 2026-11-13 下午班续15（chain，docs/1092–1093：Stage6b 相位局部化独立带复现，fit/val 带 2204900–2204999 fit60+val40 漂移 3 相位×100 步两臂 200 命，判 `stage6b_replication_failed`——新带相位局部链 errors2363 反比全局 1217 更差、width22 极窄（首带 1917）、C2/C3 都不过；首带 1091「相位局部化几乎消除过拟合」是种子依赖幸运抽样非稳健改进（每相位 100 步证据少→极窄区间→val 大量出错）；修正 1091 乐观结论（不改原文）；过拟合问题仍开放需另寻机制（区间宽度正则/证据加权）；C0/C1/零漂移过；产物 results/stage6b_phase_local_2204900_20261113.json + logs/stage6b_2204900/、脚本 stage6b_phase_local_replicate.py（stage6 不改）；src/ 一字未改；本机时钟 17:5x–18:0x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1090–1091：Stage6 漂移因果链过拟合诊断+相位局部化改进，fit/val 带 2204700–2204799 fit60+val40 漂移 3 相位×100 步两臂对照 200 命，判 `stage6_phase_local_reduces_overfit` 全门过",
))

EDITS.append((
    "docs_cursor: 1091（**1090+1091 = chain Stage6 漂移因果链过拟合诊断+相位局部化改进（scripts 层两臂对照，fit/val 带 2204700–2204799 fit60+val40 漂移 3 相位×100 步 200 命）判 `stage6_phase_local_reduces_overfit` 全门过",
    "docs_cursor: 1093（**1092+1093 = chain Stage6b 相位局部化独立带复现（scripts 层两臂，fit/val 带 2204900–2204999 fit60+val40 漂移 3 相位×100 步 200 命，与首带 2204700 独立）判 `stage6b_replication_failed`：新带相位局部链 errors2363 反比全局 1217 更差、width22 极窄（首带 1917）、correct5220<全局 7118×0.8 C2/C3 都不过；C0/C1 两臂可重放/零漂移过。**修正 1091 乐观结论（不改原文，硬规则4）：相位局部化不是稳健改进，首带 errors2200→43 是种子依赖幸运抽样——每相位 100 步证据少归纳极窄区间（width22）val 大量出错，首带种子证据充分（width1917）才表现好；全局链跨相位累积虽过拟合但宽区间覆盖广反而更稳。过拟合问题（全局链 errors1217–2200）仍开放，相位局部化非解药。下一步：①过拟合另寻机制（区间宽度正则防极窄/极宽、证据加权少证据时放宽区间，新预注册）；②replay 漂移支持（src/ owner）；③论文素材修正（1091 相位局部化正结果不能作稳健贡献，但单带正→跨带失败诊断是硬规则3 方法论案例）。主线仍待 owner 采纳意向。诚实负结果暴露单带正结果可能是种子运气，硬规则3 独立带复现的价值实证**）。**前班摘要保留如下**：1090+1091 = chain Stage6 漂移因果链过拟合诊断+相位局部化改进（scripts 层两臂对照，fit/val 带 2204700–2204799 fit60+val40 漂移 3 相位×100 步 200 命）判 `stage6_phase_local_reduces_overfit` 全门过",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204700–2204799 已被 1090/1091 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
    "；**2204900–2204999（docs/1092/1093 Stage6b 相位局部化复现 fit/val 带，2026-11-13，两臂×100 漂移 3 相位 200 命，results/stage6b_phase_local_2204900_20261113.json + logs/stage6b_2204900/{global,phase_local}/；开轮前 Python 精确核验空闲 non-hash=0；零漂移临时目录 logs/stage6b_2204900_zerodrift/）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204700–2204799 已被 1090/1091 占用，2204900–2204999 已被 1092/1093 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
))

EDITS.append((
    "next_chain: **Stage6 相位局部化几乎消除过拟合（docs/1090/1091，判 `stage6_phase_local_reduces_overfit` 全门过）",
    "next_chain: **Stage6b 相位局部化复现失败（docs/1092/1093，判 `stage6b_replication_failed`）：新带相位局部 errors2363 反比全局 1217 更差、width22 极窄，首带 1091 改进是种子依赖非稳健（修正 1091 乐观结论）。过拟合问题仍开放。下一步最高价值=① 过拟合另寻机制：区间宽度正则化（防极窄/极宽）或证据加权（少证据时放宽区间），新预注册 scripts 层；② replay 漂移支持（src/replay.py，owner blocking⑭）写建议文档；③ 论文素材修正（1091 相位局部化正结果不能作稳健贡献，单带正→跨带失败诊断是硬规则3 方法论案例）；④ 方向 b 三带确立（1089）仍是架构核心稳健贡献，可作论文主线。主线仍待 owner 采纳意向（K_B=1/v0.15）。**前情：**Stage6 相位局部化几乎消除过拟合（docs/1090/1091，判 `stage6_phase_local_reduces_overfit` 全门过）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")