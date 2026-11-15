"""One-shot bounded state patch for docs/1105 round (auto-state-agi.md).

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
    "running: docs/1104 Stage10b 方向C+方向b整合独立带复现（chain，band_chain 2205900，2026-11-13 19:2x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续20（chain，docs/1102–1103：Stage10 方向 C 符号判据+方向 b 可作废认证链整合（架构收口），fit/val 带 2205700–2205799 fit60+val40 漂移 3 相位×100 步 100 命，判 `stage10_integration_established` 全门过 C0–C8+零漂移",
    "last_run: 2026-11-13 下午班续21（chain，docs/1104–1105：Stage10b 方向 C+方向 b 整合独立带复现，fit/val 带 2205900–2205999 fit60+val40 漂移 3 相位×100 步 100 命，判 `stage10b_integration_replicated` 全门过 C0–C8+零漂移——独立带方向 b 门全过（C1 锚点 15 非空真/C2 rev14/C3 可重放 cert_in_when=[]/C4 切分/C5 accept14+roll466/C6 序列化）+方向 C 门全过（C7 forage errors763→7 降 99.1% 错误率 29.51%→0.27%/C8 sign 总 correct7703 覆盖不塌反升）；总 errors780→24；与首带 2205700（988→10 降 99.0%）同向显著 sign 残余量级一致（10/7）⇒整合架构收口两带确立（硬规则3）非种子依赖；完整因果论 RSI 框架核心机制（可作废认证+可重放+自迭代+符号判据）全部就位互相兼容跨带稳健；产物 results/stage10b_integration_2205900_20261113.json + logs/stage10b_2205900/、脚本 stage10b_integration_replicate.py 机制冻结复制 stage10；src/ 一字未改；本机时钟 19:2x–19:3x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1102–1103：Stage10 方向 C 符号判据+方向 b 可作废认证链整合（架构收口），fit/val 带 2205700–2205799 fit60+val40 漂移 3 相位×100 步 100 命，判 `stage10_integration_established` 全门过 C0–C8+零漂移",
))

EDITS.append((
    "docs_cursor: 1103（**1102+1103 = chain Stage10 方向 C 符号判据+方向 b 可作废认证链整合（架构收口，scripts 层 src 字节不动，方向 b 冻结复制 stage5c+方向 C 冻结复制 stage9，fit/val 带 2205700–2205799 fit60+val40 漂移 3 相位×100 步 100 命）判 `stage10_integration_established` 全门过 C0–C8+零漂移",
    "docs_cursor: 1105（**1104+1105 = chain Stage10b 方向 C+方向 b 整合独立带复现（scripts 层 src 字节不动，机制冻结复制 stage10，fit/val 带 2205900–2205999 fit60+val40 漂移 3 相位×100 步 100 命）判 `stage10b_integration_replicated` 全门过 C0–C8+零漂移：独立带方向 b 门全过（C1 锚点 15 非空真/C2 rev14/C3 可重放 cert_in_when=[]/C4 切分/C5 accept14+roll466/C6 序列化）+方向 C 门全过（C7 forage errors763→7 降 99.1% 错误率 29.51%→0.27%/C8 sign 总 correct7703≥exact6947×0.8 覆盖不塌反升）；总 errors780→24 降 96.9%；链 10claim 全 active journal480 rev14。**整合架构收口两带确立（硬规则3）：首带 2205700 降 99.0%（988→10）+独立带 2205900 降 99.1%（763→7）同向显著 sign 残余量级一致（10/7）方向 b 门两带全过⇒完整因果论 RSI 框架核心机制（可作废认证 TTL+即时作废 / 可重放因果链 when 纯 obs+序列化 / 自迭代 revocation→revise→accept/rollback / 符号判据 forage 预测可知因果结果）全部就位互相兼容跨带稳健，非种子依赖幸运。owner 北极星「架构能用+没人做过」实证收口。完整贡献链条全部跨带确立：方向 b 设计+张力化解（1083/1089 三带）+过拟合根因诊断（1095）+符号判据（1099/1101 两带）+整合收口（1103/1105 两带）。正式集成（Effect 符号主张类型）须 owner src/ 边界。下一步：①论文素材整理（完整链条架构为主论文顺带）；②replay 漂移支持（src owner）；③存活端点测量（须新预注册+有空间前置）。主线仍待 owner 采纳意向（K_B=1/v0.15）**）。**前班摘要保留如下**：1102+1103 = chain Stage10 方向 C 符号判据+方向 b 可作废认证链整合（架构收口，scripts 层 src 字节不动，方向 b 冻结复制 stage5c+方向 C 冻结复制 stage9，fit/val 带 2205700–2205799 fit60+val40 漂移 3 相位×100 步 100 命）判 `stage10_integration_established` 全门过 C0–C8+零漂移",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204700–2204799 已被 1090/1091 占用，2204900–2204999 已被 1092/1093 占用，2205100–2205199 已被 1096/1097 占用，2205300–2205399 已被 1098/1099 占用，2205500–2205599 已被 1100/1101 占用，2205700–2205799 已被 1102/1103 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
    "；**2205900–2205999（docs/1104/1105 Stage10b 方向 C+方向 b 整合独立带复现 fit/val 带，2026-11-13，100 命漂移 3 相位，results/stage10b_integration_2205900_20261113.json + logs/stage10b_2205900/；开轮前 Python 精确核验空闲 non-hash=0；零漂移临时目录 logs/stage10b_2205900_zerodrift/）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204700–2204799 已被 1090/1091 占用，2204900–2204999 已被 1092/1093 占用，2205100–2205199 已被 1096/1097 占用，2205300–2205399 已被 1098/1099 占用，2205500–2205599 已被 1100/1101 占用，2205700–2205799 已被 1102/1103 占用，2205900–2205999 已被 1104/1105 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
))

EDITS.append((
    "next_chain: **Stage10 方向 C+方向 b 整合架构收口（docs/1102/1103，判 `stage10_integration_established` 全门过 C0–C8+零漂移）",
    "next_chain: **Stage10b 整合架构收口两带确立（docs/1104/1105，判 `stage10b_integration_replicated` 全门过 C0–C8+零漂移）：独立带方向 b 门（C1 锚点 15/C2 rev14/C3 可重放/C4 切分/C5 acc14+roll466/C6 序列化）+方向 C 门（C7 forage763→7 降 99.1%/C8 覆盖不塌）同时满足，与首带 988→10 降 99.0% 同向显著⇒完整因果论 RSI 框架核心机制（可作废认证+可重放+自迭代+符号判据）全部就位互相兼容跨带稳健（硬规则3 两带确立）。owner 北极星「架构能用+没人做过」实证收口，完整贡献链条全部跨带确立。下一步最高价值=① 论文素材整理（方向 b 设计+张力化解+三带复现+过拟合根因诊断+符号判据两带确立+整合收口两带确立完整链条，架构为主论文顺带，写素材文档）；② replay 漂移支持（src/replay.py，owner blocking⑭）写建议文档；③ 存活端点测量（整合架构是否转化为存活收益，须新预注册+有空间前置 oracle−dflt≥5pp CI 下界>0）；④ 符号判据正式集成草案（Effect 符号主张类型，src/ 须 owner）。主线仍待 owner 采纳意向（K_B=1/v0.15）。**前情：**Stage10 方向 C+方向 b 整合架构收口（docs/1102/1103，判 `stage10_integration_established` 全门过 C0–C8+零漂移）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")