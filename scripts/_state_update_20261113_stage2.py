"""One-off state updater: docs/1058-1059 (Stage2). Exact uniqueness-asserted
replacements on auto-state-agi.md ONLY. Run once."""
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
P = "auto-state-agi.md"
s = open(P, encoding="utf-8").read()

old_head = "docs_cursor: 1057（**1054+1055 = K_B=1 独立带复现轮"
new_head = (
    "docs_cursor: 1059（**1058+1059 = Stage2 v0.6 接主线 harness（带 2200040–2200099，n=60，~1020 命）"
    "判 `drift_breaks_certification_reset_repairs`：携带认证信念跨换世界不健全"
    "（sparse_8 61 违例/short6 213 违例），换世界清信念则 0 违例且存活大幅回升"
    "（short6 0.033→0.60）；静态全族 no_headroom（短视 oracle 反而低于 v0.15 −11.7~−45pp，硬规则10）；"
    "v0.6 朴素决策层存活全面低于 v0.15（−18~−40pp，只描述不判）；零漂移 5/5；"
    "产物 results/stage2_v06_2200040_20261113.json、脚本 scripts/stage2_v06_survival.py；src/ 一字未改。"
    "**RSI 合流方向已测明：认证必须可作废（漂移检测→作废过期链→重认）；认证≠决策，Stage3 应把认证作为约束接进 "
    "CuriosityAgent 强决策层而非替换；链继承有有效期（世界变即截断重认）**。**前班摘要保留如下**："
    "1054+1055 = K_B=1 独立带复现轮"
)
assert s.count(old_head) == 1, f"head count {s.count(old_head)}"
s = s.replace(old_head, new_head)

old_chain = "**2200020–2200039（docs/1056/1057 因果认证 v0.6 试点，2026-11-13，20 世界，"
new_chain = (
    "**2200040–2200099（docs/1058/1059 Stage2 v0.6 接主线，2026-11-13，60 种子三相位 ~1020 命，"
    "results/stage2_v06_2200040_20261113.json；开轮前 grep 核实空闲）**；"
    "**2200020–2200039（docs/1056/1057 因果认证 v0.6 试点，2026-11-13，20 世界，"
)
assert s.count(old_chain) == 1, f"chain count {s.count(old_chain)}"
s = s.replace(old_chain, new_chain)

open(P, "w", encoding="utf-8").write(s)
print("OK: docs_cursor -> 1059, band_chain +2200040 registered")