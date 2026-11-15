"""One-off state updater: docs/1060-1061 (Stage3). Exact uniqueness-asserted
replacements on auto-state-agi.md ONLY. Run once."""
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
P = "auto-state-agi.md"
s = open(P, encoding="utf-8").read()

old_head = "docs_cursor: 1059（**1058+1059 = Stage2 v0.6 接主线 harness"
new_head = (
    "docs_cursor: 1061（**1060+1061 = Stage3 认证约束 hybrid（CertifiedCuriosityAgent，scripts 层默认关闭，"
    "带 2200200–2200299 n=100，800 命）判 `hybrid_unsound_refuted`：hyb 违例 43/83 比不作废 131/468 减少 67%/82%"
    "（作废有效）但仍不健全（检测滞后，违例集中在换世界后 105–122/171–233 步，中位作废仅 1 次）；"
    "存活零增益（sparse_8 −1pp/short6 −2pp 均 undecided，sparse_8 有空间 oracle+22pp）；C0 默认分支逐位、零漂移 5/5；"
    "产物 results/stage3_hybrid_2200200_20261113.json、脚本 certified_curiosity_agent.py + stage3_hybrid_run.py。"
    "**Stage3 收窄靶点：漂移检测速度（K=3 攒证据滞后）；认证价值不在纠正强决策层（边际≈0）而在可审计+可作废；"
    "RSI 闭环核心=带有效期、可快速作废的认证链。Stage3b 方向：认证 TTL/快速作废先验健全性再谈存活**）。"
    "**前班摘要保留如下**：1058+1059 = Stage2 v0.6 接主线 harness"
)
assert s.count(old_head) == 1, f"head count {s.count(old_head)}"
s = s.replace(old_head, new_head)

old_chain = "**2200040–2200099（docs/1058/1059 Stage2 v0.6 接主线，2026-11-13，60 种子三相位 ~1020 命，"
new_chain = (
    "**2200200–2200299（docs/1060/1061 Stage3 认证约束 hybrid，2026-11-13，100 种子三相位 800 命，"
    "results/stage3_hybrid_2200200_20261113.json；避开 1010 已占 2200100–2200199，开轮前 grep 核实）**；"
    "**2200040–2200099（docs/1058/1059 Stage2 v0.6 接主线，2026-11-13，60 种子三相位 ~1020 命，"
)
assert s.count(old_chain) == 1, f"chain count {s.count(old_chain)}"
s = s.replace(old_chain, new_chain)

open(P, "w", encoding="utf-8").write(s)
print("OK: docs_cursor -> 1061, band_chain +2200200 registered")