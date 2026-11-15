"""One-shot bounded state patch for docs/1103 round (auto-state-agi.md).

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
    "running: docs/1102 Stage10 方向C符号判据+方向b可作废认证链整合（chain，band_chain 2205700，2026-11-13 19:1x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续19（chain，docs/1100–1101：Stage9b 方向 C 符号判据独立带复现，fit/val 带 2205500–2205599 fit60+val40 漂移 3 相位×100 步两臂同链 100 命，判 `stage9b_forage_sign_replicated` 全门过",
    "last_run: 2026-11-13 下午班续20（chain，docs/1102–1103：Stage10 方向 C 符号判据+方向 b 可作废认证链整合（架构收口），fit/val 带 2205700–2205799 fit60+val40 漂移 3 相位×100 步 100 命，判 `stage10_integration_established` 全门过 C0–C8+零漂移——方向 b 门全过（C1 锚点 25 非空真/C2 revocation20/C3 可重放 cert_in_when=[]/C4 切分无泄漏/C5 accept20+rollback345/C6 序列化一致）+方向 C 门全过（C7 forage errors988→10 降 99.0% 错误率 28.39%→0.29%/C8 sign 总 correct9589 覆盖不塌反升）；总 errors1015→37；两贡献作用层不同（归纳/认证支持 vs 评估语义）实测兼容⇒完整架构收口成立（单带须独立带复现硬规则3）；产物 results/stage10_integration_2205700_20261113.json + logs/stage10_2205700/、脚本 stage10_integration.py 方向 b 冻结复制 stage5c+方向 C 冻结复制 stage9；src/ 一字未改；本机时钟 19:1x–19:2x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1100–1101：Stage9b 方向 C 符号判据独立带复现，fit/val 带 2205500–2205599 fit60+val40 漂移 3 相位×100 步两臂同链 100 命，判 `stage9b_forage_sign_replicated` 全门过",
))

EDITS.append((
    "docs_cursor: 1101（**1100+1101 = chain Stage9b 方向 C 符号判据独立带复现（scripts 层符号评估 src 字节不动，机制冻结复制 stage9，fit/val 带 2205500–2205599 fit60+val40 漂移 3 相位×100 步两臂同链 100 命）判 `stage9b_forage_sign_replicated` 全门过",
    "docs_cursor: 1103（**1102+1103 = chain Stage10 方向 C 符号判据+方向 b 可作废认证链整合（架构收口，scripts 层 src 字节不动，方向 b 冻结复制 stage5c+方向 C 冻结复制 stage9，fit/val 带 2205700–2205799 fit60+val40 漂移 3 相位×100 步 100 命）判 `stage10_integration_established` 全门过 C0–C8+零漂移：方向 b 门全过（C1 锚点 25 非空真/C2 revocation20/C3 可重放 cert_in_when=[]/C4 切分无泄漏/C5 accept20+rollback345/C6 序列化一致）+方向 C 门全过（C7 forage errors988→10 降 99.0% 错误率 28.39%→0.29%/C8 sign 总 correct9589≥exact8611×0.8 覆盖不塌反升）；总 errors1015→37 降 96.4%；链 14claim 全 active journal365（accept20/rollback345）revocation20。**两贡献作用层不同（方向 b 归纳/认证支持 vs 方向 C 评估语义）实测兼容⇒完整架构收口成立：可作废认证（TTL+即时作废）+可重放因果链（when 纯 obs+序列化）+自迭代（revocation→revise→accept/rollback）+符号判据（forage 预测可知因果结果而非不可知隐藏量）。owner 北极星「架构能用+没人做过」实质进展：因果推断产物（链）就是自迭代改写对象，拒绝概率黑箱，读懂过程看到过程。单带整合须独立带复现（硬规则3）；正式集成（Effect 符号主张类型）须 owner src/ 边界。下一步：①整合独立带复现；②replay 漂移支持（src owner）；③论文素材整理（架构为主论文顺带）；④存活端点测量（须新预注册+有空间前置）。主线仍待 owner 采纳意向（K_B=1/v0.15）**）。**前班摘要保留如下**：1100+1101 = chain Stage9b 方向 C 符号判据独立带复现（scripts 层符号评估 src 字节不动，机制冻结复制 stage9，fit/val 带 2205500–2205599 fit60+val40 漂移 3 相位×100 步两臂同链 100 命）判 `stage9b_forage_sign_replicated` 全门过",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204700–2204799 已被 1090/1091 占用，2204900–2204999 已被 1092/1093 占用，2205100–2205199 已被 1096/1097 占用，2205300–2205399 已被 1098/1099 占用，2205500–2205599 已被 1100/1101 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
    "；**2205700–2205799（docs/1102/1103 Stage10 方向 C+方向 b 整合架构收口 fit/val 带，2026-11-13，100 命漂移 3 相位，results/stage10_integration_2205700_20261113.json + logs/stage10_2205700/；开轮前 Python 精确核验空闲 non-hash=0；零漂移临时目录 logs/stage10_2205700_zerodrift/）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204700–2204799 已被 1090/1091 占用，2204900–2204999 已被 1092/1093 占用，2205100–2205199 已被 1096/1097 占用，2205300–2205399 已被 1098/1099 占用，2205500–2205599 已被 1100/1101 占用，2205700–2205799 已被 1102/1103 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
))

EDITS.append((
    "next_chain: **Stage9b 方向 C 符号判据两带确立（docs/1100/1101，判 `stage9b_forage_sign_replicated` 全门过）",
    "next_chain: **Stage10 方向 C+方向 b 整合架构收口（docs/1102/1103，判 `stage10_integration_established` 全门过 C0–C8+零漂移）：方向 b 门（C1 锚点 25 非空真/C2 rev20/C3 可重放/C4 切分/C5 accept20+roll345/C6 序列化）+方向 C 门（C7 forage988→10 降 99.0%/C8 覆盖不塌）同时满足⇒两独立贡献（各跨带确立）作用层不同实测兼容，完整架构收口成立（可作废认证+可重放+自迭代+符号判据）。owner 北极星「架构能用+没人做过」实质进展。下一步最高价值=① 整合独立带复现（硬规则3 确立架构收口，新预注册新带）；② replay 漂移支持（src/replay.py，owner blocking⑭）写建议文档；③ 论文素材整理（方向 b 设计+张力化解+三带复现+过拟合根因诊断+符号判据两带确立+整合收口完整链条，架构为主论文顺带）；④ 存活端点测量（整合架构是否转化为存活收益，须新预注册+有空间前置）。主线仍待 owner 采纳意向（K_B=1/v0.15）。**前情：**Stage9b 方向 C 符号判据两带确立（docs/1100/1101，判 `stage9b_forage_sign_replicated` 全门过）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")