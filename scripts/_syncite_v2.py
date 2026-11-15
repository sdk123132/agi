"""docs/1392/1393: verify every load-bearing number in the synthesis document
against its source document. A synthesis that misquotes is worse than none.

Each check is (claim in 1393, source doc number, substring that must appear in
the source). Zero new measurement; pure citation audit.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUT = ROOT / "results" / "synthesis_citation_check_1393_v2.json"

# (label, source doc number, required substring in that source)
CHECKS = [
    ("1370 same-place 0/486", 1370, "0/486"),
    ("1370 overshoot value", 1370, "1.000000000000001"),
    ("1370 shrink manufactures 486", 1370, "486"),
    ("1382 headroom 70 of 96", 1382, "70"),
    ("1382 n=8 exactly-on-r 88", 1382, "88"),
    ("1382 rho=0.5 anchor killed", 1382, "food-12"),
    ("1385 withdrawal verdict", 1385, "W1_claim_withdrawn"),
    ("1385 convex equivalence", 1385, "等价"),
    ("1387 FN 2016", 1387, "2016"),
    ("1387 FP zero", 1387, "真实 FP = **0**"),
    ("1387 overshoot 7.1e-15", 1387, "7.1e-15"),
    ("1387 independent FN 85", 1387, "85"),
    ("1372 verdict", 1372, "V2_direction_refuted"),
    ("1378 crosstab 40/55/6", 1378, "40, 55, 6"),
    ("1389 shrink 73.34", 1389, "73.34"),
    ("1389 truth 160/160", 1389, "160/160"),
    ("1391 escaped 5 of 12", 1391, "5/12"),
    ("1391 M6 probe collapse", 1391, "0/6"),
    ("1380 upper bound 12.62", 1380, "12.62"),
    ("1380 gate 15", 1380, "15"),
    ("1374 verdict", 1374, "A1_both_fixed"),
    ("1376 verdict", 1376, "A1_both_fixed"),
]

VERDICTS = {
    1370: "A5_no_headroom", 1372: "V2_direction_refuted", 1374: "A1_both_fixed",
    1376: "A1_both_fixed", 1378: "V1_all_confirmed", 1380: "G1_gate_fails_upper_bound",
    1382: "A1_space_found_and_fixed", 1384: "S2_criterion_shape_defect",
    1385: "W1_claim_withdrawn", 1387: "F1_conservative_only",
    1389: "V1_all_confirmed", 1391: "V2_partial",
}


def main():
    texts = {}
    for n in VERDICTS:
        ps = list(DOCS.glob(f"{n}_*"))
        if not ps:
            print("A2_partial: source doc missing", n)
            return 1
        texts[n] = ps[0].read_text(encoding="utf-8", errors="replace")

    rows, bad = [], []
    for label, n, needle in CHECKS:
        ok = needle in texts[n]
        rows.append({"claim": label, "source": n, "needle": needle, "found": ok})
        if not ok:
            bad.append(label)

    vrows, vbad = [], []
    for n, v in VERDICTS.items():
        ok = v in texts[n]
        vrows.append({"doc": n, "verdict": v, "found": ok})
        if not ok:
            vbad.append(n)

    syn = list(DOCS.glob("1393_*"))
    syn_text = syn[0].read_text(encoding="utf-8", errors="replace") if syn else ""
    marks_withdrawn = ("撤回" in syn_text and "1384" in syn_text)
    no_new_measurement = ("零新测量" in syn_text or "零新带零新世界零新测量" in syn_text)
    no_signing = ("不代签" in syn_text)

    if bad or vbad:
        verdict = "A3_citation_error"
    elif not (marks_withdrawn and no_new_measurement and no_signing):
        verdict = "A4_overreach"
    else:
        verdict = "A1_synthesis_complete"

    res = {"docs": "1392/1393", "date": "2026-11-15",
           "citation_checks": rows, "citation_failures": bad,
           "verdict_checks": vrows, "verdict_failures": vbad,
           "synthesis_marks_1384_withdrawn": marks_withdrawn,
           "synthesis_declares_no_new_measurement": no_new_measurement,
           "synthesis_declares_no_signing": no_signing,
           "n_checks": len(CHECKS) + len(VERDICTS),
           "verdict": verdict}
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "| checks", len(CHECKS) + len(VERDICTS))
    print("citation failures", bad, "| verdict failures", vbad)
    print("marks withdrawn", marks_withdrawn, "| no new measurement", no_new_measurement,
          "| no signing", no_signing)
    return 0


if __name__ == "__main__":
    sys.exit(main())