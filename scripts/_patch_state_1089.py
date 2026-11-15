"""One-shot bounded state patch for docs/1089 round (auto-state-agi.md).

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
    "running: docs/1088 Stage5c C1历史锚点验证加强加第三带复现（chain，band_chain 2204500，2026-11-13 17:2x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续12（chain，docs/1086–1087：Stage5b 方向 (b) C1 修复+独立带复现，fit/val 带 2204300–2204399 fit60+val40 漂移 3 相位×100 步，判 `stage5b_direction_b_replicated` 全门过",
    "last_run: 2026-11-13 下午班续13（chain，docs/1088–1089：Stage5c C1 历史锚点验证加强+第三带复现，fit/val 带 2204500–2204599 fit60+val40 漂移 3 相位×100 步，判 `stage5c_direction_b_three_bands` 全门过——C1 加强生效 anchor_total=23 历史认证锚点全解析（anchor_bad=0/verify_bad=0 非空真，修复 1087 空真）、C2 23revocation、C3 cert_in_when=[]可重放、C5 18accept+849rollback、C0/C4/C6/零漂移过；方向 (b) 核心机制三带加固确立（硬规则3：1085+1087+1089）；链 13claim；产物 results/stage5c_cert_audit_2204500_20261113.json + logs/stage5c_2204500/、脚本 stage5c_cert_anchor_audit.py（stage5b 不改）；src/ 一字未改；本机时钟 17:2x–17:3x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1086–1087：Stage5b 方向 (b) C1 修复+独立带复现，fit/val 带 2204300–2204399 fit60+val40 漂移 3 相位×100 步，判 `stage5b_direction_b_replicated` 全门过",
))

EDITS.append((
    "docs_cursor: 1087（**1086+1087 = chain Stage5b 方向 (b) C1 修复+独立带复现（scripts 层，fit/val 带 2204300–2204399 fit60+val40 漂移 3 相位×100 步，与首带 2203900 独立）判 `stage5b_direction_b_replicated` 全门过",
    "docs_cursor: 1089（**1088+1089 = chain Stage5c C1 历史锚点验证加强+第三带复现（scripts 层，fit/val 带 2204500–2204599 fit60+val40 漂移 3 相位×100 步，与首带 2203900、二带 2204300 独立）判 `stage5c_direction_b_three_bands` 全门过：C1 加强生效（cert_anchor_history 记所有附过的认证锚点含过期，C1 验证历史 ⇒ anchor_total=23 全解析 anchor_bad=0/verify_bad=0 非空真，修复 1087 anchor_total=0 空真）、C2 23revocation（首带 14/二带 17）、C3 cert_in_when=[]当纯 obs 在线=离线 7468 可重放、C5 18accept+849rollback（首带 20/295、二带 21/598）、C0/C4/C6/零漂移过；链 13claim errors939 correct7468。**方向 (b) 核心机制三带加固确立（硬规则3）+ C1 历史锚点验证实证：可作废认证（锚点过期→support 失效→revocation）+ 可重放因果链（when 纯 obs+锚点接哈希链可重放）+ 自迭代（revise）三者合流三带实证，证据链扎实，是「真正因果论 RSI 框架」关键设计、与神经黑箱 AGI 根本区别。论文素材成熟且证据扎实（方向 b 设计+张力化解+三带复现+C1 历史锚点验证）。下一步：①漂移因果链过拟合（C5 真链 errors 高）攻学习机制；②replay 漂移支持（src/replay.py，owner blocking⑭）；③论文素材整理（架构为主论文顺带）。主线仍待 owner 采纳意向**）。**前班摘要保留如下**：1086+1087 = chain Stage5b 方向 (b) C1 修复+独立带复现（scripts 层，fit/val 带 2204300–2204399 fit60+val40 漂移 3 相位×100 步，与首带 2203900 独立）判 `stage5b_direction_b_replicated` 全门过",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
    "；**2204500–2204599（docs/1088/1089 Stage5c C1 加强+第三带 fit/val 带，2026-11-13，fit60+val40 漂移 3 相位 100 命，results/stage5c_cert_audit_2204500_20261113.json + logs/stage5c_2204500/；开轮前 Python 精确核验空闲 non-hash=0；零漂移临时目录 logs/stage5c_2204500_zerodrift/）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
))

EDITS.append((
    "next_chain: **Stage5b 方向 (b) 两带复现确立（docs/1086/1087，判 `stage5b_direction_b_replicated` 全门过）",
    "next_chain: **Stage5c 方向 (b) 三带加固 + C1 历史锚点验证实证（docs/1088/1089，判 `stage5c_direction_b_three_bands` 全门过）：可作废认证锚点驱动链自迭代 + 可重放保持 + C1 anchor_total=23 全解析非空真 + 23revocation + 18accept/849rollback，核心机制三带加固确立（硬规则3），证据链扎实。架构核心设计（可作废认证+可重放因果链+自迭代合流）三带实证，论文素材成熟且证据扎实。下一步最高价值=① 漂移因果链过拟合（C5 真链 errors939 高）攻学习机制（新预注册）；② replay 漂移支持（src/replay.py，owner blocking⑭）写建议文档；③ 论文素材整理（方向 b 设计+张力化解+三带复现+C1 历史锚点验证，架构为主论文顺带）；④ 增大 forage 机会提升认证锚点数（anchor_total=23 偏少）。主线仍待 owner 采纳意向（K_B=1/v0.15）。**前情：**Stage5b 方向 (b) 两带复现确立（docs/1086/1087，判 `stage5b_direction_b_replicated` 全门过）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")