# -*- coding: utf-8 -*-
"""A2 战线：未覆盖预注册判词树 → H8 case 编码（2026-11-17 夜班）。

纪律：只读仓库；case 全部由本脚本内联定义（不改任何现有文件）。
三个已知病理先例（docs/1010 恒假门 / 1066 恒假分支 / 994 恒真）的形状被用作
正例对照（positive control）：更正预注册文档引用的「原缺陷判据」编码后期望 RED。
每个 case 携带 instance（文档原句出处）与 expected；expected 写的是
「判据按文档声明域是否可达」的诚实预判，不是期望检测器放水。
"""
from __future__ import annotations

RATE = lambda: {"kind": "interval", "lo": 0.0, "hi": 1.0}

def V(name, dom, prov):
    return {"name": name, "domain": dom, "provenance": prov}

CASES: list[dict] = []

# ---------------------------------------------------------------- 正例对照组
# docs/1418 §四 原判词树（缺陷由 docs/1419 §一 记载：X4 前置于 X3，且 raw_in=0 时
# force_out 必然全同 ⇒ X4 必然先命中 ⇒ X3 在它设计要接住的世界里不可达）
CASES.append({
    "criterion_id": "pc_1418_x3_shadowed_by_x4",
    "doc": "1418(经1419记载)",
    "instance": "docs/1418 §四 判词序 1.X4_device_error(总claim=0 或 force_out 全同) → 2.X3_no_dose(raw_in=0)；1419 §一：『当 raw_in = 0 时它必然无剂量、必然全同』",
    "variables": [
        V("raw_in", {"kind": "interval", "lo": 0, "hi": 5000}, "base 真实 IN 总数（X3 判据对象）"),
        V("total", {"kind": "interval", "lo": 0, "hi": 5000}, "base 总 claim 数"),
        V("same", {"kind": "enum", "values": [0, 1]}, "force_out 臂与 base 动作逐位全同（1=全同）"),
    ],
    "preconditions": ["raw_in > 0 or same == 1"],
    "precondition_provenance": ["冻结机制事实（1419 §一）：raw_in=0 ⇒ force_out 无剂量可施加 ⇒ 动作必然全同。写成析取等价式"],
    "confirm_branch": "total > 0 and same == 0 and raw_in == 0",
    "branch_provenance": "X3 在判词序中排在 X4 之后，其可达性 = X3 条件 ∧ 非(X4 条件)。",
    "expected": "unreachable_always_false",
    "expected_rationale": "1066 同构正例对照：precondition 蕴含 same==1 当 raw_in==0，分支要求 same==0",
})

CASES.append({
    "criterion_id": "pc_1418_x1_core_reachable",
    "doc": "1418(经1419记载)",
    "instance": "docs/1418 §四 3.X1_exit_confirmed：force_amb 与 base 至少一命动作序列不同",
    "variables": [
        V("raw_in", {"kind": "interval", "lo": 0, "hi": 5000}, "base 真实 IN 总数"),
        V("total", {"kind": "interval", "lo": 0, "hi": 5000}, "base 总 claim 数"),
        V("ambdiff", {"kind": "enum", "values": [0, 1]}, "force_amb 臂与 base 存在动作差异（1=有差异）"),
    ],
    "preconditions": [],
    "precondition_provenance": [],
    "confirm_branch": "total > 0 and raw_in > 0 and ambdiff == 1",
    "branch_provenance": "X1 核心（排除 X3 世界）：有 IN 且 force_amb 有差异。",
    "expected": "healthy_reachable",
})

# docs/1419 修正后判词树（判别力臂改用 OUT 通道，剂量与 raw_in 无关）
CASES.append({
    "criterion_id": "x3_reachable_after_outarm_fix",
    "doc": "1419",
    "instance": "docs/1419 §二 修正一：判别力臂改用 OUT 通道（有剂量，试跑实测 444 条）",
    "variables": [
        V("raw_in", {"kind": "interval", "lo": 0, "hi": 5000}, "base 真实 IN 总数"),
        V("total", {"kind": "interval", "lo": 0, "hi": 5000}, "base 总 claim 数"),
        V("same", {"kind": "enum", "values": [0, 1]}, "OUT 判别力臂与 base 全同（1=全同）"),
        V("out_dose", {"kind": "interval", "lo": 1, "hi": 5000}, "OUT 通道剂量（试跑 444，与 raw_in 无关）"),
    ],
    "preconditions": [],
    "precondition_provenance": [],
    "confirm_branch": "total > 0 and same == 0 and raw_in == 0",
    "branch_provenance": "修正后 X3（raw_in=0）必须可达——判别力臂有独立剂量，『无 IN』不再被误报为装置错误。",
    "expected": "healthy_reachable",
})

CASES.append({
    "criterion_id": "x4_reachable_after_fix",
    "doc": "1419",
    "instance": "docs/1419 §二 1.X4_device_error：base 总 claim 数 = 0 或判别力臂全同",
    "variables": [
        V("total", {"kind": "interval", "lo": 0, "hi": 5000}, "base 总 claim 数"),
        V("same", {"kind": "enum", "values": [0, 1]}, "OUT 判别力臂全同"),
    ],
    "preconditions": [],
    "precondition_provenance": [],
    "confirm_branch": "total == 0 or same == 1",
    "branch_provenance": "X4 自身可达（total=0 世界）。",
    "expected": "healthy_reachable",
})

# docs/1421 首版判词序（缺陷由 docs/1422 §一 记载：U4 的『判别力臂自身无剂量』前置于 U3，
# 而两族 IN 判别力臂 dose 依赖 IN ⇒ dose=0 时判别力臂剂量必 0 ⇒ U4 结构性遮蔽 U3）
CASES.append({
    "criterion_id": "pc_1421_u3_shadowed_by_u4",
    "doc": "1421(经1422记载)",
    "instance": "docs/1422 §一：『U4 的条件之一写成「判别力臂自身无剂量」，并放在 U3 之前』+『dose(IN)=0 时判别力臂剂量必然也是 0 ⇒ U4 结构性遮蔽 U3』",
    "variables": [
        V("dose", {"kind": "interval", "lo": 0, "hi": 5000}, "IN 通道剂量（U3 判据对象）"),
        V("total", {"kind": "interval", "lo": 0, "hi": 5000}, "总 claim 数（U4 第一条款）"),
        V("discrim", {"kind": "interval", "lo": 0, "hi": 5000}, "判别力臂剂量（与 dose 同通道）"),
    ],
    "preconditions": ["dose > 0 or discrim == 0"],
    "precondition_provenance": ["冻结机制事实（1422 §一）：dose=0 ⇒ 判别力臂（IN→OUT 同通道）剂量必然 0。析取等价式"],
    "confirm_branch": "dose == 0 and total > 0 and discrim > 0",
    "branch_provenance": "U3（dose==0 无对象可改）在首版判词序下的可达性 = U3 条件 ∧ 非(U4 条件)。",
    "expected": "unreachable_always_false",
    "expected_rationale": "1066 同构正例对照",
})

