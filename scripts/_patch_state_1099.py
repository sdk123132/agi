"""One-shot bounded state patch for docs/1099 round (auto-state-agi.md).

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
    "running: docs/1098 Stage9 方向C forage判据改判增益大于0（chain，band_chain 2205300，2026-11-13 18:5x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续17（chain，docs/1096–1097：Stage8 方向 A 细粮余词汇降 forage 过拟合两臂对照，fit/val 带 2205100–2205199 fit60+val40 漂移 3 相位×100 步 200 命，判 `stage8_fine_vocab_no_help`",
    "last_run: 2026-11-13 下午班续18（chain，docs/1098–1099：Stage9 方向 C forage 判据改判符号（增益>0），fit/val 带 2205300–2205399 fit60+val40 漂移 3 相位×100 步两臂同链 100 命，判 `stage9_forage_sign_reduces_errors` 全门过——forage 判据从精确区间改判符号（吃到/没吃到），forage errors587→4 降 99.3%（错误率 21%→0.14%）、总 errors615→32、correct7335→7918 覆盖不塌反升；证实 1095 根因（forage 具体值不可精确预测但是否吃到可预测）；C0/C1/C3/零漂移过；架构「能用」关键突破（因果链预测可知因果结果而非不可知隐藏量）；产物 results/stage9_forage_sign_2205300_20261113.json + logs/stage9_2205300/、脚本 stage9_forage_sign_predicate.py；src/ 一字未改；本机时钟 18:5x–19:0x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1096–1097：Stage8 方向 A 细粮余词汇降 forage 过拟合两臂对照，fit/val 带 2205100–2205199 fit60+val40 漂移 3 相位×100 步 200 命，判 `stage8_fine_vocab_no_help`",
))

EDITS.append((
    "docs_cursor: 1097（**1096+1097 = chain Stage8 方向 A 细粮余词汇降 forage 过拟合两臂对照（scripts 层 monkey-patch 细粮余谓词 src 字节不动，fit/val 带 2205100–2205199 fit60+val40 漂移 3 相位×100 步 200 命）判 `stage8_fine_vocab_no_help`",
    "docs_cursor: 1099（**1098+1099 = chain Stage9 方向 C forage 判据改判符号（scripts 层符号评估 src 字节不动，fit/val 带 2205300–2205399 fit60+val40 漂移 3 相位×100 步两臂同链 100 命）判 `stage9_forage_sign_reduces_errors` 全门过：forage 判据从精确能量区间改判符号（增益>0 吃到/<=0 没吃到），forage errors587→4 降 99.3%（错误率 21%→0.14%）、总 errors615→32 降 94.8%、correct7335→7918 覆盖不塌反升；C0/C1 可重放/C3/零漂移过；sign 残余 4 错如实记。**证实 1095 根因：forage 增益=min(资源剩余,25,油箱余量) 具体值依赖隐藏资源剩余分布不可精确预测，但「是否吃到」由交互半径内有无资源决定可观测⇒符号判据几乎全对。架构「能用」关键突破：因果链应预测可知因果结果（吃到/没吃到）而非不可知隐藏量（具体增益值），与神经黑箱拟合隐藏量根本区别（读懂过程的设计自由）。完整贡献链条成熟：方向 b 三带确立（1089）+过拟合根因可读诊断（1095）+方向 C 符号判据解决 forage 过拟合（本轮）。单带须独立带复现（硬规则3）；正式集成（Effect 符号主张类型）须 owner src/ 边界。下一步：①方向 C 独立带复现；②replay 漂移支持（src owner）；③论文素材整理（架构为主论文顺带）。主线仍待 owner 采纳意向**）。**前班摘要保留如下**：1096+1097 = chain Stage8 方向 A 细粮余词汇降 forage 过拟合两臂对照（scripts 层 monkey-patch 细粮余谓词 src 字节不动，fit/val 带 2205100–2205199 fit60+val40 漂移 3 相位×100 步 200 命）判 `stage8_fine_vocab_no_help`",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204700–2204799 已被 1090/1091 占用，2204900–2204999 已被 1092/1093 占用，2205100–2205199 已被 1096/1097 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
    "；**2205300–2205399（docs/1098/1099 Stage9 方向 C forage 符号判据 fit/val 带，2026-11-13，两臂同链 100 命漂移 3 相位，results/stage9_forage_sign_2205300_20261113.json + logs/stage9_2205300/shared/；开轮前 Python 精确核验空闲 non-hash=0；零漂移临时目录 logs/stage9_2205300_zerodrift/）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204700–2204799 已被 1090/1091 占用，2204900–2204999 已被 1092/1093 占用，2205100–2205199 已被 1096/1097 占用，2205300–2205399 已被 1098/1099 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
))

EDITS.append((
    "next_chain: **Stage8 方向 A 细粮余词汇无效（docs/1096/1097，判 `stage8_fine_vocab_no_help`）",
    "next_chain: **Stage9 方向 C forage 符号判据重大正结果（docs/1098/1099，判 `stage9_forage_sign_reduces_errors` 全门过）：forage 判据改判符号（吃到/没吃到）errors587→4 降 99.3%、总 errors615→32，证实根因（具体值不可预测但是否吃到可预测）。架构「能用」关键突破，完整贡献链条成熟（方向 b 三带确立+过拟合可读诊断+符号判据）。下一步最高价值=① 方向 C 独立带复现（硬规则3 确立符号判据改进，新预注册新带）；② replay 漂移支持（src/replay.py，owner blocking⑭）写建议文档；③ 论文素材整理（方向 b 设计+张力化解+三带复现+过拟合根因诊断+符号判据改进完整链条，架构为主论文顺带）；④ 方向 C+方向 b 整合（符号判据+可作废认证链）。主线仍待 owner 采纳意向（K_B=1/v0.15）。**前情：**Stage8 方向 A 细粮余词汇无效（docs/1096/1097，判 `stage8_fine_vocab_no_help`）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")