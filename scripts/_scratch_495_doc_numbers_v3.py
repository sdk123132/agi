"""docs/495 audit: do the numbers quoted in docs 469-494 exist in results/*.json?

Reverse check for the F233 failure mode: the JSON is right, the document transcribed a
number slightly wrong. Method:

  1. index every numeric value in results/*.json (as repr at 4 and 5 decimals);
  2. for each doc, pull every 4-5 decimal figure and look it up (tolerance 1e-6);
  3. report the misses per document as a CANDIDATE list - a miss can be a genuine
     transcription error or a legitimately derived number (ratio, percentage, mean of
     means), so this is a triage tool, not a verdict.

output: results/doc_number_audit_20261113.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results")
D = os.path.join(ROOT, "docs")
NUM = re.compile(r"\d+\.\d{4,5}")
FIRST, LAST = 469, 494


def walk(obj, out):
    if isinstance(obj, dict):
        for v in obj.values():
            walk(v, out)
    elif isinstance(obj, list):
        for v in obj:
            walk(v, out)
    elif isinstance(obj, bool):
        return
    elif isinstance(obj, (int, float)):
        out.append(float(obj))


def main() -> int:
    out_path = os.path.join(R, "doc_number_audit_v3_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    values = []
    for f in sorted(os.listdir(R)):
        if not f.endswith(".json") or f.startswith("doc_number_audit"):
            continue
        try:
            walk(json.load(open(os.path.join(R, f), encoding="utf-8")), values)
        except Exception:
            continue
    nan = sum(1 for v in values if v != v)
    values = [v for v in values if v == v]      # filter BEFORE sort: NaN breaks the order
    values.sort()
    print("indexed %d numeric values from results/ (%d NaN dropped)" % (len(values), nan))

    def found(x):
        # binary search for anything within 1e-6
        lo, hi = 0, len(values) - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            if values[mid] < x - 1e-6:
                lo = mid + 1
            elif values[mid] > x + 1e-6:
                hi = mid - 1
            else:
                return True
        return False

    rows = []
    for name in sorted(os.listdir(D)):
        m = re.match(r"(\d+)_", name)
        if not name.endswith(".md") or not m:
            continue
        no = int(m.group(1))
        if not (FIRST <= no <= LAST):
            continue
        text = open(os.path.join(D, name), encoding="utf-8", errors="replace").read()
        nums = sorted(set(NUM.findall(text)))
        miss = [n for n in nums if not found(float(n))]
        rows.append({"doc": name, "numbers": len(nums), "missing": miss})
    out = {"registry": "docs/495", "range": [FIRST, LAST],
           "indexed_values": len(values), "nan_dropped": nan, "rows": rows,
           "note": "missing = not present in any results/*.json; triage needed"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    tot = sum(r["numbers"] for r in rows)
    miss = sum(len(r["missing"]) for r in rows)
    print("docs %d | figures %d | not found %d" % (len(rows), tot, miss))
    for r in rows:
        if r["missing"]:
            print("%-52s %d/%d missing: %s"
                  % (r["doc"], len(r["missing"]), r["numbers"], ",".join(r["missing"][:8])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