# docs/1422 修正后判词序（判别力臂条件后置于 U3）
CASES.append({
    "criterion_id": "u3_reachable_after_reorder_s7",
    "doc": "1422",
    "instance": "docs/1422 §二 修正判词序 1.U4(total==0/缺读数) → 2.U3(dose==0) → 3.U4(dose>0 但判别力臂剂量==0)；§三 S7_dose0_discrim_also0",
    "variables": [
        V("dose", {"kind": "interval", "lo": 0, "hi": 5000}, "IN 通道剂量"),
        V("total", {"kind": "interval", "lo": 0, "hi": 5000}, "总 claim 数"),
        V("discrim", {"kind": "interval", "lo": 0, "hi": 5000}, "判别力臂剂量"),
    ],
    "preconditions": [],
    "precondition_provenance": [],
    "confirm_branch": "dose == 0 and total > 0",
    "branch_provenance": "修正后 U3 可达性（S7 世界：dose=0, discrim=0, total=500 ⇒ 判 U3 而非 U4）。",
    "expected": "healthy_reachable",
})

CASES.append({
    "criterion_id": "u4_still_reachable_after_reorder_s8",
    "doc": "1422",
    "instance": "docs/1422 §三 S8_dose_pos_discrim0：dose>0 但判别力臂剂量 0 ⇒ U4（验证后置后 U4 仍可达）",
    "variables": [
        V("dose", {"kind": "interval", "lo": 0, "hi": 5000}, "IN 通道剂量"),
        V("total", {"kind": "interval", "lo": 0, "hi": 5000}, "总 claim 数"),
        V("discrim", {"kind": "interval", "lo": 0, "hi": 5000}, "判别力臂剂量"),
    ],
    "preconditions": [],
    "precondition_provenance": [],
    "confirm_branch": "dose > 0 and discrim == 0 and total > 0",
    "branch_provenance": "修正后第三位 U4 分支可达性。",
    "expected": "healthy_reachable",
})

# docs/1432 修正后判词树（C5 先查健全性再归因；C2 非恒假由 W2 保证）
CASES.append({
    "criterion_id": "c5_polygon_unsound_reachable",
    "doc": "1432",
    "instance": "docs/1432 §二 3.C5_polygon_unsound：missed_base>0 ∧ 内接档下降≥50% ∧ n_unsound_in(内接)>n_unsound_in(base)",
    "variables": [
        V("missed_base", {"kind": "interval", "lo": 0, "hi": 5000}, "base 档 missed 数"),
        V("missed_geom", {"kind": "interval", "lo": 0, "hi": 5000}, "内接档 missed 数"),
        V("unsound_base", {"kind": "interval", "lo": 0, "hi": 5000}, "base 误认证数"),
        V("unsound_geom", {"kind": "interval", "lo": 0, "hi": 5000}, "内接档误认证数"),
    ],
    "preconditions": [],
    "precondition_provenance": [],
    "confirm_branch": "missed_base > 0 and 2 * missed_geom <= missed_base and unsound_geom > unsound_base",
    "branch_provenance": "C5 全条件（W1 变异世界：missed 100→10、unsound 0→5）。",
    "expected": "healthy_reachable",
})

CASES.append({
    "criterion_id": "c2_cost_from_polygon_reachable",
    "doc": "1432",
    "instance": "docs/1432 §二 4.C2_cost_from_polygon：下降≥50% 且误认证不增（W2 保证 C2 非死分支）",
    "variables": [
        V("missed_base", {"kind": "interval", "lo": 0, "hi": 5000}, "base 档 missed 数"),
        V("missed_geom", {"kind": "interval", "lo": 0, "hi": 5000}, "内接档 missed 数"),
        V("unsound_base", {"kind": "interval", "lo": 0, "hi": 5000}, "base 误认证数"),
        V("unsound_geom", {"kind": "interval", "lo": 0, "hi": 5000}, "内接档误认证数"),
    ],
    "preconditions": [],
    "precondition_provenance": [],
    "confirm_branch": "missed_base > 0 and 2 * missed_geom <= missed_base and unsound_geom <= unsound_base",
    "branch_provenance": "C2 全条件（W2 世界：missed 100→10、unsound 0→0）。",
    "expected": "healthy_reachable",
})

# docs/1437 §五 原 G-width「精确相等」判据（缺陷由 docs/1438 §一 记载：两次舍入使逐位相等
# 不可能，实测 31/160 命不等、最大 2 ULP）。检测器精确有理算术类内该判据是恒等式；
# 其真实失效模式（浮点舍入）在本判据类之外——本 case 是类边界演示，非新病理。
CASES.append({
    "criterion_id": "pc_1437_width_exact_equality_identity",
    "doc": "1437(经1438记载)",
    "instance": "docs/1437 §五：matched 宽度与 learned 宽度『逐命精确相等（差 0，不引入容差）』；1438 §一：w=hi−lo、mlo=r0−w/2、mhi=r0+w/2 ⇒ 差 1–2 ULP 是浮点必然",
    "variables": [
        V("r0", {"kind": "interval", "lo": 0.1, "hi": 2.0}, "查询参考半径（自由）"),
        V("w", {"kind": "interval", "lo": 0.001, "hi": 6.0}, "learned 档宽度"),
        V("mlo", {"kind": "interval", "lo": -1.0, "hi": 7.0}, "matched 档下界"),
        V("mhi", {"kind": "interval", "lo": -1.0, "hi": 7.0}, "matched 档上界"),
    ],
    "preconditions": [
        "mhi - r0 - w / 2 <= 0", "mhi - r0 - w / 2 >= 0",
        "mlo - r0 + w / 2 <= 0", "mlo - r0 + w / 2 >= 0",
    ],
    "precondition_provenance": ["matched 重算定义 mhi=r0+w/2（等式拆双不等式，1369 先例）", "同上另一侧", "mlo=r0−w/2 上侧", "mlo=r0−w/2 下侧"],
    "confirm_branch": "mhi - mlo - w == 0",
    "branch_provenance": "G-width 精确相等核验在精确算术下的形式。",
    "expected": "tautology_always_true",
    "expected_rationale": "类边界演示：精确有理算术下 (r0+w/2)−(r0−w/2)≡w 恒成立——判据在检测器类内无判别力；其真实失效（2 ULP 舍入）在类外，如实记 out_of_scope 注记，不计入新病理",
})

