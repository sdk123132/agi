"""docs/494 audit: do the block-level summaries in results/*_blocks_*.json hold up?

Recomputes, from `per_block`, everything the docs quote:
  mean, sd(n-1), se, t, 95% CI, MDE, sign counts, and delta == p3 - base per block.
t-critical is the Cornish-Fisher expansion for the 97.5% quantile (z=1.959964); for the
dfs used here (>=29) the error is < 1e-4, well inside the 1e-3 tolerance.

No episodes run. Output: results/blocks_audit_20261113.json
"""
from __future__ import annotations

import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results")
Z = 1.959963985
TOL = 1e-3


def tcrit(df: int) -> float:
    z = Z
    return (z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


def check(path):
    d = json.load(open(path, encoding="utf-8"))
    per = d.get("per_block")
    bd = d.get("block_delta")
    if not per or not bd:
        return None
    d_ = [b["delta"] for b in per]
    n = len(d_)
    mean = sum(d_) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in d_) / (n - 1))
    se = sd / math.sqrt(n)
    tc = tcrit(n - 1)
    res = {
        "file": os.path.basename(path),
        "blocks": n,
        "blocks_field": d.get("blocks"),
        "mean": {"stored": bd.get("mean"), "recomputed": round(mean, 5),
                 "ok": abs(bd.get("mean", 0) - mean) < TOL},
        "sd": {"stored": bd.get("sd"), "recomputed": round(sd, 5),
               "ok": abs(bd.get("sd", 0) - sd) < TOL},
        "t": {"stored": bd.get("t"), "recomputed": round(mean / se, 2),
              "ok": abs(bd.get("t", 0) - mean / se) < 0.01},
        "ci": {"stored": bd.get("ci95"),
               "recomputed": [round(mean - tc * se, 5), round(mean + tc * se, 5)],
               "ok": bd.get("ci95") is not None
               and abs(bd["ci95"][0] - (mean - tc * se)) < TOL
               and abs(bd["ci95"][1] - (mean + tc * se)) < TOL},
        "mde": {"stored": bd.get("mde"), "recomputed": round(tc * sd / math.sqrt(n), 5),
                "ok": bd.get("mde") is not None
                and abs(bd["mde"] - tc * sd / math.sqrt(n)) < TOL},
        "signs": {"stored": [(d.get("signs") or bd).get("positive"),
                             (d.get("signs") or bd).get("negative"),
                             (d.get("signs") or bd).get("tie")],
                  "recomputed": [sum(1 for x in d_ if x > 0), sum(1 for x in d_ if x < 0),
                                 sum(1 for x in d_ if x == 0)],
                  "ok": [(d.get("signs") or bd).get("positive"),
                         (d.get("signs") or bd).get("negative"),
                         (d.get("signs") or bd).get("tie")]
                  == [sum(1 for x in d_ if x > 0), sum(1 for x in d_ if x < 0),
                      sum(1 for x in d_ if x == 0)]},
        "delta_is_p3_minus_base": all(
            abs((b["p3"] - b["base"]) - b["delta"]) <= 0.00015 for b in per
            if "p3" in b and "base" in b),
    }
    res["all_ok"] = all(v["ok"] for k, v in res.items()
                        if isinstance(v, dict) and "ok" in v) and res["delta_is_p3_minus_base"]
    return res


def main() -> int:
    out_path = os.path.join(R, "blocks_audit_v2_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    files = sorted(f for f in os.listdir(R) if f.endswith(".json") and "blocks_" in f)
    rows = [r for r in (check(os.path.join(R, f)) for f in files) if r]
    out = {"registry": "docs/494", "audited": len(rows),
           "all_ok": all(r["all_ok"] for r in rows), "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for r in rows:
        bad = [k for k, v in r.items() if isinstance(v, dict) and v.get("ok") is False]
        print("%-38s blocks %2d %s%s" % (r["file"], r["blocks"],
                                         "OK" if r["all_ok"] else "MISMATCH",
                                         "" if not bad else " -> " + ",".join(bad)))
    print("audited %d | all_ok %s" % (len(rows), out["all_ok"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
