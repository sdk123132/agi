"""docs/496 audit: do a doc's numbers come from ITS OWN artefacts, not just from somewhere?

docs/495 checked "does this figure exist in any results/*.json" - which cannot catch a
number quoted in the wrong document (crosstalk). This narrows the index per document:
parse the `产物：` line, take every backticked results/*.json it names, index only those,
and check the doc's own 4-5 decimal figures against them.

A miss here is a CANDIDATE for crosstalk or for an external citation (earlier docs); the
report keeps both the own-file hit count and the list of misses so triage stays possible.

output: results/attribution_audit_20261113.json  (refuses to overwrite)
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
ART = re.compile(r"results/[A-Za-z0-9_]+\.json")
FIRST, LAST = 469, 495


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
        f = float(obj)
        if f == f:          # drop NaN BEFORE sorting: NaN breaks the sort order
            out.append(f)


def main() -> int:
    out_path = os.path.join(R, "attribution_audit_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    rows = []
    for name in sorted(os.listdir(D)):
        m = re.match(r"(\d+)_", name)
        if not name.endswith(".md") or not m:
            continue
        no = int(m.group(1))
        if not (FIRST <= no <= LAST):
            continue
        text = open(os.path.join(D, name), encoding="utf-8", errors="replace").read()
        arts = sorted(set(ART.findall(text)))
        vals = []
        used = []
        for a in arts:
            p = os.path.join(ROOT, a)
            if not os.path.exists(p):
                continue
            try:
                walk(json.load(open(p, encoding="utf-8")), vals)
                used.append(os.path.basename(a))
            except Exception:
                continue
        vals.sort()
        nums = sorted(set(NUM.findall(text)))

        def found(x):
            lo, hi = 0, len(vals) - 1
            while lo <= hi:
                mid = (lo + hi) // 2
                if vals[mid] < x - 1e-6:
                    lo = mid + 1
                elif vals[mid] > x + 1e-6:
                    hi = mid - 1
                else:
                    return True
            return False

        miss = [n for n in nums if not found(float(n))]
        rows.append({"doc": name, "artefacts": used, "figures": len(nums),
                     "own_hits": len(nums) - len(miss), "misses": miss})
    out = {"registry": "docs/496", "range": [FIRST, LAST], "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    tot = sum(r["figures"] for r in rows)
    hit = sum(r["own_hits"] for r in rows)
    print("docs %d | figures %d | own-artefact hits %d (%.1f%%) | miss %d"
          % (len(rows), tot, hit, 100.0 * hit / max(1, tot), tot - hit))
    for r in rows:
        if r["misses"]:
            print("%-52s %2d/%2d miss: %s"
                  % (r["doc"], len(r["misses"]), r["figures"], ",".join(r["misses"][:6])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