# docs/1438 修正后 M5 方向分裂判词
CASES.append({
    "criterion_id": "m5_direction_split_reachable",
    "doc": "1438",
    "instance": "docs/1438 §三 3.M5_direction_split：M1 证据集与 M2 证据集同时非空",
    "variables": [
        V("n_m1", {"kind": "interval", "lo": 0, "hi": 500}, "M1 证据 Δ 个数"),
        V("n_m2", {"kind": "interval", "lo": 0, "hi": 500}, "M2 证据 Δ 个数"),
    ],
    "preconditions": [],
    "precondition_provenance": [],
    "confirm_branch": "n_m1 >= 1 and n_m2 >= 1",
    "branch_provenance": "M5 可达（首版实测 M1={+0.5,+1.0,+2.0} M2={−0.25,−0.5} 两集均非空）。",
    "expected": "healthy_reachable",
})

CASES.append({
    "criterion_id": "m1_only_reachable_after_m5",
    "doc": "1438",
    "instance": "docs/1438 §三 4.M1_fragility_was_width：仅 M1 非空（M5 前置后需 M2 空）",
    "variables": [
        V("n_m1", {"kind": "interval", "lo": 0, "hi": 500}, "M1 证据 Δ 个数"),
        V("n_m2", {"kind": "interval", "lo": 0, "hi": 500}, "M2 证据 Δ 个数"),
    ],
    "preconditions": [],
    "precondition_provenance": [],
    "confirm_branch": "n_m1 >= 1 and n_m2 == 0",
    "branch_provenance": "M5 前置后 M1 分支 = M1 非空 ∧ M2 空。",
    "expected": "healthy_reachable",
})

CASES.append({
    "criterion_id": "m2_only_reachable_after_m5",
    "doc": "1438",
    "instance": "docs/1438 §三 5.M2_learning_still_fragile：仅 M2 非空",
    "variables": [
        V("n_m1", {"kind": "interval", "lo": 0, "hi": 500}, "M1 证据 Δ 个数"),
        V("n_m2", {"kind": "interval", "lo": 0, "hi": 500}, "M2 证据 Δ 个数"),
    ],
    "preconditions": [],
    "precondition_provenance": [],
    "confirm_branch": "n_m1 == 0 and n_m2 >= 1",
    "branch_provenance": "M5 前置后 M2 分支。",
    "expected": "healthy_reachable",
})

# docs/1455→1456 原裕度口径（缺陷由 1456 §一 记载：m=√(2σ²)=0.9166068 > 全部命中距离
# (max 0.542) ⇒ d−m 恒负 ⇒ lo 恒被先验下界 0.5 钉住 ⇒ 括号数学上不可能收窄）
CASES.append({
    "criterion_id": "pc_1456_lo_cannot_lift",
    "doc": "1455(经1456记载)",
    "instance": "docs/1456 §一：『更新规则 lo = max(lo, d − m)，m = √(2σ²) = 0.9166068』+『d − m 恒为负（最大 0.542 − 0.9166 = −0.375）⇒ lo 恒被先验下界 0.5 钉住』",
    "variables": [
        V("d", {"kind": "interval", "lo": 0, "hi": 0.542}, "命中距离（试跑 300 步 88 命实测包络 max=0.542，冻结）"),
        V("m", {"kind": "const", "value": 0.9166068}, "原裕度 √(2σ²)，设计常数"),
        V("prior_lo", {"kind": "const", "value": 0.5}, "先验下界"),
    ],
    "preconditions": [],
    "precondition_provenance": [],
    "confirm_branch": "d - m > prior_lo",
    "branch_provenance": "『B 臂括号发生学习（lo 抬离先验下界）』的必要条件 d−m>prior_lo。",
    "expected": "unreachable_always_false",
    "expected_rationale": "1010 同构正例对照：冻结事实（命中距离包络）支配统计量",
})

CASES.append({
    "criterion_id": "mrel_hi_side_narrows_reachable",
    "doc": "1456",
    "instance": "docs/1456 §二 M-rel 修正口径：hi = min(hi, d + m)，m = 0.25×d ⇒ hi ≤ 1.25d",
    "variables": [
        V("d", {"kind": "interval", "lo": 0.0265, "hi": 0.542}, "命中距离（试跑包络 min 0.0265 / max 0.542）"),
        V("hi", {"kind": "interval", "lo": 0.1, "hi": 6.0}, "括号上界（先验 6.0）"),
    ],
    "preconditions": [],
    "precondition_provenance": [],
    "confirm_branch": "d + 0.25 * d < hi",
    "branch_provenance": "修正后括号上界收窄可达（1.25×0.542=0.6775 < 6.0）。",
    "expected": "healthy_reachable",
})

# docs/1459→1460 信念析取被数学关闭（1459/1460 §一：lo≈0.5、kσ=0.6>lo ⇒
# d_obs + kσ ≤ lo 对任何非负 d_obs 恒不成立）
CASES.append({
    "criterion_id": "pc_1459_belief_disjunction_closed",
    "doc": "1459(经1460记载)",
    "instance": "docs/1460 §一：『lo ≈ 0.5，而 3σ = 0.6 > lo ⇒ d_obs + 0.6 ≤ 0.5 对任何非负 d_obs 恒不成立 ⇒ 信念析取被数学地关闭』",
    "variables": [
        V("d_obs", {"kind": "interval", "lo": 0, "hi": 3.0}, "观测距离（非负，物理约束）"),
        V("lo", {"kind": "interval", "lo": 0.4, "hi": 0.5}, "括号下界（1459 实测 ≈0.5，冻结包络 ≤0.5）"),
        V("ksigma", {"kind": "const", "value": 0.6}, "k=3, σ=0.2 ⇒ kσ=0.6"),
    ],
    "preconditions": [],
    "precondition_provenance": [],
    "confirm_branch": "d_obs + ksigma <= lo",
    "branch_provenance": "信念析取（mean/kσ 口径的单观测特例）认证 IN 的核心条件。",
    "expected": "unreachable_always_false",
    "expected_rationale": "1010 同构正例对照：kσ 保守量超过 lo 包络",
})

CASES.append({
    "criterion_id": "t1_counterexample_corrected_construction",
    "doc": "1460",
    "instance": "docs/1460 §二 修正后 V6 反例四条件：d_obs≥0 ∧ d_obs+kσ≤lo ∧ d_true>r_t ∧ lo≤r_t（取 lo=r_t=1.0）",
    "variables": [
        V("d_true", {"kind": "interval", "lo": 0, "hi": 3.0}, "真距离"),
        V("eps", {"kind": "interval", "lo": -3.0, "hi": 3.0}, "观测噪声 ε~N(0,σ²)（无界，截断包络）"),
        V("d_obs", {"kind": "interval", "lo": -3.0, "hi": 3.0}, "观测距离 d_true+ε"),
        V("lo", {"kind": "const", "value": 1.0}, "括号下界（构造取值）"),
        V("r_t", {"kind": "const", "value": 1.0}, "资源半径（构造取值）"),
        V("ksigma", {"kind": "const", "value": 0.6}, "k=3, σ=0.2"),
    ],
    "preconditions": ["d_obs - d_true - eps <= 0", "d_obs - d_true - eps >= 0", "lo - r_t <= 0", "lo - r_t >= 0"],
    "precondition_provenance": ["d_obs=d_true+ε（等式拆双不等式）", "同上另一侧", "lo≤r_t（下界健全）", "同上另一侧"],
    "confirm_branch": "d_obs >= 0 and d_obs + ksigma <= lo and d_true > r_t",
    "branch_provenance": "修正后 T1 反例构造的存在性（1460 给出取法 d_true=1.3, eps≤0.4−d_true）。",
    "expected": "healthy_reachable",
})

