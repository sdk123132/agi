"""One-shot bounded state patch for docs/1097 round (auto-state-agi.md).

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
    "running: docs/1096 Stage8 方向A细粮余词汇降forage过拟合（chain，band_chain 2205100，2026-11-13 18:3x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续16（chain，docs/1094–1095：Stage7 漂移因果链过拟合根因离线诊断，零新带读 Stage6 global 日志重建链+错误归因，判 `overfit_forage_dominated`",
    "last_run: 2026-11-13 下午班续17（chain，docs/1096–1097：Stage8 方向 A 细粮余词汇降 forage 过拟合两臂对照，fit/val 带 2205100–2205199 fit60+val40 漂移 3 相位×100 步 200 命，判 `stage8_fine_vocab_no_help`——细粮余 bin（5/15/30/50）无效，两臂 errors194/194 forage161/161 correct8709/8709 完全相同（细词汇只多 1claim 无区分效果），词汇粒度非瓶颈；本带 coarse errors 仅 194（vs Stage6 2200）过拟合种子依赖；C0/C1/C3/零漂移过 C2 不过；方向 A 关闭，过拟合根因仍指资源剩余但细词汇不解决，下一轮方向 C（接受 forage 不可精确预测改判增益>0）；产物 results/stage8_fine_vocab_2205100_20261113.json + logs/stage8_2205100/、脚本 stage8_fine_remaining_vocab.py（src monkey-patch 字节不动）；src/ 一字未改；本机时钟 18:3x–18:4x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1094–1095：Stage7 漂移因果链过拟合根因离线诊断，零新带读 Stage6 global 日志重建链+错误归因，判 `overfit_forage_dominated`",
))

EDITS.append((
    "docs_cursor: 1095（**1094+1095 = chain Stage7 漂移因果链过拟合根因离线诊断（零新带，读 Stage6 global 日志 transitions_from_log 重建链+错误归因）判 `overfit_forage_dominated`",
    "docs_cursor: 1097（**1096+1097 = chain Stage8 方向 A 细粮余词汇降 forage 过拟合两臂对照（scripts 层 monkey-patch 细粮余谓词 src 字节不动，fit/val 带 2205100–2205199 fit60+val40 漂移 3 相位×100 步 200 命）判 `stage8_fine_vocab_no_help`：细粮余 bin（5/15/30/50）无效——两臂 errors194/194、forage errors161/161、correct8709/8709、coverage8903/8903 完全相同，细词汇只多 1claim（9vs8）无实际区分效果，词汇粒度非过拟合瓶颈；本带 coarse errors 仅 194（vs Stage6 2200）过拟合程度种子依赖；C0/C1 两臂可重放/C3 覆盖/零漂移过，C2 不过。**方向 A 关闭（细词汇无效负结果）；过拟合根因仍指资源剩余（1095）但细化词汇不解决，可能 forage 增益区间预测语义本身不适合（连续量 min 资源剩余/25/油箱余量）。下一步方向 C：接受 forage 不可精确预测，改判「增益>0」（吃到/没吃到可预测，具体值依赖隐藏资源剩余分布），判据语义调整 scripts 层可试新预注册跨带验证；方向 B forage 增益建模为资源剩余函数备选。过拟合种子依赖（本带 194 vs Stage6 2200）单带判决须谨慎硬规则3。主线仍待 owner 采纳意向。论文素材：方向 b 三带确立 1089 核心稳健贡献+过拟合根因可读诊断+方向 A 负结果诚实记录**）。**前班摘要保留如下**：1094+1095 = chain Stage7 漂移因果链过拟合根因离线诊断（零新带，读 Stage6 global 日志 transitions_from_log 重建链+错误归因）判 `overfit_forage_dominated`",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204700–2204799 已被 1090/1091 占用，2204900–2204999 已被 1092/1093 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
    "；**2205100–2205199（docs/1096/1097 Stage8 方向 A 细粮余词汇 fit/val 带，2026-11-13，两臂×100 漂移 3 相位 200 命，results/stage8_fine_vocab_2205100_20261113.json + logs/stage8_2205100/{coarse,fine}/；开轮前 Python 精确核验空闲 non-hash=0；零漂移临时目录 logs/stage8_2205100_zerodrift/）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204700–2204799 已被 1090/1091 占用，2204900–2204999 已被 1092/1093 占用，2205100–2205199 已被 1096/1097 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
))

EDITS.append((
    "next_chain: **Stage7 过拟合根因诊断清楚（docs/1094/1095，判 `overfit_forage_dominated`）",
    "next_chain: **Stage8 方向 A 细粮余词汇无效（docs/1096/1097，判 `stage8_fine_vocab_no_help`）：两臂 errors194 完全相同，词汇粒度非瓶颈，方向 A 关闭；过拟合种子依赖（本带 194 vs Stage6 2200）。下一步最高价值=① 方向 C：接受 forage 不可精确预测，改判「增益>0」（吃到/没吃到可预测，具体值依赖隐藏资源剩余分布），判据语义调整 scripts 层新预注册跨带验证；② 方向 B forage 增益建模为资源剩余函数（备选）；③ replay 漂移支持（src/replay.py，owner blocking⑭）写建议文档；④ 论文素材（方向 b 三带确立 1089 核心稳健贡献+过拟合根因可读诊断+方向 A 负结果，架构为主论文顺带）。主线仍待 owner 采纳意向（K_B=1/v0.15）。**前情：**Stage7 过拟合根因诊断清楚（docs/1094/1095，判 `overfit_forage_dominated`）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")