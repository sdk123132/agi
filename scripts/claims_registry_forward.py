"""docs/804: the claims table moved forwards - P7 enters, and every empirical claim names the gap.

docs/790 audited eleven conclusions and found one id of eleven, which turned out to be an identity.
Since then P7 has been written before its experiment and judged.  This script merges the two into
one table: P7 enters with its real status, and each of the ten empirical claims gets a
`missing_prediction` - the specific quantity, direction and threshold that would have made it
theory-backed had it been written down before the run.

Writing the gap now does not upgrade anything.  It is bookkeeping, and the counts say so.

output: results/claims_registry_forward_20261120.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "results", "scm_claims_20261120.json")
OUT = os.path.join(ROOT, "results", "claims_registry_forward_20261120.json")

# keyed by the claim text prefix from docs/790
GAPS = {
    "the per-life Brier gate can be violated":
        "预测逐命 Brier 能把 v1/v2 分开，且 |Δ| ≥ 0.005（该设计的 MDE 量级 ≤0.002）",
    "the sign flips with the fitting half":
        "预测两半的 Δ 符号相反，且两半各自的 |Δ| ≥ 0.002",
    "a ladder judged by ordering point estimates":
        "判据事前写明只比较差值 > 该差值 MDE 的台阶（0.0017 与 0.0019 当时已可算）",
    "on a new band pair all three rungs clear":
        "预测三级 Δ 均 ≥ 各自 MDE，且 Δ(L12) ≥ 0.015",
    "three band pairs share the sign":
        "预测三对带 Δ 同号、且至少一对低于其 MDE（当时为 0.0019）",
    "sparse_mid6 has almost no arm gap":
        "预测 sparse_mid6 拟合带臂差 < 0.02（实测 0.013）",
    "the advantage crosses family":
        "预测跨族 Δ > 0，且该族拟合带臂差为负（实测 −0.037）",
    "no decision value":
        "预测策略选臂率 ≥ 0.95，即退化为常数",
    "a single threshold on E20 is harmful":
        "预测阈值规则相对常数的 gain < 0，且 |gain| ≥ 0.05",
    "the sign of which arm is better is learnable":
        "预测符号准确率 ≥ 0.65，且决策 gain 低于其 MDE",
}

P7 = {"claim": "within sparse_8 the L24 Brier advantage scales with the fit-band arm gap: "
               "g >= 0.060 gives [0.004, 0.015] and clears MDE, g <= 0.045 gives < 0.004",
      "doc": "docs/795", "theory_id": "P7_resolvability_scaling",
      "status": "holds_threshold_only", "empirical_only": False,
      "verified_by": "docs/795, docs/796",
      "why": "written before the experiment and judged on a pair fixed by position; holds only "
             "as a threshold clause because the four points are no longer monotone and the "
             "margin was 0.00027"}

# docs/812: one keyword group per claim, so citing an id without touching its topic is visible.
KEYWORDS = {
    "the transport miss is the fit-band arm gap": ["恒等式", "运输", "带差"],
    "the per-life Brier gate can be violated": ["Brier", "逐命", "违"],
    "the sign flips with the fitting half": ["符号", "翻转", "两半"],
    "a ladder judged by ordering point estimates": ["阶梯", "排序", "判据"],
    "on a new band pair all three rungs clear": ["三级", "新带", "过门"],
    "three band pairs share the sign": ["三对带", "可分辨"],
    "sparse_mid6 has almost no arm gap": ["sparse_mid6", "臂差"],
    "the advantage crosses family": ["跨族", "臂序"],
    "no decision value": ["选臂率", "常数", "决策"],
    "a single threshold on E20 is harmful": ["阈值", "E20", "反向"],
    "the sign of which arm is better is learnable": ["准确率", "收益"],
}
P7_KEYWORDS = ["P7", "臂差", "阈值"]


def keywords_for(text: str) -> list:
    for prefix, words in KEYWORDS.items():
        if text.startswith(prefix):
            return words
    return []


def gap_for(text: str) -> str | None:
    for prefix, gap in GAPS.items():
        if text.startswith(prefix):
            return gap
    return None


def main() -> int:
    out_path = OUT
    if "--out" in sys.argv:
        out_path = sys.argv[sys.argv.index("--out") + 1]
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    base = json.load(open(SRC, encoding="utf-8"))
    rows, problems = [], []
    for c in base["claims"]:
        row = dict(c)
        if row["empirical_only"]:
            gap = gap_for(row["claim"])
            if gap is None:
                problems.append(f"no gap text for: {row['claim'][:60]}")
            row["missing_prediction"] = gap
        else:
            row["missing_prediction"] = None
            row["why"] = row.get("why", "") + " (definitional: not counted as falsifiable)"
        rows.append(row)
    rows.append(dict(P7, missing_prediction=None))

    # docs/808: stable ids, assigned by position and never re-used
    # docs/812: each row also carries the keywords that make a citation checkable
    for i, r in enumerate(rows, 1):
        r["id"] = "C%02d" % i
        r["keywords"] = P7_KEYWORDS if r["doc"] == "docs/795" else keywords_for(r["claim"])

    for r in rows:
        if r["empirical_only"]:
            g = r.get("missing_prediction") or ""
            if len(g) < 20 or not re.search(r"\d", g):
                problems.append(f"gap too vague for: {r['claim'][:50]}")

    n = len(rows)
    by_id = sum(1 for r in rows if r["theory_id"])
    falsifiable = sum(1 for r in rows if r["theory_id"]
                      and r["status"] not in ("definitional", "holds_threshold_only"))
    empirical = sum(1 for r in rows if r["empirical_only"])
    out = {"registry": "docs/804", "claims": rows, "total": n,
           "coverage_by_id": round(by_id / n, 4),
           "coverage_falsifiable": round(falsifiable / n, 4),
           "empirical_only": empirical,
           "threshold_only": sum(1 for r in rows if r["status"] == "holds_threshold_only"),
           "definitional": sum(1 for r in rows if r["status"] == "definitional"),
           "problems": problems,
           "rule": "an id counts only if a prediction was written before the claim; a "
                   "definitional or threshold-only entry is recorded but never counted as verified",
           "verdict": "claims_registry_forward_complete" if not problems else "claims_registry_broken"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in rows:
        print("%-9s %-9s %-26s %s" % (r["doc"], "ID" if r["theory_id"] else "--",
                                      r["theory_id"] or "empirical_only",
                                      (r.get("missing_prediction") or "")[:52]))
    print("total %d | by_id %.4f | falsifiable %.4f | empirical %d | problems %s"
          % (n, by_id / n, falsifiable / n, empirical, problems or "none"))
    print("verdict", out["verdict"])
    print("json", out_path)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