# docs/1480→1481 原端点缺陷（1481 §一：先验 [0.5,6.0] ⊇ r 值域 [0.6,1.6] ⇒
# 未收窄括号平凡健全 ⇒ 健全率端点恒 100%，无判别力——算术必然）
CASES.append({
    "criterion_id": "pc_1481_unsound_branch_closed",
    "doc": "1480(经1481记载)",
    "instance": "docs/1481 §一：『先验 [0.5, 6.0] 完整覆盖 r_i 的全部取值域 [0.6, 1.6] ⇒ 任何未被收窄的括号都平凡健全』+试跑 70/71 p_lo==0.5、71/71 p_hi==6.0",
    "variables": [
        V("r_i", {"kind": "interval", "lo": 0.6, "hi": 1.6}, "资源真实半径（W1 设计值域，冻结）"),
        V("lo", {"kind": "interval", "lo": 0, "hi": 6.0}, "括号下界（未收窄 ⇒ ≤0.5 ≤ 值域下界 0.6）"),
        V("hi", {"kind": "interval", "lo": 0, "hi": 6.0}, "括号上界（未收窄 ⇒ 6.0 ≥ 值域上界 1.6）"),
    ],
    "preconditions": ["lo <= 0.6", "hi >= 1.6"],
    "precondition_provenance": ["未收窄先验下界 0.5 不超过 r 值域下界 0.6（1481 §一 算术必然）", "先验上界 6.0 不低于 r 值域上界 1.6"],
    "confirm_branch": "r_i < lo or r_i > hi",
    "branch_provenance": "『存在不健全资源（r 落在括号外）』——健全率端点的判别力所在。",
    "expected": "unreachable_always_false",
    "expected_rationale": "994 邻型正例对照：端点判据被先验构造蕴含，恒真端点 ⇒ 反分支恒假",
})

CASES.append({
    "criterion_id": "excluded_fraction_corrected_endpoint",
    "doc": "1481",
    "instance": "docs/1481 §二 口径A（主）：excluded_i = 1 − |[lo,hi]∩[0.6,1.6]|/1.0（信息量端点）；检测器类无 min/max，用宽度代理 hi−lo ≤ 0.7 ⇒ excluded ≥ 0.3（交集 ≤ 宽度）",
    "variables": [
        V("lo_i", {"kind": "interval", "lo": 0, "hi": 6.0}, "括号下界"),
        V("hi_i", {"kind": "interval", "lo": 0, "hi": 6.0}, "括号上界"),
    ],
    "preconditions": [],
    "precondition_provenance": [],
    "confirm_branch": "hi_i - lo_i <= 0.7",
    "branch_provenance": "信息量端点有判别力的充分条件（宽度代理；区间交集长度非仿射，如实记简化）。",
    "expected": "healthy_reachable",
})

# ---------------------------------------------------------------- D7 线（1500–1569）
def three_gate(rate_v, ret_v, surv_v, rate_thr):
    return f"{rate_v} <= {rate_thr} and {ret_v} >= 0.8 and {surv_v} >= 0.9"

def rate_vars(pfx, prov):
    return [
        V(f"rate_{pfx}", RATE(), f"{prov} 误认证率（率域 [0,1]）"),
        V(f"ret_{pfx}", RATE(), f"{prov} 保留率"),
        V(f"surv_{pfx}", RATE(), f"{prov} 存活率"),
    ]

