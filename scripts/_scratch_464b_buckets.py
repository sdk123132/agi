"""docs/464 (v2): survival by initial supply within 10 steps, and the same table
inside each initial-energy scale (so the gradient is not a scale artefact).

input:  results/supply_census_20261113.json  (read-only)
output: results/supply_buckets_20261113.json (refuses to overwrite)
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"


def main() -> int:
    out_path = R / "supply_buckets_20261113.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    rows = json.loads((R / "supply_census_20261113.json").read_text(encoding="utf-8"))["rows"]

    def init_n10(r):
        s = [x for x in r["series"] if x["t"] == 0]
        return s[0]["n10"] if s else None

    overall = defaultdict(lambda: [0, 0])
    by_scale = defaultdict(lambda: [0, 0])
    for r in rows:
        n10 = init_n10(r)
        if n10 is None:
            continue
        b = min(3, n10)
        overall[b][0] += 1
        overall[b][1] += r["alive"]
        by_scale[(r["scale"], b)][0] += 1
        by_scale[(r["scale"], b)][1] += r["alive"]

    out = {
        "registry": "docs/464",
        "family": "sparse_short6",
        "lives": len(rows),
        "bucket_rule": "initial stocked resources within 10 steps at t=0; 3 = 3 or more",
        "overall": {str(b): {"n": v[0], "alive": v[1], "rate": round(v[1] / v[0], 4)}
                    for b, v in sorted(overall.items())},
        "by_scale": {"%.1f|%d" % k: {"n": v[0], "alive": v[1], "rate": round(v[1] / v[0], 4)}
                     for k, v in sorted(by_scale.items())},
        "note": "observational: n10 at t=0 is a property of the world/seed, not of the agent's choices",
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for b, v in out["overall"].items():
        print("n10=%s n=%3d alive=%3d rate=%.3f" % (b, v["n"], v["alive"], v["rate"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
