"""docs/497: machine-readable band ledger, derived from what the results files actually used.

The state file's "used bands" line dates from 2026-11-09; since then this line consumed
984000-1020500 across several experiments, and each round re-audits by grepping the repo.
This builds the ledger from the authoritative record: every results/*.json that lists its
blocks (fields: blocks / band / bands / row["block"]).

Output: results/band_ledger_20261113.json
  ranges      contiguous runs of used bands
  next_free   first band after each run (candidate, still to be grep-checked)
  per_block   which files used which band

Only numbers actually present in results/ are "used"; this is a usage record, not a
availability map - docs/200's lesson (grep is not the instrument) still applies to docs.
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results")


def collect(obj, src, out):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("blocks", "band", "bands") and isinstance(v, (int, list)):
                vals = v if isinstance(v, list) else [v]
                for x in vals:
                    if isinstance(x, int) and 900000 <= x <= 1100000:
                        out.setdefault(x, set()).add(src)
            elif k == "block" and isinstance(v, int) and 900000 <= v <= 1100000:
                out.setdefault(v, set()).add(src)
            else:
                collect(v, src, out)
    elif isinstance(obj, list):
        for v in obj:
            collect(v, src, out)


def main() -> int:
    out_path = os.path.join(R, "band_ledger_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    used = {}
    files = 0
    for f in sorted(os.listdir(R)):
        if not f.endswith(".json") or f.startswith("band_ledger"):
            continue
        try:
            obj = json.load(open(os.path.join(R, f), encoding="utf-8"))
        except Exception:
            continue
        n0 = len(used)
        collect(obj, f, used)
        files += 1
        _ = n0
    bands = sorted(used)
    runs = []
    for b in bands:
        if runs and b - runs[-1][1] <= 100:
            runs[-1][1] = b
            runs[-1][2].append(b)
        else:
            runs.append([b, b, [b]])
    out = {"registry": "docs/497", "files_scanned": files,
           "bands_used": len(bands),
           "ranges": [{"from": r[0], "to": r[1], "count": len(r[2]),
                       "next_free": r[1] + 100} for r in runs],
           "per_band": {str(b): sorted(used[b]) for b in bands}}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("files %d | bands used %d | ranges %d" % (files, len(bands), len(runs)))
    for r in out["ranges"]:
        print("  %d .. %d  (%d)  next free %d" % (r["from"], r["to"], r["count"], r["next_free"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
