"""One-shot bounded state patch for docs/1085 round (auto-state-agi.md).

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
    "running: docs/1084 Stage5 方向b可作废认证锚点驱动链自迭代（chain，band_chain 2203900，2026-11-13 16:4x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续10（chain，docs/1082–1083：认证谓词可重放性诊断，纯离线零新带读 Stage4 产物+日志重建 transition，判 `cert_predicate_inert_confirmed`",
    "last_run: 2026-11-13 下午班续11（chain，docs/1084–1085：Stage5 方向 (b) 可作废认证锚点驱动链自迭代原型，fit/val 带 2203900–2203999 fit60+val40 漂移 3 相位×100 步，判 `cert_anchor_hash_broken`——C1 红根因是 scripts 层 cert_support 跨世界累积锚点管理 bug（anchor_bad 全 val 种子 step298、verify_bad=[]哈希链本身健全），非方向 (b) 机制缺陷；核心机制跑通：C2 过 14revocation（认证过期→claim 认证支持枯竭→降级重验）、C3 过 cert_in_when=[]当纯 obs 在线=离线 7814 可重放保持、C5 过 20accept+295rollback 自迭代闭环、C6 序列化过、C0/C4/零漂移过；链 11claim；产物 results/stage5_revocable_2203900_20261113.json + logs/stage5_2203900/、脚本 stage5_revocable_chain.py；src/ 一字未改；本机时钟 16:4x–16:5x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1082–1083：认证谓词可重放性诊断，纯离线零新带读 Stage4 产物+日志重建 transition，判 `cert_predicate_inert_confirmed`",
))

EDITS.append((
    "docs_cursor: 1083（**1082+1083 = chain 认证谓词可重放性诊断（纯离线零新带，读 Stage4 产物+日志重建 transition）判 `cert_predicate_inert_confirmed`",
    "docs_cursor: 1085（**1084+1085 = chain Stage5 方向 (b) 可作废认证锚点驱动链自迭代原型（scripts 层 CertChainLearner 包装器，fit/val 带 2203900–2203999 fit60+val40 漂移 3 相位×100 步）判 `cert_anchor_hash_broken`：C1 红根因=scripts 层 cert_support 跨 fit/val 累积残留锚点与 val 日志步号碰撞（anchor_bad 全 val 种子 step298、verify_bad=[]哈希链本身健全），非方向 (b) 机制缺陷。**核心机制跑通（架构核心张力化解实证）**：C2 过 14revocation（认证锚点 TTL3 过期/即时作废→依赖 claim 认证支持枯竭→降级需重验）、C3 过 cert_in_when=[]（when 全纯 obs 谓词，在线=离线 7814，可重放保持）、C5 过 20accept+295rollback（自迭代闭环被反例驱动）、C6 序列化重放一致、C0/C4/零漂移过；链 11claim errors805 correct7814。**方向 (b) 验证可行：可作废认证（锚点过期→support 失效→revise）+ 可重放因果链（when 纯 obs）+ 自迭代三者合流，化解 1083 核心张力，是「真正因果论 RSI 框架」关键设计、与神经黑箱 AGI 根本区别。下一步：①修 C1 锚点管理 bug（scripts 层 cert_support 按命隔离）；②独立带复现核心机制（硬规则3）；③论文素材待 C1 修复+复现后沉淀（方向 b 设计+张力化解是可发表贡献）。动 src/ 须 owner blocking⑭**）。**前班摘要保留如下**：1082+1083 = chain 认证谓词可重放性诊断（纯离线零新带，读 Stage4 产物+日志重建 transition）判 `cert_predicate_inert_confirmed`",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
    "；**2203900–2203999（docs/1084/1085 Stage5 方向 b 原型 fit/val 带，2026-11-13，fit60+val40 漂移 3 相位 100 命，results/stage5_revocable_2203900_20261113.json + logs/stage5_2203900/；开轮前 Python 精确核验空闲 non-hash=0，避开 2204000–2204099 l1_phase_b；零漂移临时目录 logs/stage5_2203900_zerodrift/）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
))

EDITS.append((
    "next_chain: **认证谓词根因诊断清楚（docs/1082/1083，判 `cert_predicate_inert_confirmed`）",
    "next_chain: **Stage5 方向 (b) 核心机制跑通（docs/1084/1085，判 `cert_anchor_hash_broken` 但 C2/C3/C5/C6 全过）：可作废认证锚点驱动链自迭代 + 可重放保持（when 纯 obs）+ 14revocation + 20accept/295rollback，架构核心张力化解实证。C1 红是 scripts 层 cert_support 跨世界锚点管理 bug（非机制缺陷）。下一步最高价值=① 修 C1 锚点管理 bug（scripts 层 cert_support 按命隔离/跨世界清理，新预注册）；② 独立带复现核心机制（硬规则3 确立方向 b）；③ 论文素材沉淀（方向 b 设计+可作废认证 vs 可重放张力化解是可发表贡献，待 C1 修复+复现后）；④ replay 漂移支持（src/replay.py，owner blocking⑭）写建议文档。主线仍待 owner 采纳意向。架构「没人做过」核心设计已验证可行，距完整确立差 C1 修复+独立带复现。**前情：**认证谓词根因诊断清楚（docs/1082/1083，判 `cert_predicate_inert_confirmed`）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")