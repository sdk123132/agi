"""One-shot bounded state patch for docs/1063 round (auto-state-agi.md).

Replaces unique anchor substrings only; refuses if any anchor is not unique.
Does NOT rewrite the whole file from a preview.  Internal _-prefix script.
"""
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

EDITS = []

# 1. docs_cursor: bump 1061 -> 1063 and prepend this round summary
EDITS.append((
    "docs_cursor: 1061（**1060+1061 = Stage3 认证约束 hybrid（CertifiedCuriosityAgent，scripts 层默认关闭，带 2200200–2200299 n=100，800 命）判 `hybrid_unsound_refuted`",
    "docs_cursor: 1063（**1062+1063 = Stage3b 认证 TTL+矛盾即时作废（CertTTLAgent，scripts 层默认关闭，主带 2200300–2200399 n=100 + T 子块 2200400–2200419 n=20，1880 命）判 `soundness_restored_partial`：矛盾即时作废 K=1（重观测已知 eid 残差>2.0 即作废该 eid）单独把两族违例 34/52→0/0，主张保留≈100%（G-retain 0.995–1.017），静界 0 误作废（G-quiet）；TTL 单独不够（ttl_only 仍 5/30 违例，违例步 116–124/112–220 落在换世界后 TTL 窗）且在即时作废之上零边际（eid_only 与 ttl*_eid 违例全 0、主张量逐位同）；eid 局部作废≥global（主张 5060>5028/9776>9768）；存活零增益只描述（各臂 vs v015 全 undecided，sparse_8 有空间 oracle+22pp）；C0 逐位、G-replay 过（hyb_ref 34/52 vs 1061 43/83 ±50% 内）、零漂移 5/5；产物 results/stage3b_ttl_2200300_20261113.json、脚本 cert_ttl_agent.py + stage3b_ttl_run.py。**机制定论：修复健全性的是作废速度（K=3→K=1）不是 TTL；认证链核心=可快速精准作废（只作废被证伪的 eid）。下一步：独立带复现 0 违例确立健全性（硬规则3）→ 接回 ChainLearner 候选→验证→回滚闭环（Stage3 四件）；TTL 兜底价值须在「资源长期不重观测」世界另测**）。**前班摘要保留如下**：1060+1061 = Stage3 认证约束 hybrid（CertifiedCuriosityAgent，scripts 层默认关闭，带 2200200–2200299 n=100，800 命）判 `hybrid_unsound_refuted`",
))

# 2. band_chain: register the two new bands before the trailing 下一空窗 note
EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，开轮前必核）",
    "；**2200300–2200399（docs/1062/1063 Stage3b 主带，2026-11-13，100 种子三相位 1800 命，results/stage3b_ttl_2200300_20261113.json；开轮前 grep 核实空闲）**；**2200400–2200419（docs/1062/1063 Stage3b T 协议子块，2026-11-13，20 种子静态 80 命，同产物；开轮前 grep 核实空闲）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，开轮前必核）",
))

# 3. next_chain: prepend Stage3b status before the existing 下一步 note
EDITS.append((
    "next_chain: **⚠ chain 线「穷举关闭」证据已被审计动摇",
    "next_chain: **Stage3b 已把健全性修复（docs/1062/1063，判 `soundness_restored_partial`，单带）：矛盾即时作废 K=1 两族违例 0/0、主张保留≈100%、静界 0 误作废；TTL 单独不够且零边际。下一步最高价值=① 独立带复现 eid_only/ttl25_eid 的 0 违例以确立健全性（硬规则3，新预注册新带）；② 把可快速精准作废的认证链接回 ChainLearner 候选→独立验证→回滚闭环（Stage3 四件：哈希链锚点/空间谓词/fit-validation 切分/序列化）；③ TTL 兜底价值在「资源长期不重观测」世界另测。动 src/ 前须 owner 指定单一 owner（blocking⑭）。**⚠ chain 线「穷举关闭」证据已被审计动摇",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (docs_cursor / band_chain / next_chain)")