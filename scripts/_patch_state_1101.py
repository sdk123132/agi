"""One-shot bounded state patch for docs/1101 round (auto-state-agi.md).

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
    "running: docs/1100 Stage9b 方向C符号判据独立带复现（chain，band_chain 2205500，2026-11-13 19:0x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续18（chain，docs/1098–1099：Stage9 方向 C forage 判据改判符号（增益>0），fit/val 带 2205300–2205399 fit60+val40 漂移 3 相位×100 步两臂同链 100 命，判 `stage9_forage_sign_reduces_errors` 全门过",
    "last_run: 2026-11-13 下午班续19（chain，docs/1100–1101：Stage9b 方向 C 符号判据独立带复现，fit/val 带 2205500–2205599 fit60+val40 漂移 3 相位×100 步两臂同链 100 命，判 `stage9b_forage_sign_replicated` 全门过——独立带 forage errors166→5 降 97.0%（错误率 5.02%→0.15%）、总 errors185→24、correct8744→8905 覆盖不塌反升；与首带 2205300（587→4 降 99.3%）同向显著 sign 残余量级一致（4/5）⇒方向 C 符号判据两带确立（硬规则3）非种子依赖；C0/C1/C3/零漂移过；forage 过拟合可靠解药；完整贡献链条成熟加固（方向 b 三带确立+过拟合可读诊断+符号判据两带确立）；产物 results/stage9b_forage_sign_2205500_20261113.json + logs/stage9b_2205500/、脚本 stage9b_forage_sign_replicate.py 机制冻结复制 stage9；src/ 一字未改；本机时钟 19:0x–19:1x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1098–1099：Stage9 方向 C forage 判据改判符号（增益>0），fit/val 带 2205300–2205399 fit60+val40 漂移 3 相位×100 步两臂同链 100 命，判 `stage9_forage_sign_reduces_errors` 全门过",
))

EDITS.append((
    "docs_cursor: 1099（**1098+1099 = chain Stage9 方向 C forage 判据改判符号（scripts 层符号评估 src 字节不动，fit/val 带 2205300–2205399 fit60+val40 漂移 3 相位×100 步两臂同链 100 命）判 `stage9_forage_sign_reduces_errors` 全门过",
    "docs_cursor: 1101（**1100+1101 = chain Stage9b 方向 C 符号判据独立带复现（scripts 层符号评估 src 字节不动，机制冻结复制 stage9，fit/val 带 2205500–2205599 fit60+val40 漂移 3 相位×100 步两臂同链 100 命）判 `stage9b_forage_sign_replicated` 全门过：独立带 forage errors166→5 降 97.0%（错误率 5.02%→0.15%）、总 errors185→24 降 87.0%、correct8744→8905 覆盖不塌反升；C0/C1 可重放/C3/零漂移过；sign 残余 5 错与首带 4 错量级一致。**方向 C 符号判据两带确立（硬规则3）：首带 2205300 降 99.3%（587→4）+独立带 2205500 降 97.0%（166→5）同向显著⇒forage 过拟合可靠解药，非 Stage6→6b 式种子依赖幸运。机制定论加固：因果链应预测可知因果结果（吃到/没吃到）而非不可知隐藏量（具体增益值），与神经黑箱拟合隐藏量根本区别（读懂过程的设计自由）。完整贡献链条成熟加固：方向 b 三带确立（1089）+过拟合根因可读诊断（1095）+方向 C 符号判据两带确立（1099/1101），每环经跨带复现。正式集成（Effect 符号主张类型）须 owner src/ 边界。下一步：①方向 C+方向 b 整合（scripts 层）；②replay 漂移支持（src owner）；③论文素材整理（架构为主论文顺带）。主线仍待 owner 采纳意向（K_B=1/v0.15）**）。**前班摘要保留如下**：1098+1099 = chain Stage9 方向 C forage 判据改判符号（scripts 层符号评估 src 字节不动，fit/val 带 2205300–2205399 fit60+val40 漂移 3 相位×100 步两臂同链 100 命）判 `stage9_forage_sign_reduces_errors` 全门过",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204700–2204799 已被 1090/1091 占用，2204900–2204999 已被 1092/1093 占用，2205100–2205199 已被 1096/1097 占用，2205300–2205399 已被 1098/1099 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
    "；**2205500–2205599（docs/1100/1101 Stage9b 方向 C 符号判据独立带复现 fit/val 带，2026-11-13，两臂同链 100 命漂移 3 相位，results/stage9b_forage_sign_2205500_20261113.json + logs/stage9b_2205500/shared/；开轮前 Python 精确核验空闲 non-hash=0；零漂移临时目录 logs/stage9b_2205500_zerodrift/）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204700–2204799 已被 1090/1091 占用，2204900–2204999 已被 1092/1093 占用，2205100–2205199 已被 1096/1097 占用，2205300–2205399 已被 1098/1099 占用，2205500–2205599 已被 1100/1101 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
))

EDITS.append((
    "next_chain: **Stage9 方向 C forage 符号判据重大正结果（docs/1098/1099，判 `stage9_forage_sign_reduces_errors` 全门过）",
    "next_chain: **Stage9b 方向 C 符号判据两带确立（docs/1100/1101，判 `stage9b_forage_sign_replicated` 全门过）：独立带 forage errors166→5 降 97.0%，与首带 587→4 降 99.3% 同向显著⇒方向 C 符号判据是 forage 过拟合可靠解药（硬规则3 两带确立，非种子依赖）。完整贡献链条成熟加固（方向 b 三带确立+过拟合可读诊断+符号判据两带确立，每环跨带复现）。下一步最高价值=① 方向 C+方向 b 整合（符号判据+可作废认证链，scripts 层新预注册新带，验证两者协同）；② replay 漂移支持（src/replay.py，owner blocking⑭）写建议文档；③ 论文素材整理（方向 b 设计+张力化解+三带复现+过拟合根因诊断+符号判据两带确立完整链条，架构为主论文顺带）；④ 存活端点测量（符号判据改进是否转化为存活收益，须新预注册+有空间前置）。主线仍待 owner 采纳意向（K_B=1/v0.15）。**前情：**Stage9 方向 C forage 符号判据重大正结果（docs/1098/1099，判 `stage9_forage_sign_reduces_errors` 全门过）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")