# -*- coding: utf-8 -*-
"""A2 战线收尾：汇总覆盖核查 + 70 case 判定 → 正式产物（只写 inbox/night_20261117/）。"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NIGHT = ROOT / "inbox" / "night_20261117"

rows = json.loads((NIGHT / "_a2_judge_rows.json").read_text(encoding="utf-8"))
cov = json.loads((NIGHT / "_a2_coverage_rows.json").read_text(encoding="utf-8"))
covw = json.loads((NIGHT / "_a2_coverage_wide_rows.json").read_text(encoding="utf-8"))
cases_mod_path = ROOT / "scripts" / "_a2_cases_20261117.py"
import importlib.util
spec = importlib.util.spec_from_file_location("_a2c", cases_mod_path)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
cases_by_id = {c["criterion_id"]: c for c in m.CASES}

RED_RECHECK = [
    {"criterion_id": "pc_1418_x3_shadowed_by_x4",
     "manual": "编码逐句对回 docs/1419 §一 引文（『当 raw_in = 0 时它必然无剂量、必然全同』）；precondition=析取等价式『raw_in>0 or same==1』；分支要求 same==0 且 raw_in==0 ⇒ 矛盾，无见证点。检测器 engine=enum 精确枚举。结论：编码无误，为 1066 同构缺陷的复现（docs/1419 已在全量执行前更正，非在活病理）。",
     "classification": "positive_control_1066_shape"},
    {"criterion_id": "pc_1421_u3_shadowed_by_u4",
     "manual": "对回 docs/1422 §一（『dose(IN)=0 时判别力臂剂量必然也是 0 ⇒ U4 结构性遮蔽 U3』）；FM 精确证明 dose==0 ∧ discrim>0 与前提 (dose>0 ∨ discrim==0) 矛盾。结论：编码无误，正例对照（docs/1422 已更正）。",
     "classification": "positive_control_1066_shape"},
    {"criterion_id": "pc_1456_lo_cannot_lift",
     "manual": "对回 docs/1456 §一 实测：88 命中距离包络 max=0.542、m=√(2σ²)=0.9166068、先验下界 0.5；分支 d−m>0.5 需 d>1.4166，域内不可满足。结论：编码无误，正例对照（docs/1456 已改 M-rel/M-zero 口径）。",
     "classification": "positive_control_frozen_fact_dominates"},
    {"criterion_id": "pc_1459_belief_disjunction_closed",
     "manual": "对回 docs/1460 §一：lo≈0.5、kσ=0.6>lo ⇒ d_obs+0.6≤lo 对 d_obs≥0 恒假（LHS≥0.6>0.5）。结论：编码无误，正例对照（1460 修正构造与裕度锚定）。",
     "classification": "positive_control_frozen_fact_dominates"},
    {"criterion_id": "pc_1481_unsound_branch_closed",
     "manual": "对回 docs/1481 §一：先验 [0.5,6.0] ⊇ r 值域 [0.6,1.6] 且括号未收窄（试跑 70/71 p_lo=0.5、71/71 p_hi=6.0）⇒ 健全率端点恒 100%，『存在不健全资源』分支不可满足。结论：编码无误，994 邻型（判据被构造蕴含）正例对照（docs/1481 已换信息量/排除率双口径端点）。",
     "classification": "positive_control_construction_implies_criterion"},
    {"criterion_id": "pc_1437_width_exact_equality_identity",
     "manual": "witness 复核：r0=1.3875625, w=2.325375 ⇒ mhi=r0+w/2=2.55025、mlo=r0−w/2=0.224875、mhi−mlo=w 逐位成立；negbranch unsat_proven ⇒ 精确算术下恒真。真实失效（实测 31/160 命差 1–2 ULP）是浮点舍入，在本判据类之外——检测器『恒真（无判别力）』判词对类内真，类外部分如实记 out_of_scope。不计入新病理。",
     "classification": "class_boundary_demo_not_new_pathology"},
]

product = {
    "probe": "a2_h8_sweep_extension",
    "date": "2026-11-17",
    "line": "战线 A2：预注册判词树 H8 批量扫描的覆盖缺口核查与扩展（只读仓库；仅写 inbox/night_20261117 与 scripts/_a2_*）",
    "detector_dependency": "inbox/glm_h8_criterion_detector.py",
    "detector_sha256": hashlib.sha256((ROOT / "inbox" / "glm_h8_criterion_detector.py").read_bytes()).hexdigest(),
    "case_definitions": "scripts/_a2_cases_20261117.py",
    "runner": "scripts/_a2_run_sweep.py",

    "coverage_accounting": {
        "prereg_doc_total": 658,
        "prereg_doc_pattern": "^\\d+_.*预注册.*\\.md$（与 scripts/prereg_gate_sweep.py DOC_RE 一致）",
        "formalized_narrow_n": 2,
        "formalized_narrow_nums": [1356, 1369],
        "formalized_narrow_convention": "criterion_schema: 行（存在）或 configs/prereg_criteria_<n>_*.json（与门禁 discover() 同口径）",
        "formalized_wide_n": 9,
        "formalized_wide_nums": [1356, 1363, 1369, 1373, 1543, 1570, 1571, 1574, 1575],
        "formalized_wide_convention": "宽口径=正文 prose 引用 H8 schema 产物路径（results/*_h8_schema_*.json / inbox/glm_*_h8_schemas_*.json）；注意 docs/1550/1552 的 schema（results/e5o_w3a_h8_schema_1550.json 等）由伴随结果文档承载，预注册正文未引用",
        "uncovered_n_narrow": 656,
        "uncovered_n_wide": 649,
        "band_1300_1471": {"n": 92, "wide_formalized": 4},
        "band_1472_1499": {"n": 15, "wide_formalized": 0},
        "band_1500_1569": {"n": 32, "wide_formalized": 1},
        "band_1570_plus": {"n": 4, "wide_formalized": 4},
        "claimed_96_formalized": "NOT_CONFIRMED：仓库内不存在 scripts/check_prereg_criteria.py；最新门禁日志（logs/gates_zcode_20261117_0530.log）报『docs>=1362 = 105 | formalized 1』；全库 grep 无任何产物支持 96。任务简报的 96 应视为未经核实的台账数字，实际 formalized（宽口径）为 9 份，覆盖缺口远大于简报假设。",
        "gate_cutoff_note": "强制门只扫 docs>=1362 且只认窄口径 schema 发现；1362 之前的 656 份预注册永不入库扫描（渐进强制政策的留白=本战线核查的缺口主体）",
    },

    "scan": {
        "docs_scanned_n": 31,
        "docs_scanned_1500_1569": [1505, 1509, 1511, 1515, 1517, 1522, 1524, 1526, 1528,
                                    1535, 1536, 1541, 1548, 1556, 1560, 1562, 1564, 1566, 1568],
        "docs_scanned_1300_1499": [1418, 1419, 1421, 1422, 1432, 1437, 1438, 1455, 1459, 1460, 1480, 1481],
        "batches": [
            {"slice": "0:20", "note": "正例对照+1438+1456/1459/1460/1481 组，全过"},
            {"slice": "20:45", "note": "D7 线前半；1511/1515 cert 分支首跑 AMBER（n_eff 连续域触发回退引擎预算耗尽），改离散枚举域重编码"},
            {"slice": "23:28(重跑)", "note": "重编码后两 case GREEN"},
            {"slice": "45:70", "note": "D7 线后半，全过"},
        ],
        "cases_total": len(rows),
        "verdict_distribution": {"healthy_reachable": 64, "unreachable_always_false": 5, "tautology_always_true": 1},
        "gate_color_distribution": {"GREEN": 64, "RED": 6, "AMBER": 0},
        "expected_match": 70,
        "expected_mismatch": 0,
        "zero_drift": "全量重判第二遍 0 mismatch（rerun elapsed 0.0s，逐 verdict+gate_color 相等）",
    },

    "findings": {
        "new_pathology_in_live_uncovered_prereg": 0,
        "positive_controls_red": RED_RECHECK,
        "notes": [
            {"doc": 1564, "level": "note_fragile_exclusivity",
             "text": "D_H1_fact_dominated 与 D_H2_claim_dominated 在判据层不互斥（重叠探针 reachable：fact/claim 份额可同时 ≥60%，f+c=1+both/N ≤ 2 允许 f=c=0.8）；互斥性完全由『序即互斥序』约定承担。同型教训先例=docs/1438 M1/M2 单方优先遮蔽；本轮树序已事前冻结，判词良定义，记脆性不记病理。"},
            {"doc": 1528, "level": "note_boundary_fragility",
             "text": "1479 合并倍数 2.018 恰卡门槛 2.0（±0.05 敏感带内，编码 case e1528_1479_boundary_fragile_reachable GREEN + 脆性注记）；1490 翻转带 [63.2,71.1) 实测 69 落带中——门槛取值分歧已在 1528 呈 owner，不属判词病理。"},
            {"doc": 1511, "level": "encoding_scope",
             "text": "|d_obs−lo_act| 与 σ/√n_eff 非仿射：abs 拆双侧仿射可行；σ/√n_eff 以 n_eff 离散枚举域编码可行（SENSE 累积本身离散）。连续域版本诚实回 undecidable（预算耗尽），已按装置真实离散性重编码。"},
            {"doc": 1437, "level": "class_boundary",
             "text": "宽度逐位相等核验在精确有理算术类内是恒等式（检测器判 tautology_always_true 正确），其设计目的（探测 1–2 ULP 浮点舍入）在类外不可判——此类判据应标 out_of_scope_float，不得由 H8 门放行或拦截。"},
            {"doc": "1535/1536/1541/1548", "level": "encoding_limit",
             "text": "格存在性/全称量词（∃格/全格）不在判据类，按格级统计量自由变量编码；J_cell 四门等复合判定用布尔抽象变量。这些 case 的 GREEN 只证『分支在声明域内可达』，不证明量词层可达。"},
        ],
    },

    "cases": rows,
    "limits": "只读核查+扩展扫描；判据类=枚举域+有理区间+仿射+if/missing（检测器原型）；量词/浮点/非白名单函数 out_of_scope；provenance 手工核对（1283 P1）未被替代；正式门禁（run_all_gates/avoidable_gap_check）未改动。",
    "discipline": "未写 docs/、results/、src/；未改任何现有文件；未 git commit；新增 scripts/_a2_coverage.py、_a2_coverage_wide.py、_a2_cases_20261117.py、_a2_run_sweep.py、_a2_finalize.py 与 inbox/night_20261117/* 产物。",
}

dest = NIGHT / "a2_h8_sweep_extension.json"
dest.write_text(json.dumps(product, ensure_ascii=False, indent=1), encoding="utf-8")
print("wrote", dest.name, "cases:", len(rows))
