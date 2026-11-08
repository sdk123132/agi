"""docs/496 (v2): near-miss test - is a quoted figure a transcription slip of a value the
doc actually owns?

v1 showed only 51.7% of figures appear in the doc's OWN artefacts, because pre-registrations
and closeouts legitimately quote earlier documents. So membership is the wrong test.

Better: for every quoted figure, find the NEAREST value in the doc's own artefacts.
  exact (<=1e-6)          -> owned
  near  (<=1e-3, not exact)-> CANDIDATE transcription slip  <- what we are hunting
  far   (> 1e-3)          -> external citation (earlier doc / derived quantity)

output: results/attribution_audit_v2_20261113.json  (refuses to overwrite)
"""
from __future__ import annotations

import bisect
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
        if f == f:
            out.append(f)


def nearest(vals, x):
    i = bisect.bisect_left(vals, x)
    best = None
    for j in (i - 1, i, i + 1):
        if 0 <= j < len(vals):
            d = abs(vals[j] - x)
            if best is None or d < best[0]:
                best = (d, vals[j])
    return best


def main() -> int:
    out_path = os.path.join(R, "attribution_audit_v2_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    rows, near_total = [], 0
    for name in sorted(os.listdir(D)):
        m = re.match(r"(\d+)_", name)
        if not name.endswith(".md") or not m:
            continue
        no = int(m.group(1))
        if not (FIRST <= no <= LAST):
            continue
        text = open(os.path.join(D, name), encoding="utf-8", errors="replace").read()
        vals = []
        for a in sorted(set(ART.findall(text))):
            p = os.path.join(ROOT, a)
            if os.path.exists(p):
                try:
                    walk(json.load(open(p, encoding="utf-8")), vals)
                except Exception:
                    pass
        vals.sort()
        nums = sorted(set(NUM.findall(text)))
        exact = near = 0
        near_list = []
        if vals:
            for n in nums:
                x = float(n)
                d, _v = nearest(vals, x)
                if d <= 1e-6:
                    exact += 1
                elif d <= 1e-3:
                    near += 1
                    near_list.append((n, round(d, 6)))
        near_total += near
        rows.append({"doc": name, "figures": len(nums), "own_exact": exact,
                     "near_miss": near, "near_list": near_list,
                     "no_artefact": not vals})
    out = {"registry": "docs/496", "range": [FIRST, LAST], "rows": rows,
           "near_miss_total": near_total}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    tot = sum(r["figures"] for r in rows)
    ex = sum(r["own_exact"] for r in rows)
    print("docs %d | figures %d | own exact %d | near-miss %d | no-artefact docs %d"
          % (len(rows), tot, ex, near_total, sum(1 for r in rows if r["no_artefact"])))
    for r in rows:
        if r["near_miss"]:
            print("%-52s %s" % (r["doc"], r["near_list"][:6]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