# docs/1505（认证判据穷举 18 网格）
CASES += [
    {"criterion_id": "e1505_hard_break_reachable", "doc": "1505",
     "instance": "docs/1505 判词树 E1_hard_break_INVESTIGATE：∃判据 率==0 且 保留率>0（T1 下不应出现，强制调查）",
     "variables": [V("rate", RATE(), "某判据误认证率"), V("ret", RATE(), "同判据保留率")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "rate == 0 and ret > 0",
     "branch_provenance": "率零点在率域内可达（采样零在有限样本下可出现，1505 自带强制调查条款）。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1505_better_found_reachable", "doc": "1505",
     "instance": "docs/1505 E2_better_found：保留率≥80% 的最优率 < K0 率 × 0.80",
     "variables": [V("best", RATE(), "最优判据率"), V("k0", RATE(), "K0 基线率"), V("ret", RATE(), "最优判据保留率")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "best < 0.8 * k0 and ret >= 0.8",
     "branch_provenance": "相对降 20% 门。",
     "expected": "healthy_reachable"},
]

# docs/1509（离线重评分多观测）
CASES += [
    {"criterion_id": "e1509_g1_reachable", "doc": "1509",
     "instance": "docs/1509 G1_engineering_break：∃(n,k) 率≤1e-4 且 保留≥80%",
     "variables": [V("rate", RATE(), "多观测重评分率"), V("ret", RATE(), "保留率")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "rate <= 0.0001 and ret >= 0.8",
     "branch_provenance": "J1 形状双条件。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1509_g2_reachable", "doc": "1509",
     "instance": "docs/1509 G2_strong：率≤1e-3 且 保留≥80%",
     "variables": [V("rate", RATE(), "率"), V("ret", RATE(), "保留率")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "rate <= 0.001 and ret >= 0.8",
     "branch_provenance": "J2 形状。",
     "expected": "healthy_reachable"},
]

# docs/1511（在线自适应多观测装置语义）
CASES += [
    {"criterion_id": "e1511_cert_IN_reachable", "doc": "1511",
     "instance": "docs/1511 认证：fact OR (mean + k·σ/√n_eff ≤ lo_act)，sep>tol",
     "variables": [V("fact", {"kind": "enum", "values": [0, 1]}, "事实析取命中"), V("mean_d", {"kind": "interval", "lo": 0, "hi": 3.0}, "观测均值"), V("k_cons", {"kind": "interval", "lo": 0, "hi": 3.0}, "置信系数"), V("n_eff", {"kind": "enum", "values": [1, 2, 3, 4, 5, 6, 7, 8]}, "有效观测数（SENSE 离散累积，max_extra≤8）"), V("lo_act", {"kind": "interval", "lo": 0.4, "hi": 1.7}, "行动阈值 lo"), V("sigma", {"kind": "const", "value": 0.2}, "σ=0.2 固定")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "fact == 1 or mean_d + k_cons * sigma / n_eff <= lo_act",
     "branch_provenance": "认证判据两析取支；σ/√n 非仿射走回退引擎。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1511_trigger_boundary_reachable", "doc": "1511",
     "instance": "docs/1511 触发：|d_obs − lo_act| ≤ trig_band ⇒ 高风险边界（abs 非白名单，拆双侧仿射）",
     "variables": [V("d_obs", {"kind": "interval", "lo": 0, "hi": 3.0}, "观测距离"), V("lo_act", {"kind": "interval", "lo": 0.4, "hi": 1.7}, "行动阈值")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "d_obs - lo_act <= 0.1 and lo_act - d_obs <= 0.1",
     "branch_provenance": "|x|≤band 的双侧仿射展开。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1511_energy_survival_reachable", "doc": "1511",
     "instance": "docs/1511 存活门 90%（能量账）",
     "variables": [V("foraging", {"kind": "interval", "lo": 0, "hi": 100.0}, "觅食能量"), V("spend", {"kind": "interval", "lo": 0, "hi": 100.0}, "累积购买成本")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "foraging - spend > 0",
     "branch_provenance": "能量净余为正可达。",
     "expected": "healthy_reachable"},
]

# docs/1515（固定轨迹+付费重采样）
CASES += [
    {"criterion_id": "e1515_cert_IN_reachable", "doc": "1515",
     "instance": "docs/1515 认证：fact OR (mean_d + k·σ/√n_eff ≤ lo_act)",
     "variables": [V("fact", {"kind": "enum", "values": [0, 1]}, "事实析取"), V("mean_d", {"kind": "interval", "lo": 0, "hi": 3.0}, "重采样均值"), V("k_cons", {"kind": "interval", "lo": 0, "hi": 3.0}, "k 系数"), V("n_eff", {"kind": "enum", "values": [1, 2, 3, 4, 5, 6, 7, 8]}, "n_eff（购买网格离散，n_buy∈{1,3,4,8} 同型）"), V("lo_act", {"kind": "interval", "lo": 0.4, "hi": 1.7}, "行动阈值"), V("sigma", {"kind": "const", "value": 0.2}, "σ")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "fact == 1 or mean_d + k_cons * sigma / n_eff <= lo_act",
     "branch_provenance": "装置核心认证分支。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1515_energy_after_purchase_reachable", "doc": "1515",
     "instance": "docs/1515 能量记账：购买成本 (n_buy−1)×passive 从时间线扣除；存活=净余>0",
     "variables": [V("foraging", {"kind": "interval", "lo": 0, "hi": 100.0}, "觅食能量"), V("base_spend", {"kind": "interval", "lo": 0, "hi": 100.0}, "其他支出"), V("n_buy", {"kind": "enum", "values": [1, 3, 4, 8]}, "购买观测数"), V("passive", {"kind": "const", "value": 1.0}, "1515 轮 passive=1.0（0.5 是 1556 才引入）")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "foraging - base_spend - (n_buy - 1) * passive > 0",
     "branch_provenance": "含购买成本的存活条件可达。",
     "expected": "healthy_reachable"},
]

# docs/1517（精细网格冲 J1）
CASES += [
    {"criterion_id": "e1517_k1_online_break_reachable", "doc": "1517",
     "instance": "docs/1517 K1_online_break：∃(band,k) 率≤1e-4 且 保留≥80% 且 存活≥90%",
     "variables": rate_vars("b1", "带1") + rate_vars("b2", "带2"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": three_gate("rate_b1", "ret_b1", "surv_b1", "0.0001") + " and " + three_gate("rate_b2", "ret_b2", "surv_b2", "0.0001"),
     "branch_provenance": "两带各自 J1（在线版含存活门）。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1517_k4_energy_wall_reachable", "doc": "1517",
     "instance": "docs/1517 K4_energy_wall：保留≥80% 最优点存活 < 0.90",
     "variables": [V("ret", RATE(), "最优点保留率"), V("surv", RATE(), "最优点存活率")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "ret >= 0.8 and surv < 0.9",
     "branch_provenance": "能量墙分支。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1517_g5_no_denominator_reachable", "doc": "1517",
     "instance": "docs/1517 K5_no_denominator：基线认证 == 0",
     "variables": [V("n_base", {"kind": "interval", "lo": 0, "hi": 5000}, "基线认证数")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "n_base == 0",
     "branch_provenance": "分母门。",
     "expected": "healthy_reachable"},
]

# docs/1522（L1 采纳前置两带复现）
CASES += [
    {"criterion_id": "e1522_c1_confirmed_reachable", "doc": "1522",
     "instance": "docs/1522 C1_confirmed：两带 b0.40_k0.50 各自 率≤1e-4 且 保留≥0.80 且 存活≥0.90",
     "variables": rate_vars("b1", "带2301000 系") + rate_vars("b2", "带2302000 系"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": three_gate("rate_b1", "ret_b1", "surv_b1", "0.0001") + " and " + three_gate("rate_b2", "ret_b2", "surv_b2", "0.0001"),
     "branch_provenance": "L1 两带确认三门。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1522_c4_energy_wall_reachable", "doc": "1522",
     "instance": "docs/1522 C4_energy_wall：两带 b0.40_k0.50 至少一带存活<0.90（其余条件均过）",
     "variables": rate_vars("b1", "带1"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": three_gate("rate_b1", "ret_b1", "surv_b1", "0.0001").replace("surv_b1 >= 0.9", "surv_b1 < 0.9"),
     "branch_provenance": "wall 分支核心（率/保留过而存活不过）。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1522_c5_no_denominator_reachable", "doc": "1522",
     "instance": "docs/1522 C5_no_denominator：新带基线认证数 == 0",
     "variables": [V("n_base", {"kind": "interval", "lo": 0, "hi": 5000}, "新带基线认证数")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "n_base == 0",
     "branch_provenance": "分母门。",
     "expected": "healthy_reachable"},
]

# docs/1524（E1 裕度族 k 扩展网格）
CASES += [
    {"criterion_id": "e1524_e1_confirmed_reachable", "doc": "1524",
     "instance": "docs/1524 E1_confirmed：∃(b,k) 两带各自 率≤1e-4 且 保留≥0.80 且 存活≥0.90",
     "variables": rate_vars("b1", "带1") + rate_vars("b2", "带2"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": three_gate("rate_b1", "ret_b1", "surv_b1", "0.0001") + " and " + three_gate("rate_b2", "ret_b2", "surv_b2", "0.0001"),
     "branch_provenance": "两带 J1。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1524_e4_closed_core_reachable", "doc": "1524",
     "instance": "docs/1524 E4_closed：全格均无 J1 且最优格率仍 >1e-4（在线 1e-4 不可达的结构结论）",
     "variables": [V("min_rate", RATE(), "全格最优率")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "min_rate > 0.0001",
     "branch_provenance": "E4 核心量词的判定对象（格枚举全称部分不在本判据类，如实记）。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1524_e3_pareto_window_reachable", "doc": "1524",
     "instance": "docs/1524 E3_pareto_mapped：最优率 < K0 率 但降幅 <20%",
     "variables": [V("opt", RATE(), "最优率"), V("k0", RATE(), "K0 率")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "opt < k0 and opt >= 0.8 * k0",
     "branch_provenance": "E3 窗口。",
     "expected": "healthy_reachable"},
]

# docs/1526（E1 第二段交叉扩展）
CASES += [
    {"criterion_id": "e1526_g1_confirmed_reachable", "doc": "1526",
     "instance": "docs/1526 G1_confirmed：∃(n,b,k) 两带各自 率≤1e-4 且 保留≥0.80 且 存活≥0.90",
     "variables": rate_vars("b1", "带1") + rate_vars("b2", "带2"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": three_gate("rate_b1", "ret_b1", "surv_b1", "0.0001") + " and " + three_gate("rate_b2", "ret_b2", "surv_b2", "0.0001"),
     "branch_provenance": "两带 J1。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1526_g4_closed_core_reachable", "doc": "1526",
     "instance": "docs/1526 G4_closed：两带最优受限率均 >1e-4（交叉维度封账）",
     "variables": [V("min_rate1", RATE(), "带1 最优受限率"), V("min_rate2", RATE(), "带2 最优受限率")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "min_rate1 > 0.0001 and min_rate2 > 0.0001",
     "branch_provenance": "封账核心。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1526_g3_rate_ok_ret_blocked_reachable", "doc": "1526",
     "instance": "docs/1526 G3_pareto_mapped：存在带最优受限率 ≤1e-4（率维度可达，保留/存活维度阻塞）",
     "variables": [V("best_rate", RATE(), "最优受限率"), V("ret", RATE(), "对应保留率")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "best_rate <= 0.0001 and ret < 0.8",
     "branch_provenance": "率过而保留阻塞。",
     "expected": "healthy_reachable"},
]

# docs/1528（A1 门槛分歧账——判词随 90/80 门翻转）
CASES += [
    {"criterion_id": "e1528_flip_zone_1490_reachable", "doc": "1528",
     "instance": "docs/1528 §二 1490 行：90% 门需 71.1 命、80% 门需 63.2 命；R2 存活 69 ⇒ 90 门 fail / 80 门 pass（判词翻转区）",
     "variables": [V("lives", {"kind": "interval", "lo": 0, "hi": 80.0}, "40 命/带×2 合并存活命数（0..80）")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "lives >= 63.2 and lives < 71.1",
     "branch_provenance": "两门槛之间的翻转带（实测见证 69）。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1528_1479_boundary_fragile_reachable", "doc": "1528",
     "instance": "docs/1528 §三 1479：合并倍数 2.018 恰卡门槛 2.0（门槛略动 2.05 即翻转——文档自注『恰卡门槛』）",
     "variables": [V("merged", {"kind": "interval", "lo": 0, "hi": 4.0}, "合并判别倍数")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "merged >= 2.0 and merged <= 2.05",
     "branch_provenance": "2.018 落在 2.0..2.05 敏感带内——可达，但属门槛脆性（记 notes 不记病理）。",
     "expected": "healthy_reachable"},
]

# docs/1535（E3 探边预算全网格 480 格）
CASES += [
    {"criterion_id": "e1535_f1_confirmed_reachable", "doc": "1535",
     "instance": "docs/1535 F1_confirmed：∃格 两带 J_cell 同格全过（四门，1535 §设计冻结）",
     "variables": [V("cell_pass1", {"kind": "enum", "values": [0, 1]}, "带1 该格 J_cell 四门全过"), V("cell_pass2", {"kind": "enum", "values": [0, 1]}, "带2 同格 J_cell 全过")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "cell_pass1 == 1 and cell_pass2 == 1",
     "branch_provenance": "同格两带全过可达（四门内部结构不在本判据类，如实记抽象化）。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1535_f3_pareto_reachable", "doc": "1535",
     "instance": "docs/1535 F3_pareto_improve：∃格 pooled width_median < 0.6821 且 pooled alive > 68",
     "variables": [V("pooled_width", {"kind": "interval", "lo": 0, "hi": 6.0}, "pooled 宽度中位"), V("pooled_alive", {"kind": "interval", "lo": 0, "hi": 80.0}, "pooled 存活数")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "pooled_width < 0.6821 and pooled_alive > 68",
     "branch_provenance": "严格支配 incumbent Q1 双轴。",
     "expected": "healthy_reachable"},
]

# docs/1536（E3 同格正式确认两新带）
CASES += [
    {"criterion_id": "e1536_c1_same_cell_reachable", "doc": "1536",
     "instance": "docs/1536 C1_confirmed：∃1535 同格格 在两新带 J_cell 同格全过（四门）",
     "variables": [V("cell_pass1", {"kind": "enum", "values": [0, 1]}, "新带1 同格全过"), V("cell_pass2", {"kind": "enum", "values": [0, 1]}, "新带2 同格全过")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "cell_pass1 == 1 and cell_pass2 == 1",
     "branch_provenance": "同格两新带全过可达。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1536_c3_pareto_reachable", "doc": "1536",
     "instance": "docs/1536 C3_pareto_confirmed：∃88 格格 在两新带各自 pooled 支配该带 Q1",
     "variables": [V("pooled_width", {"kind": "interval", "lo": 0, "hi": 6.0}, "pooled 宽度中位"), V("pooled_alive", {"kind": "interval", "lo": 0, "hi": 80.0}, "pooled 存活数")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "pooled_width < 0.6821 and pooled_alive > 68",
     "branch_provenance": "Pareto 改进核心（同 1535 F3 双轴）。",
     "expected": "healthy_reachable"},
]

# docs/1541（W2 确认轮）与 1548（W2 确认轮补全）
def g1_conds(pfx):
    nw = "nw_" + pfx
    return (f"rate_{pfx} - {nw}rate <= 0 and width_{pfx} - {nw}width <= 0 "
            f"and alive_{pfx} - 0.9 * {nw}alive >= 0")

def g1_vars(pfx, prov):
    return [
        V(f"rate_{pfx}", RATE(), f"{prov} P1-w 率"),
        V(f"nw_{pfx}rate", RATE(), f"{prov} N-w 基线率"),
        V(f"width_{pfx}", {"kind": "interval", "lo": 0, "hi": 6.0}, f"{prov} P1-w 宽度中位"),
        V(f"nw_{pfx}width", {"kind": "interval", "lo": 0, "hi": 6.0}, f"{prov} N-w 宽度中位"),
        V(f"alive_{pfx}", {"kind": "interval", "lo": 0, "hi": 1.0}, f"{prov} P1-w 存活率"),
        V(f"nw_{pfx}alive", {"kind": "interval", "lo": 0, "hi": 1.0}, f"{prov} N-w 存活率"),
    ]

CASES += [
    {"criterion_id": "e1541_k1_confirmed_reachable", "doc": "1541",
     "instance": "docs/1541 K1_confirmed：两带各自 G1 三条件同过（rate≤N-w ∧ width≤N-w ∧ alive≥0.9×N-w）",
     "variables": g1_vars("b1", "带1") + g1_vars("b2", "带2"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": g1_conds("b1") + " and " + g1_conds("b2"),
     "branch_provenance": "G1 三条件两带同过。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1541_k2_one_band_reachable", "doc": "1541",
     "instance": "docs/1541 K2_one_band：恰一带 G1 过",
     "variables": g1_vars("b1", "带1") + g1_vars("b2", "带2"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": (g1_conds("b1") + " and not (" + g1_conds("b2") + ")"),
     "branch_provenance": "带1 过 ∧ 带至少一条件不过。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1541_k5_no_denominator_reachable", "doc": "1541",
     "instance": "docs/1541 K5_no_denominator：两带 W2 世界 cert_nt 全 0",
     "variables": [V("cert_nt1", {"kind": "interval", "lo": 0, "hi": 5000.0}, "带1 认证数"), V("cert_nt2", {"kind": "interval", "lo": 0, "hi": 5000.0}, "带2 认证数")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "cert_nt1 == 0 and cert_nt2 == 0",
     "branch_provenance": "分母门。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1548_k1_confirmed_reachable", "doc": "1548",
     "instance": "docs/1548 K1_confirmed（同 1541 判词序，补 V2 判词可达）",
     "variables": g1_vars("b1", "带1") + g1_vars("b2", "带2"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": g1_conds("b1") + " and " + g1_conds("b2"),
     "branch_provenance": "同 1541。",
     "expected": "healthy_reachable"},
    {"criterion_id": "e1548_k3_mixed_reachable", "doc": "1548",
     "instance": "docs/1548 K3_mixed：两带都不过但至少一带 P1-w 双轴不劣于 N-w",
     "variables": g1_vars("b1", "带1") + g1_vars("b2", "带2"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": ("not (" + g1_conds("b1") + ") and not (" + g1_conds("b2") + ") "
                        "and rate_b1 - nw_b1rate <= 0 and width_b1 - nw_b1width <= 0"),
     "branch_provenance": "两带 G1 均不过 ∧ 带1 双轴不劣。",
     "expected": "healthy_reachable"},
]

# docs/1556（W4 降能量探针）
CASES += [
    {"criterion_id": "w4_1556_j1_both_reachable", "doc": "1556",
     "instance": "docs/1556 W4_J1_both：两带各自存在格 rate≤1e-4 ∧ ret≥0.80 ∧ surv≥0.90",
     "variables": rate_vars("b1", "带2401000") + rate_vars("b2", "带2402000"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": three_gate("rate_b1", "ret_b1", "surv_b1", "0.0001") + " and " + three_gate("rate_b2", "ret_b2", "surv_b2", "0.0001"),
     "branch_provenance": "格存在性量词不在本判据类，按格级统计量编码（1520 采样零警告已预声明）。",
     "expected": "healthy_reachable"},
    {"criterion_id": "w4_1556_j2_both_reachable", "doc": "1556",
     "instance": "docs/1556 W4_J2_both：两带各自存在格 rate≤1e-3 ∧ ret≥0.80 ∧ surv≥0.90",
     "variables": rate_vars("b1", "带1") + rate_vars("b2", "带2"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": three_gate("rate_b1", "ret_b1", "surv_b1", "0.001") + " and " + three_gate("rate_b2", "ret_b2", "surv_b2", "0.001"),
     "branch_provenance": "J2 版本。",
     "expected": "healthy_reachable"},
    {"criterion_id": "w4_1556_j4_wall_reachable", "doc": "1556",
     "instance": "docs/1556 W4_J4_wall_survival：无 J2 带；≥一带存在 ret≥0.80 格 surv<0.90（降能量不解能量墙）",
     "variables": [V("ret", RATE(), "某格保留率"), V("surv", RATE(), "同格存活率")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "ret >= 0.8 and surv < 0.9",
     "branch_provenance": "wall 分支核心（『无 J2 带』全称部分不在本判据类，如实记）。",
     "expected": "healthy_reachable"},
    {"criterion_id": "w4_1556_g5_no_denominator_reachable", "doc": "1556",
     "instance": "docs/1556 W4_G5_no_denominator：n_base==0 或某带候选格 n_cert 全 0",
     "variables": [V("n_base", {"kind": "interval", "lo": 0, "hi": 5000.0}, "band0 基线证书数")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "n_base == 0",
     "branch_provenance": "分母门。",
     "expected": "healthy_reachable"},
]

# docs/1560（W4R 第三带复现）
CASES += [
    {"criterion_id": "w4r_1560_j1_any_reachable", "doc": "1560",
     "instance": "docs/1560 W4R_J1_any：带 3 存在任一格 rate≤1e-4 ∧ ret≥0.80 ∧ surv≥0.90",
     "variables": rate_vars("b3", "带2411000"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": three_gate("rate_b3", "ret_b3", "surv_b3", "0.0001"),
     "branch_provenance": "第三带 J1。",
     "expected": "healthy_reachable"},
    {"criterion_id": "w4r_1560_j2_cell_exact_reachable", "doc": "1560",
     "instance": "docs/1560 W4R_J2_cell_exact：格 b0.30_n8_k0.75 三门同过（同格逐位复现）",
     "variables": rate_vars("cell", "指定格 b0.30_n8_k0.75"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": three_gate("rate_cell", "ret_cell", "surv_cell", "0.001"),
     "branch_provenance": "固定格 J2 三门。",
     "expected": "healthy_reachable"},
    {"criterion_id": "w4r_1560_j2_none_core_reachable", "doc": "1560",
     "instance": "docs/1560 W4R_J2_none：无 J2 格（异质性第五显形）",
     "variables": [V("best_rate", RATE(), "全格最优率")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "best_rate > 0.001",
     "branch_provenance": "『无 J2 格』的格级核心（全称部分不在本判据类，如实记）。",
     "expected": "healthy_reachable"},
]

# docs/1562（W5 传感降噪轴探针）
CASES += [
    {"criterion_id": "w5_1562_j1_both_reachable", "doc": "1562",
     "instance": "docs/1562 W5_J1_both：σ=0.05 与 σ=0.1 两带各自存在格 rate≤1e-4 ∧ ret≥0.80 ∧ surv≥0.90",
     "variables": rate_vars("s05", "σ=0.05 带") + rate_vars("s10", "σ=0.1 带"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": three_gate("rate_s05", "ret_s05", "surv_s05", "0.0001") + " and " + three_gate("rate_s10", "ret_s10", "surv_s10", "0.0001"),
     "branch_provenance": "双 σ 带 J1。",
     "expected": "healthy_reachable"},
    {"criterion_id": "w5_1562_j1_one_band_reachable", "doc": "1562",
     "instance": "docs/1562 W5_J1_one_band：恰一带存在",
     "variables": rate_vars("s05", "σ=0.05 带") + rate_vars("s10", "σ=0.1 带"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": three_gate("rate_s05", "ret_s05", "surv_s05", "0.0001") + " and not (" +
                       three_gate("rate_s10", "ret_s10", "surv_s10", "0.0001") + ")",
     "branch_provenance": "单带版。",
     "expected": "healthy_reachable"},
    {"criterion_id": "w5_1562_j4_wall_reachable", "doc": "1562",
     "instance": "docs/1562 W5_J4_survival_wall：无 J2；存在 ret≥0.80 格 surv<0.90",
     "variables": [V("ret", RATE(), "某格保留率"), V("surv", RATE(), "同格存活率")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "ret >= 0.8 and surv < 0.9",
     "branch_provenance": "wall 核心。",
     "expected": "healthy_reachable"},
]

# docs/1564（率地板通道分解）
CASES += [
    {"criterion_id": "d1564_h1_fact_dominated_reachable", "doc": "1564",
     "instance": "docs/1564 D_H1_fact_dominated：三个 n 切片的 wrong certs 均以 fact 通道为多数（fact_only+both ≥ 60%）",
     "variables": [V("f1", RATE(), "切片1 fact 份额"), V("f2", RATE(), "切片2 fact 份额"), V("f3", RATE(), "切片3 fact 份额")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "f1 >= 0.6 and f2 >= 0.6 and f3 >= 0.6",
     "branch_provenance": "三切片一致多数。",
     "expected": "healthy_reachable"},
    {"criterion_id": "d1564_h2_claim_dominated_reachable", "doc": "1564",
     "instance": "docs/1564 D_H2_claim_dominated：三个切片均以 claim 通道为多数（claim_only+both ≥ 60%）",
     "variables": [V("c1", RATE(), "切片1 claim 份额"), V("c2", RATE(), "切片2 claim 份额"), V("c3", RATE(), "切片3 claim 份额")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "c1 >= 0.6 and c2 >= 0.6 and c3 >= 0.6",
     "branch_provenance": "H2 版本。",
     "expected": "healthy_reachable"},
    {"criterion_id": "d1564_h1_h2_overlap_probe", "doc": "1564",
     "instance": "判据层重叠探针：fact 份额与 claim 份额同时 ≥60% 是否可能（f+c=1+both/N ≤ 2）",
     "variables": [V("f1", RATE(), "切片1 fact 份额"), V("c1", RATE(), "切片1 claim 份额"),
                   V("f2", RATE(), "切片2 fact 份额"), V("c2", RATE(), "切片2 claim 份额"),
                   V("f3", RATE(), "切片3 fact 份额"), V("c3", RATE(), "切片3 claim 份额")],
     "preconditions": ["f1 + c1 <= 2", "f2 + c2 <= 2", "f3 + c3 <= 2"],
     "precondition_provenance": ["份额和上界：fact_only+claim_only+2·both ≤ 2（通道分解恒等式）", "同上", "同上"],
     "confirm_branch": "f1 >= 0.6 and c1 >= 0.6 and f2 >= 0.6 and c2 >= 0.6 and f3 >= 0.6 and c3 >= 0.6",
     "branch_provenance": "H1∧H2 合取的可达性（若可达 ⇒ 两判据非互斥，互斥性靠判词序承担——与 1438 M1/M2 教训同型）。",
     "expected": "healthy_reachable",
     "note_level": "判据重叠探针（结果为 reachable 时记 notes，不算病理）"},
]

# docs/1566（W3b 快 regime 第二带）
CASES += [
    {"criterion_id": "w3b_1566_k1_two_band_reachable", "doc": "1566",
     "instance": "docs/1566 W3B_K1_two_band_confirmed：带 2414000 P1-w 过 G1 三条件，与 1553 带合立两带",
     "variables": g1_vars("b2", "带2414000") + g1_vars("b1", "带2391000"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": g1_conds("b2") + " and " + g1_conds("b1"),
     "branch_provenance": "两带 K1。",
     "expected": "healthy_reachable"},
    {"criterion_id": "w3b_1566_k2_partial_reachable", "doc": "1566",
     "instance": "docs/1566 W3B_K2_partial：P1-w 双轴过（rate∧width）但 alive 未过",
     "variables": g1_vars("b2", "带2414000"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "rate_b2 - nw_b2rate <= 0 and width_b2 - nw_b2width <= 0 and alive_b2 - 0.9 * nw_b2alive < 0",
     "branch_provenance": "双轴过而存活轴不过。",
     "expected": "healthy_reachable"},
    {"criterion_id": "w3b_1566_k3_flips_reachable", "doc": "1566",
     "instance": "docs/1566 W3B_K3_flips：P1-w 不过三条件或被 P2-w 反超",
     "variables": g1_vars("b2", "带2414000"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "rate_b2 - nw_b2rate > 0 or width_b2 - nw_b2width > 0",
     "branch_provenance": "三条件不过的核心（『被 P2-w 反超』涉及跨臂比较，不在本判据类，如实记）。",
     "expected": "healthy_reachable"},
]

# docs/1568（W5R σ=0.05 固定世界第二带）
CASES += [
    {"criterion_id": "w5r_1568_j1_two_band_reachable", "doc": "1568",
     "instance": "docs/1568 W5R_J1_two_band：带 2415000 存在任一格 J1（与 2412000 合立）",
     "variables": rate_vars("b2", "带2415000") + rate_vars("b1", "带2412000"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": three_gate("rate_b2", "ret_b2", "surv_b2", "0.0001") + " and " + three_gate("rate_b1", "ret_b1", "surv_b1", "0.0001"),
     "branch_provenance": "两带 J1（固定 σ）。",
     "expected": "healthy_reachable"},
    {"criterion_id": "w5r_1568_j2_only_window_reachable", "doc": "1568",
     "instance": "docs/1568 W5R_J2_only：有 J2 格但无 J1 格（J2 门 1e-3 与 J1 门 1e-4 之间的窗）",
     "variables": rate_vars("b2", "带2415000"),
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "rate_b2 <= 0.001 and rate_b2 > 0.0001 and ret_b2 >= 0.8 and surv_b2 >= 0.9",
     "branch_provenance": "J2 且非 J1 的窗（同格统计量）。",
     "expected": "healthy_reachable"},
    {"criterion_id": "w5r_1568_j2_none_core_reachable", "doc": "1568",
     "instance": "docs/1568 W5R_J2_none：无 J2 格",
     "variables": [V("best_rate", RATE(), "全格最优率")],
     "preconditions": [], "precondition_provenance": [],
     "confirm_branch": "best_rate > 0.001",
     "branch_provenance": "格级核心。",
     "expected": "healthy_reachable"},
]
