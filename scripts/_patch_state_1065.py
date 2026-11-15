"""One-shot bounded state patch for docs/1065 round (auto-state-agi.md).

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

# 1. last_run
EDITS.append((
    "last_run: 2026-11-13 下午班次（docs/1062–1063：Stage3b 认证 TTL+矛盾即时作废，带 2200300–2200399 主带 n=100 + 2200400–2200419 T 子块 n=20，1880 命，判 `soundness_restored_partial`",
    "last_run: 2026-11-13 下午班续（docs/1064–1065：Stage3b 独立带复现，带 2200600–2200699 主带 n=100 + 2200700–2200719 T 子块 n=20，1280 命，判 `replication_failed`——首带「即时作废单独修复健全性/TTL 零边际」未跨带复现：新带 sparse_8 eid_only 仍 26 违例、ttl25_eid 5 违例（首带均 0），short6 两臂仍 0/0；hyb_ref 新带 27/34 违例 G-fidelity 过（非装置故障）；机制修正=即时作废只清重观测大位移 eid，TTL 清未重观测/小位移（26→5 非冗余）但 25 步窗漏早期违例；C0 逐位、G-retain/G-quiet 过、零漂移 5/5；产物 results/stage3b_replicate_2200600_20261113.json、脚本 stage3b_replicate_run.py（cert_ttl_agent.py 未改）；src/ 一字未改；本机时钟 13:1x–13:2x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1062–1063：Stage3b 认证 TTL+矛盾即时作废，带 2200300–2200399 主带 n=100 + 2200400–2200419 T 子块 n=20，1880 命，判 `soundness_restored_partial`",
))

# 2. docs_cursor bump + prepend summary
EDITS.append((
    "docs_cursor: 1063（**1062+1063 = Stage3b 认证 TTL+矛盾即时作废（CertTTLAgent，scripts 层默认关闭，主带 2200300–2200399 n=100 + T 子块 2200400–2200419 n=20，1880 命）判 `soundness_restored_partial`",
    "docs_cursor: 1065（**1064+1065 = Stage3b 独立带复现（复用 CertTTLAgent 机制冻结，主带 2200600–2200699 n=100 + T 子块 2200700–2200719 n=20，1280 命）判 `replication_failed`：首带「即时作废 K=1 单独修复健全性、TTL 零边际」未跨带复现——新带 sparse_8 eid_only 26 违例/ttl25_eid 5 违例（首带均 0），short6 两臂仍 0/0；hyb_ref 新带 27/34（G-fidelity 过，非装置故障）；C0 逐位、G-retain 1.0–1.016、G-quiet 静界 0 误作废、零漂移 5/5；存活零增益只描述。**机制修正（不改 1063 原文）：即时作废只清「被重观测且残差>2.0」的 eid，对「未重观测/小位移」过期资源无能为力（sparse_8 半径 2.5 视野小暴露盲区，short6 半径 6.0 覆盖全）；TTL 补这部分（26→5）非冗余，但 TTL25 仍漏换世界后 5–24 步早期违例。正确图景=即时作废+TTL 互补两者都需要，当前 TTL25 不够短，健全性未确立。下一步：TTL 短档穷举{3,5,10,15}+即时作废找 0 违例且主张保留≥50% 档（新预注册新带，静界代价要测），或放宽即时作废触发；健全性确立前不接 ChainLearner 闭环**）。**前班摘要保留如下**：1062+1063 = Stage3b 认证 TTL+矛盾即时作废（CertTTLAgent，scripts 层默认关闭，主带 2200300–2200399 n=100 + T 子块 2200400–2200419 n=20，1880 命）判 `soundness_restored_partial`",
))

# 3. band_chain register new bands
EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，开轮前必核）",
    "；**2200600–2200699（docs/1064/1065 Stage3b 独立带复现主带，2026-11-13，100 种子三相位 1200 命，results/stage3b_replicate_2200600_20261113.json；开轮前 grep 核实空闲）**；**2200700–2200719（docs/1064/1065 Stage3b 复现 T 子块，2026-11-13，20 种子静态 80 命，同产物；开轮前 grep 核实空闲）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，开轮前必核）",
))

# 4. next_chain prepend replication status
EDITS.append((
    "next_chain: **Stage3b 已把健全性修复（docs/1062/1063，判 `soundness_restored_partial`，单带）：矛盾即时作废 K=1 两族违例 0/0、主张保留≈100%、静界 0 误作废；TTL 单独不够且零边际。下一步最高价值=① 独立带复现 eid_only/ttl25_eid 的 0 违例以确立健全性（硬规则3，新预注册新带）；② 把可快速精准作废的认证链接回 ChainLearner 候选→独立验证→回滚闭环（Stage3 四件：哈希链锚点/空间谓词/fit-validation 切分/序列化）；③ TTL 兜底价值在「资源长期不重观测」世界另测。动 src/ 前须 owner 指定单一 owner（blocking⑭）。",
    "next_chain: **Stage3b 独立带复现失败（docs/1064/1065，判 `replication_failed`）：首带「即时作废单独修复健全性/TTL 零边际」未跨带复现——新带 sparse_8 eid_only 26 违例/ttl25_eid 5（首带均 0），short6 两臂仍 0/0。机制修正：即时作废只清重观测大位移 eid，TTL 清未重观测/小位移（26→5 非冗余）但 TTL25 漏早期违例；即时作废+TTL 互补两者都需要，健全性未确立。下一步最高价值=① TTL 短档穷举{3,5,10,15}+即时作废，找两族 0 违例且主张保留≥50% 的档位（新预注册新带，静界主张保留代价要测）；或放宽即时作废触发（残差阈值<2.0/换世界首次重观测即作废，T 协议门把关误作废）；② 健全性确立后再把认证链接回 ChainLearner 候选→独立验证→回滚闭环（Stage3 四件：哈希链锚点/空间谓词/fit-validation 切分/序列化）；③ 动 src/ 前须 owner 指定单一 owner（blocking⑭）。",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 4 anchors replaced (last_run / docs_cursor / band_chain / next_chain)")