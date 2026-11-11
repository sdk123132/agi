"""docs/816: for each registered claim (C01..C12), ask whether the 748-788 result docs
mention its topic at all, and whether a "gap marker" sits next to that mention.

Read only. Writes results/gap_audit_20261120.json.
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REG = os.path.join(ROOT, "results", "claims_registry_forward_20261120_d.json")
OUT = os.path.join(ROOT, "results", "gap_audit_20261120.json")

SCAN = ["748", "752", "756", "760", "764", "768", "772", "776", "780", "784", "788"]
MARKERS = ("缺口", "下一步", "没做", "未做", "留到", "没测", "没跑", "欠", "应该补", "待")
WINDOW = 300


def doc_path(num: str) -> str:
    d = os.path.join(ROOT, "docs")
    for name in sorted(os.listdir(d)):
        if name.startswith(num + "_") and name.endswith(".md"):
            return os.path.join(d, name)
    raise FileNotFoundError(num)


def scan_doc(text: str, keywords: list[str]) -> dict:
    hits, positions = [], []
    for kw in keywords:
        i = text.find(kw)
        if i >= 0:
            hits.append(kw)
            positions.append(i)
    near = []
    for i in positions:
        lo, hi = max(0, i - WINDOW), i + WINDOW
        seg = text[lo:hi]
        for m in MARKERS:
            if m in seg:
                near.append(m)
    return {"hits": len(hits), "matched": hits, "full_mention": len(hits) == len(keywords),
            "markers_near": sorted(set(near))}


def main() -> int:
    reg = json.load(open(REG, encoding="utf-8"))
    claims = reg["claims"]
    docs = {n: open(doc_path(n), encoding="utf-8").read() for n in SCAN}

    v1 = all(len(t) > 0 for t in docs.values()) and len(docs) == len(SCAN)

    rows, counts = [], {"aware": 0, "mention_only": 0, "absent": 0}
    for c in claims:
        kws = c["keywords"]
        per = {}
        for n, text in docs.items():
            per[n] = scan_doc(text, kws)
        full = [n for n, r in per.items() if r["full_mention"]]
        aware = [n for n in full if per[n]["markers_near"]]
        if aware:
            label = "aware"
        elif full:
            label = "mention_only"
        else:
            label = "absent"
        counts[label] += 1
        rows.append({
            "id": c["id"], "claim": c["claim"][:110], "keywords": kws,
            "docs_with_full_mention": full,
            "docs_with_marker": aware,
            "markers": sorted({m for n in aware for m in per[n]["markers_near"]}),
            "label": label,
            "per_doc_hits": {n: per[n]["hits"] for n in docs},
        })

    v2 = sum(counts.values()) == len(claims)
    res = {
        "registry": "docs/816",
        "scan_set": SCAN, "docs_found": len(docs),
        "doc_chars": {n: len(t) for n, t in docs.items()},
        "window": WINDOW, "markers": list(MARKERS),
        "claims": rows,
        "counts": counts,
        "v1_scan_complete": bool(v1),
        "v2_labels_partition": bool(v2),
        "predicted": "absent<=2, aware<=4, majority mention_only",
        "prediction_holds": bool(counts["absent"] <= 2 and counts["aware"] <= 4),
        "lives_used": 0,
    }
    if not (v1 and v2):
        res["verdict"] = "gap_audit_broken"
    else:
        res["verdict"] = "gap_audit_holds"
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("docs %d | chars %d..%d" % (len(docs), min(map(len, docs.values())), max(map(len, docs.values()))))
    for r in rows:
        print("  %s %-12s full=%s marker=%s" % (r["id"], r["label"], r["docs_with_full_mention"], r["docs_with_marker"]))
    print("counts", counts, "| V1", v1, "V2", v2)
    print("verdict", res["verdict"], "| prediction_holds", res["prediction_holds"])
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
