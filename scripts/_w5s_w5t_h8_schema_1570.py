"""docs/1570+1571: H8 detector schema check for the W5S/W5T verdict trees.

Encodes every branch of both frozen trees as a detector case (variables =
the derived aggregates the tree reads, domains = structural bounds,
preconditions = the ordered-tree state when the branch is reached) and
runs glm_h8_criterion_detector.judge.  All 14 branches are residual-or-
existence conditions over data-dependent quantities, so every case should
come back healthy_reachable; any RED (unreachable/tautology) is a real
pre-registration catch and must be fixed BEFORE running 1570/1571.

Read-only wrt repo state except its own product
results/w5s_w5t_h8_schema_1570.json (append-only, refuse overwrite).
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "inbox"))
import glm_h8_criterion_detector as det

OUT = ROOT / "results" / "w5s_w5t_h8_schema_1570.json"


def iv(name, lo, hi, prov):
    return {"name": name,
            "domain": {"kind": "interval", "lo": lo, "hi": hi},
            "provenance": prov}


def case(cid, variables, preconds, precond_prov, branch, branch_prov,
         instance):
    return {"criterion_id": cid, "variables": variables,
            "preconditions": preconds,
            "precondition_provenance": precond_prov,
            "confirm_branch": branch, "branch_provenance": branch_prov,
            "expected": "healthy_reachable", "instance": instance}


CASES = [
    # ---- W5S tree (docs/1570 s2), ordered branches ----
    case(
        "w5s_g0_drift_fail",
        [iv("g0_ok", 0, 1, "G0 双门全过为 1、任一败为 0（二值标志，1570 §一）")],
        [], [],
        "g0_ok < 1",
        "1570 树分支 1：重放门或规模门任一败（g0_ok=0 在域内可达）",
        "docs/1570 §二 W5S_G0_drift_fail"),
    case(
        "w5s_g5_no_denominator",
        [iv("n_base_A", 0, 100000, "带 A 基线认证数（非负计数）"),
         iv("min_cand_ncert", 0, 100000, "候选格最小认证数（非负计数）")],
        [], [],
        "n_base_A <= 0 or min_cand_ncert <= 0",
        "1570 树分支 2：n_base==0 或候选格认证全 0（0 在两域内可达）",
        "docs/1570 §二 W5S_G5_no_denominator"),
    case(
        "w5s_res_below_30k",
        [iv("max_cand_ncert", 1, 100000, "两带候选格最大认证数（RES 分支仅在分母存在时触达）")],
        ["max_cand_ncert >= 1"],
        ["树序保证：RES 分支仅在 G5 未触发（分母存在）后评估（docs/1570 §二序）"],
        "max_cand_ncert < 30000",
        "1570 树分支 3：分辨率不足（max<30000，如 15000 在域内可达）",
        "docs/1570 §二 W5S_RES_below_30k"),
    case(
        "w5s_j1_strict_two_bands",
        [iv("same_cell_strict_both", 0, 1, "存在同格名在两带都 strict 为 1（二值标志）"),
         iv("max_cand_ncert", 30000, 100000, "候选格最大认证数（树序：此分支前 RES 已排除）")],
        ["max_cand_ncert >= 30000"],
        ["树序保证：J1_strict 分支仅在 max≥30000 后评估（docs/1570 §二序）"],
        "same_cell_strict_both >= 1",
        "1570 树分支 4：同格两带 strict（标志=1 可达，0/1 域两点均在）",
        "docs/1570 §二 W5S_J1_strict_two_bands"),
    case(
        "w5s_j1_strict_one_band",
        [iv("strict_any", 0, 1, "任一带存在 strict 格为 1"),
         iv("same_cell_strict_both", 0, 1, "同格两带 strict 为 1"),
         iv("max_cand_ncert", 30000, 100000, "候选格最大认证数")],
        ["max_cand_ncert >= 30000", "same_cell_strict_both < 1"],
        ["树序保证：本分支前同格两带 strict 已排除（docs/1570 §二序）"],
        "strict_any >= 1",
        "1570 树分支 5：恰一带 strict（strict_any=1 ∧ both=0 可达）",
        "docs/1570 §二 W5S_J1_strict_one_band"),
    case(
        "w5s_j1_point_only",
        [iv("point_j1_any", 0, 1, "任一带存在点估计 J1 格为 1"),
         iv("strict_any", 0, 1, "任一带存在 strict 格为 1"),
         iv("max_cand_ncert", 30000, 100000, "候选格最大认证数")],
        ["max_cand_ncert >= 30000", "strict_any < 1"],
        ["树序保证：本分支前 strict 已排除（docs/1570 §二序）"],
        "point_j1_any >= 1",
        "1570 树分支 6：无 strict 但有点估计 J1（标志=1 可达）",
        "docs/1570 §二 W5S_J1_point_only"),
    case(
        "w5s_j2_pooled_strict",
        [iv("j2_pooled_ok", 0, 1, "同格两带 pooled 点率与 CP 上界都 ≤1e-3 且两带 ret/surv 达标为 1"),
         iv("point_j1_any", 0, 1, "任一带存在点估计 J1 格为 1"),
         iv("max_cand_ncert", 30000, 100000, "候选格最大认证数")],
        ["max_cand_ncert >= 30000", "point_j1_any < 1"],
        ["树序保证：本分支前 J1 各分支已排除（docs/1570 §二序）"],
        "j2_pooled_ok >= 1",
        "1570 树分支 7：J2 pooled strict（标志=1 可达，如 pooled 1/84000=1.2e-5）",
        "docs/1570 §二 W5S_J2_pooled_strict"),
    case(
        "w5s_j2_one_band",
        [iv("j2_band_any", 0, 1, "任一带存在 J2 格为 1"),
         iv("j2_pooled_ok", 0, 1, "pooled strict 为 1"),
         iv("max_cand_ncert", 30000, 100000, "候选格最大认证数")],
        ["max_cand_ncert >= 30000", "j2_pooled_ok < 1"],
        ["树序保证：本分支前 J2 pooled 已排除（docs/1570 §二序）"],
        "j2_band_any >= 1",
        "1570 树分支 8：单带 J2（j2_band_any=1 ∧ pooled=0 可达）",
        "docs/1570 §二 W5S_J2_one_band"),
    case(
        "w5s_rate_floor_above",
        [iv("rate_floor_above_flag", 0, 1, "残差分支标志：当前面全不触发时记 1"),
         iv("j2_band_any", 0, 1, "任一带存在 J2 格为 1")],
        ["j2_band_any < 1"],
        ["树序保证：残差分支=有序树 else 尾，前序分支全排除后触达（docs/1570 §二序）；以独立标志变量编码残差语义，避免把恒真余集写成谓词恒真"],
        "rate_floor_above_flag >= 1",
        "1570 树分支 9：两带最佳候选率均 >1e-3（残差 else，标志=1 可达）",
        "docs/1570 §二 W5S_rate_floor_above"),
    # ---- W5T tree (docs/1571 s2), ordered branches ----
    case(
        "w5t_g0_drift_fail",
        [iv("g0_ok", 0, 1, "G0 双门全过为 1、任一败为 0（二值标志，1571 §一）")],
        [], [],
        "g0_ok < 1",
        "1571 树分支 1：任一门败（0 在域内可达）",
        "docs/1571 §二 W5T_G0_drift_fail"),
    case(
        "w5t_g5_no_denominator",
        [iv("n_base_C", 0, 100000, "带 C 基线认证数"),
         iv("min_cand_ncert", 0, 100000, "候选格最小认证数")],
        [], [],
        "n_base_C <= 0 or min_cand_ncert <= 0",
        "1571 树分支 2：分母为零（0 在域内可达）",
        "docs/1571 §二 W5T_G5_no_denominator"),
    case(
        "w5t_j1_sample_zero_two",
        [iv("j1_both", 0, 1, "两带各自存在 rate==0 ∧ ret ∧ surv 候选格为 1"),
         iv("n_base_C", 1, 100000, "带 C 基线认证数（树序：分母已存在）")],
        ["n_base_C >= 1"],
        ["树序保证：本分支在 G5 未触发后评估（docs/1571 §二序）"],
        "j1_both >= 1",
        "1571 树分支 3：两带采样级 J1（标志=1 可达；80 命级 rate==0 预期常见，预声明采样零）",
        "docs/1571 §二 W5T_J1_sample_zero_two"),
    case(
        "w5t_j2_sample_two",
        [iv("j2_both", 0, 1, "两带各自存在 J2 格为 1"),
         iv("j1_both", 0, 1, "两带采样级 J1 为 1"),
         iv("n_base_C", 1, 100000, "带 C 基线认证数")],
        ["n_base_C >= 1", "j1_both < 1"],
        ["树序保证：本分支前 J1 两带已排除（docs/1571 §二序）"],
        "j2_both >= 1",
        "1571 树分支 4：两带采样级 J2（标志=1 ∧ j1_both=0 可达）",
        "docs/1571 §二 W5T_J2_sample_two"),
    case(
        "w5t_above",
        [iv("above_flag", 0, 1, "残差分支标志：两带连采样级 J2 都不出时记 1"),
         iv("j2_both", 0, 1, "两带采样级 J2 为 1")],
        ["j2_both < 1"],
        ["树序保证：残差 else 尾（docs/1571 §二序）；独立标志变量编码残差语义"],
        "above_flag >= 1",
        "1571 树分支 5：σ=0.02 剂量-响应断裂（残差 else，标志=1 可达）",
        "docs/1571 §二 W5T_above"),
]


def main():
    results = []
    for c in CASES:
        r = det.judge(c)
        results.append({"criterion_id": c["criterion_id"],
                        "verdict": r["verdict"],
                        "expected": c["expected"],
                        "pass": r["verdict"] == c["expected"],
                        "gate_color": det.gate_color(r["verdict"]),
                        "instance": c.get("instance", "")})
    n_pass = sum(1 for r in results if r["pass"])
    all_pass = n_pass == len(results)
    all_green = all(r["gate_color"] == "GREEN" for r in results)
    payload = {
        "probe": "w5s_w5t_h8_schema", "date": "2026-11-17",
        "docs": "1570/1571",
        "n_cases": len(results), "n_pass": n_pass, "all_pass": all_pass,
        "all_green": all_green,
        "note": "all 14 branches are existence-or-residual conditions over "
                "data-dependent aggregates with wide structural domains; "
                "expected healthy_reachable (GREEN) for each; residual "
                "else-branches encoded via independent flag variables so "
                "the residual semantics is not written as an always-true "
                "predicate (制度补丁 ①确认分支可达)",
        "results": results,
        "verdict": "H8_all_reachable" if (all_pass and all_green)
        else "H8_catch_review_needed",
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("verdict:", payload["verdict"], "|", n_pass, "/", len(results),
          "green:", all_green)
    for r in results:
        print(" ", r["criterion_id"], r["verdict"],
              "PASS" if r["pass"] else "FAIL", r["gate_color"])
    print("wrote", OUT.name)
    return 0 if (all_pass and all_green) else 1


if __name__ == "__main__":
    raise SystemExit(main())
