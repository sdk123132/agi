"""docs/1405: audit every citation in the v3 manuscript material.

The material feeds the manuscript's final wording, so a wrong document number or
verdict would go straight into the paper. docs/1404 verified only the UNREL
numbers; the remaining citations were never audited.

Checks: verdict attribution, number traceability, range validity, presence of
device limits, and consistency of the do-not-write list with existing verdicts.
Finding errors is the PURPOSE of this round, not a failure.

Read-only; the material itself (inbox) is never modified.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
MAT = ROOT / "inbox" / "glm_v3_core_material_20261115.md"
OUT = ROOT / "results" / "v3_material_citation_audit_1405_v2.json"


def load(n):
    ps = list(DOCS.glob(f"{n}_*"))
    return (ps[0], ps[0].read_text(encoding="utf-8", errors="replace")) if ps else (None, None)


# (label, doc number claimed, verdict/needle that must appear in THAT doc)
VERDICT_CLAIMS = [
    ("V15 direction verdict attributed to 1371", 1371, "V2_direction_refuted"),
    ("LIT archive verdict", 1325, "V1_replicates"),
]

# Content claims: the number/keyword must appear somewhere in the source doc.
CONTENT_CLAIMS = [
    ("minimal-loop inertia negative", 1112, "惰性"),
    ("rhythm promise -526", 1301, "526"),
    ("corridor removal", 1305, "58"),
    ("tour closure", 1329, "FAIL"),
]

# (label, doc number, number that must appear)
NUMBER_CLAIMS = [
    ("crosstab 40/55/6", 1378, "40, 55, 6"),
    ("miss rate denominators 781/8600", 1378, "781"),
    ("kill-true 1283->18", 1378, "1283"),
    ("weak discrimination 96.9%", 1134, "96.9"),
    ("holdout independence +50.04%", 1163, "50.04"),
    ("void two bands -4.70", 1189, "4.70"),
]

# The 7.2 lives/80 constructive upper bound originates in an inbox report,
# NOT in docs/ (the first draft wrongly pointed at docs/1393).
INBOX_CLAIMS = [
    ("constructive upper bound 7.2 lives/80", "glm_attack_T3_20261114.md", "7.2 命/80"),
]

RANGE = (1084, 1105)


def main():
    mat = MAT.read_text(encoding="utf-8", errors="replace")
    vrows, vbad, missing = [], [], []
    # A verdict claim must match the doc's VERDICT LINE, not merely mention the
    # string: docs/1371 lists V2_direction_refuted as a CANDIDATE branch in its
    # frozen verdict tree while having no verdict line at all (it is a
    # pre-registration). Substring matching would have missed that mis-citation.
    for label, n, needle in VERDICT_CLAIMS:
        p, t = load(n)
        if p is None:
            missing.append({"label": label, "doc": n})
            continue
        vline = next((l for l in t.split("\n") if l.startswith("- 判词")), None)
        ok = bool(vline and needle in vline)
        vrows.append({"label": label, "doc": n, "needle": needle, "found": ok,
                      "verdict_line": (vline or "<none>")[:70], "file": p.name[:60]})
        if not ok:
            vbad.append({"label": label, "doc": n, "needle": needle,
                         "verdict_line": (vline or "<none>")[:70]})

    for label, n, needle in CONTENT_CLAIMS:
        p, t = load(n)
        if p is None:
            missing.append({"label": label, "doc": n})
            continue
        if needle not in t:
            nbad.append({"label": label, "doc": n, "needle": needle})

    nrows, nbad = [], []
    for label, n, needle in NUMBER_CLAIMS:
        p, t = load(n)
        if p is None:
            missing.append({"label": label, "doc": n})
            continue
        ok = needle in t
        nrows.append({"label": label, "doc": n, "needle": needle, "found": ok})
        if not ok:
            nbad.append({"label": label, "doc": n, "needle": needle})

    irows = []
    for label, fname, needle in INBOX_CLAIMS:
        q = ROOT / "inbox" / fname
        ok = q.exists() and needle in q.read_text(encoding="utf-8", errors="replace")
        irows.append({"label": label, "source": "inbox/" + fname,
                      "needle": needle, "found": ok})
        if not ok:
            nbad.append({"label": label, "source": fname, "needle": needle})

    # range validity
    present = [n for n in range(RANGE[0], RANGE[1] + 1) if list(DOCS.glob(f"{n}_*"))]
    range_ok = len(present) >= 15

    # limits present in each of the three contribution sentences
    limits = {
        "toy_or_replay_limit": ("玩具" in mat and "已消耗行重放" in mat),
        "semantic_limit_M6": ("M6" in mat and "语义" in mat),
        "scripts_mirror_limit": ("scripts 镜像" in mat or "scripts/玩具" in mat),
        "not_adopted_not_sent": ("不外发" in mat and "投稿须 owner" in mat),
        "negative_results_kept": ("负结果" in mat),
    }
    limits_ok = all(limits.values())

    # do-not-write list consistency: material must NOT endorse the V15 reversal
    dnw_ok = ("RED 的 V15 翻案" in mat)

    # locate the correct home of the V15 verdict for the correction suggestion
    correct_home = None
    for n in (1371, 1372):
        p, t = load(n)
        if t and re.search(r"判词[：:].*V2_direction_refuted", t):
            correct_home = n

    if missing:
        verdict = "B4_doc_missing"
    elif vbad or nbad:
        verdict = "B2_citation_errors_found"
    elif not (limits_ok and dnw_ok and range_ok):
        verdict = "B3_limits_missing"
    else:
        verdict = "B1_audit_clean"

    res = {
        "docs": "1405", "date": "2026-11-15",
        "verdict_claims": vrows, "verdict_errors": vbad,
        "number_claims": nrows, "number_errors": nbad,
        "inbox_source_claims": irows,
        "range_1084_1105_present": len(present), "range_ok": range_ok,
        "limits": limits, "limits_ok": limits_ok,
        "do_not_write_consistent": dnw_ok,
        "missing_docs": missing,
        "V15_verdict_correct_doc": correct_home,
        "verdict": verdict,
        "scope": "citation/verdict/number/limit audit only; NOT manuscript prose review; "
                 "section 2.10 external references NOT checked (owner item); "
                 "audit passing does NOT mean adopted or submittable",
    }
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict)
    print("verdict errors:", json.dumps(vbad, ensure_ascii=False))
    print("number errors:", json.dumps(nbad, ensure_ascii=False))
    print("range present", len(present), "| limits ok", limits_ok, "| dnw ok", dnw_ok)
    print("V15 verdict actually lives in docs/", correct_home)
    return 0


if __name__ == "__main__":
    sys.exit(main())