"""One-shot bounded state patch for docs/1087 round (auto-state-agi.md).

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
    "running: docs/1086 Stage5b 方向b C1修复加独立带复现（chain，band_chain 2204300，2026-11-13 17:0x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续11（chain，docs/1084–1085：Stage5 方向 (b) 可作废认证锚点驱动链自迭代原型，fit/val 带 2203900–2203999 fit60+val40 漂移 3 相位×100 步，判 `cert_anchor_hash_broken`",
    "last_run: 2026-11-13 下午班续12（chain，docs/1086–1087：Stage5b 方向 (b) C1 修复+独立带复现，fit/val 带 2204300–2204399 fit60+val40 漂移 3 相位×100 步，判 `stage5b_direction_b_replicated` 全门过——C1 修复生效（锚点记 log 路径+按日志名过滤消除跨命步号碰撞假红，但 anchor_total=0 空真如实记）、C2 17revocation（首带 14）、C3 cert_in_when=[]可重放、C5 21accept+598rollback（首带 20/295）、C0/C4/C6/零漂移过；方向 (b) 核心机制两带复现确立（硬规则3）；链 15claim；产物 results/stage5b_revocable_2204300_20261113.json + logs/stage5b_2204300/、脚本 stage5b_revocable_replicate.py（首带脚本不改）；src/ 一字未改；本机时钟 17:0x–17:1x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1084–1085：Stage5 方向 (b) 可作废认证锚点驱动链自迭代原型，fit/val 带 2203900–2203999 fit60+val40 漂移 3 相位×100 步，判 `cert_anchor_hash_broken`",
))

EDITS.append((
    "docs_cursor: 1085（**1084+1085 = chain Stage5 方向 (b) 可作废认证锚点驱动链自迭代原型（scripts 层 CertChainLearner 包装器，fit/val 带 2203900–2203999 fit60+val40 漂移 3 相位×100 步）判 `cert_anchor_hash_broken`",
    "docs_cursor: 1087（**1086+1087 = chain Stage5b 方向 (b) C1 修复+独立带复现（scripts 层，fit/val 带 2204300–2204399 fit60+val40 漂移 3 相位×100 步，与首带 2203900 独立）判 `stage5b_direction_b_replicated` 全门过：C1 修复生效（锚点记 log 路径+C1 按日志名过滤消除首带跨命步号碰撞假红；但 anchor_total=0 空真——认证锚点 TTL3 过期后基本清空，C1 锚点解析验证力弱，核心正信号在 C2/C3/C5，如实记不夸大）、C2 17revocation（首带 14）、C3 cert_in_when=[]当纯 obs 在线=离线 7155 可重放、C5 21accept+598rollback（首带 20/295）、C0/C4/C6/零漂移过；链 15claim errors2127 correct7155。**方向 (b) 核心机制两带复现确立（硬规则3）：可作废认证（锚点过期→support 失效→revocation）+ 可重放因果链（when 纯 obs）+ 自迭代（revise）三者合流跨带实证，是「真正因果论 RSI 框架」关键设计、与神经黑箱 AGI 根本区别。论文素材成熟（方向 b 设计+张力化解+两带复现是可发表贡献）。下一步：①加强 C1 锚点验证（过期前快照/历史锚点计数）；②replay 漂移支持（src/replay.py，owner blocking⑭）；③漂移因果链过拟合（C5 真链 errors 高）新预注册攻；④论文素材整理。主线仍待 owner 采纳意向**）。**前班摘要保留如下**：1084+1085 = chain Stage5 方向 (b) 可作废认证锚点驱动链自迭代原型（scripts 层 CertChainLearner 包装器，fit/val 带 2203900–2203999 fit60+val40 漂移 3 相位×100 步）判 `cert_anchor_hash_broken`",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
    "；**2204300–2204399（docs/1086/1087 Stage5b 方向 b 复现 fit/val 带，2026-11-13，fit60+val40 漂移 3 相位 100 命，results/stage5b_revocable_2204300_20261113.json + logs/stage5b_2204300/；开轮前 Python 精确核验空闲 non-hash=0；零漂移临时目录 logs/stage5b_2204300_zerodrift/）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
))

EDITS.append((
    "next_chain: **Stage5 方向 (b) 核心机制跑通（docs/1084/1085，判 `cert_anchor_hash_broken` 但 C2/C3/C5/C6 全过）",
    "next_chain: **Stage5b 方向 (b) 两带复现确立（docs/1086/1087，判 `stage5b_direction_b_replicated` 全门过）：可作废认证锚点驱动链自迭代 + 可重放保持（when 纯 obs）+ 17revocation + 21accept/598rollback，核心机制跨带确立（硬规则3）。C1 修复但 anchor_total=0 空真（验证力弱待加强）。架构核心设计（可作废认证+可重放因果链+自迭代合流）已两带实证，论文素材成熟。下一步最高价值=① 加强 C1 锚点验证（过期前快照/历史锚点计数，scripts 层新预注册）；② 漂移因果链过拟合（C5 真链 errors2127 高）攻学习机制（新预注册）；③ replay 漂移支持（src/replay.py，owner blocking⑭）写建议文档；④ 论文素材整理（方向 b 设计+张力化解+两带复现，架构为主论文顺带）。主线仍待 owner 采纳意向（K_B=1/v0.15）。**前情：**Stage5 方向 (b) 核心机制跑通（docs/1084/1085，判 `cert_anchor_hash_broken` 但 C2/C3/C5/C6 全过）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")