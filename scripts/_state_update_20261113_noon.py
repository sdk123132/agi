"""One-off state-file updater for the 2026-11-13 noon shift (docs/1054-1057).

The docs_cursor line is ~38KB (exceeds Read's per-line cap), so Edit cannot
target it. This script does exact, uniqueness-asserted string replacements on
auto-state-agi.md ONLY. No other file is touched. Run once, then it is inert.
"""
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
P = "auto-state-agi.md"
s = open(P, encoding="utf-8").read()

# 1) docs_cursor head: bump 1053 -> 1057 and prepend this shift's summary.
old_head = "docs_cursor: 1053（**1051+1052+1053 = 捕获缺口机制诊断 → K_B 阈值穷举轮"
new_head = (
    "docs_cursor: 1057（**1054+1055 = K_B=1 独立带复现轮（新带 5500000，n=1500，27000 命）"
    "判 `kb1_positive_sparse8_only_recorded`：sparse_8 第二带 ΔΔ=+3.0pp[+1.48,+4.52]、"
    "两带池化 +2.67pp[+1.62,+3.72] 排 0；short6 第二带 +0.27pp[−1.03,+1.56] 未复现"
    "（首带 +2.20pp）⇒ 按冻结判词树不宣称两族确立；静界 T 协议 12000 命总开火 0、"
    "C0 704/704 逐位、零漂移 40/40；产物 results/kb1054_*.json、脚本 scripts/kb1054_*.py**。"
    "**1056+1057 = chain 因果认证框架 v0.6 试点（带 2200020–2200039，20 世界）判 "
    "`in_channel_opened_pilot`：IN 内接/OUT 外切双域 + 主动透镜干预，182 次 certified IN"
    "（全部双咬中透镜支撑）+ 3125 次 OUT、健全性 3307 主张 0 违例、变异 M1/M2′/M4′ 各 "
    "146/711/324 违例（反恒真）、透镜分离 60/67 达标、零漂移 5/5；解除 docs/1010"
    "「n_cert_in≡0 几何必然」；存活 D6 0.30 < D 0.45 < C 0.60 只描述不判（n=20 不可判）；"
    "第二咬落空 58%、透镜面积收缩中位仅 1.0065× 如实记账；产物 "
    "results/chain_v06_pilot_2200020_20261113.json、脚本 scripts/causal_cert_v06.py + "
    "_chain_v06_pilot.py；src/ 一字未改**。**前班 1051–1053 摘要保留如下**："
    "1051+1052+1053 = 捕获缺口机制诊断 → K_B 阈值穷举轮"
)
assert s.count(old_head) == 1, f"head anchor count {s.count(old_head)}"
s = s.replace(old_head, new_head)

# 2) band_algorithm: register the 5500000 consumption before the next-free note.
old_band = "**下一未分配空窗：offset +5500000**（5500000–5500979 + 5550000–5550079；未核实，下线开轮前必核）。"
new_band = (
    "**+5500000 已消耗（docs/1054/1055 K_B=1 独立带复现轮，2026-11-13：单段 stride 1500 "
    "n=1500，实占 5500000–5504499（4500 raw = 1500 命 × 3 相位）+ 静态子块 5504500–5504699"
    "（200 数）；27000 命 + 静态 400 命；5504700–5509999 保留未消耗；凭据 "
    "results/kb1054_main.json 的 band_segment/consumed_seed_blocks）**；"
    "**下一未分配空窗：offset +5600000**（5600000–5600979 + 5650000–5650079；未核实，下线开轮前必核）。"
)
assert s.count(old_band) == 1, f"band anchor count {s.count(old_band)}"
s = s.replace(old_band, new_band)

# 3) band_chain: register the v0.6 pilot band 2200020-2200039.
old_chain = "下一空窗 2197000 起（2197000–2199999 未用）"
new_chain = (
    "**2200020–2200039（docs/1056/1057 因果认证 v0.6 试点，2026-11-13，20 世界，"
    "results/chain_v06_pilot_2200020_20261113.json；开轮前 grep 核实空闲）**；"
    "下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，"
    "2202000 段被 l1_phase_* 占用，开轮前必核）"
)
assert s.count(old_chain) == 1, f"chain anchor count {s.count(old_chain)}"
s = s.replace(old_chain, new_chain)

open(P, "w", encoding="utf-8").write(s)
print("OK: docs_cursor -> 1057, band_algorithm +5500000 registered, band_chain +2200020 registered")