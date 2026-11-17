"""One-shot auto-state update for docs/1608 + 1610 (assert count==1 per anchor)."""
from pathlib import Path

P = Path("auto-state-agi.md")
s = P.read_text(encoding="utf-8")

# 1) docs_cursor: prepend this shift's record, keep the old text intact.
old_head = "docs_cursor: **1606（"
new_head = (
    "docs_cursor: **1610（2026-11-17 上午千问班：owner 直接指示「嗯，然后开始src」⇒ "
    "**1609 预注册 + 1610 结果：W5C per-resource 认证账正式进 src，判 S1_adopted**"
    "（`src/viability_agi/chain/mechanism.py` 新增默认关 `PER_RESOURCE_GATE=False` + "
    "`_edge_key(base,eid)` + `gate_edges(params,eid=None)` 缺账回退**先验非全局** + "
    "`resource_gate` flag 开时传 target.entity_id；**六契约锁 L1–L6 + 变异自检 7 passed**"
    "（L1 对改前基准 36 例逐位、L3 切除 1585 污染见证、L4 回退先验、变异 M1/M2 均被检出⇒锁非恒真）；"
    "**全量 pytest exit 0 零回归**；门禁 9 项 5 绿 4 红**全为已知项无新红**"
    "（registered artifacts 唯一 CHANGED=perturbations.py CRLF；**mechanism.py 不在 41641 条冻结清单内⇒无需重冻**）；"
    "语义锚三项见证全过（A 全局账误认证复现 / B per-resource 切除 / C 自身证据仍认证非弃权）；"
    "**两处测试夹具自伤已披露并修**（L1 anchor log 名不一致、L6 未给 miss 账；"
    "顺带查明既有行为：无 miss 账时边界经 Param.value() 回退 0.0，非本 flag 引入）；"
    "**合成扫格投降比 0.609 已诚实定性为构造物性质、不可与 1587 的 1.008 相比**（只建模向上污染通道）。"
    "**默认值仍 False，基线未切换**；src chain 开 flag 的存活实测未做。"
    "另 **1608 结果：W5F σ=0.10 扩展网格判 W5F_n12_strict_two**——"
    "旗舰格 strict 在 σ=0.10 **失守**（flagship_strict_bands=0，仅 J2 两带），"
    "但 **n=12 × b{0.30,0.35,0.40} × k{1.0,1.5,1.75,2.0,2.5,3.0} 共 18 格两带共同 strict**"
    "（common_strict_variant 51 格，ext_growth=True）；两新带 F 2452000-2454999 / G 2455000-2457999 "
    "各 2700 命共 5400，**与 W5E 的 2440000-2445999 无重叠已逐产物核对**；"
    "池化 96676 认证 364 wrong CP 上界 0.0041056；**F 带基线 wrong 193→193 零改善、G 带 196→171**"
    "（⇒per-resource 在 σ=0.10 基线格并非一致降错，不得顺延 σ=0.05 战绩）；"
    "九变异全过（T0 1562 锚 bad=0 / T1 双臂 5400 命 bad=0 / T4 全量 96676 opps 零违例 / T9 未改 src）；"
    "H8 判词树 all_reachable。**n=12 能量代价真实、未证优于旗舰格**；σ=0.2 仍未测。"
    "产物 results/perres_gate_baseline_1609.json、results/perres_src_anchor_1609.json、"
    "results/d7_w5f_sigma010_ext_1607.json；新增 tests/test_per_resource_gate_contract.py。"
    "文档敏感门本件落盘后重跑：doc numbers ALL CONSISTENT、avoidable gaps 1600+ 段 5 份全 ok "
    "**零新增违例**（90 违例全历史缺行待 owner）。**前班记录保留如下**：1606（"
)
assert s.count(old_head) == 1, ("docs_cursor anchor", s.count(old_head))
s = s.replace(old_head, new_head, 1)

# 2) band_cursor: register the W5F bands consumed this shift.
old_band = "band_cursor: **2026-11-17 08:3x 本班新带消耗登记"
new_band = (
    "band_cursor: **2026-11-17 10:xx 千问班核对登记：W5F（docs/1607/1608）实跑消耗 "
    "2452000-2454999（带 F）+ 2455000-2457999（带 G）各 2700 命共 5400 命，"
    "产物 results/d7_w5f_sigma010_ext_1607.json；与 W5E 的 2440000-2445999 无重叠（已逐产物核 per_band.ranges）。"
    "docs/1609/1610 的 src 采纳**零新带消耗**（契约与语义锚为构造性断言，非抽样实验）。"
    "**前班登记保留如下**：2026-11-17 08:3x 本班新带消耗登记"
)
assert s.count(old_band) == 1, ("band_cursor anchor", s.count(old_band))
s = s.replace(old_band, new_band, 1)

# 3) running: no experiment in flight now.
old_run = "running: （无在跑实验。"
new_run = (
    "running: （无在跑实验。2026-11-17 10:xx 千问班收口：W5F 已终态判 W5F_n12_strict_two（docs/1608）；"
    "src 采纳已终态判 S1_adopted（docs/1610，默认仍关）；全量 pytest exit 0；"
    "run_all_gates --strict 5 绿 4 红全已知。"
    "**下一步属 owner 决策**：①是否把 PER_RESOURCE_GATE 默认改 True（需主线装置实测，本轮未测）"
    "②σ=0.2 是否开测（须先核 n=12 能量代价）③n=12 与旗舰格能量-健全性权衡定量化（1608 留的缺口）。"
    "**前班终态记录保留如下**："
)
assert s.count(old_run) == 1, ("running anchor", s.count(old_run))
s = s.replace(old_run, new_run, 1)

P.write_text(s, encoding="utf-8")
print("auto-state updated: docs_cursor -> 1610, band_cursor + running registered")