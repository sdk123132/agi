"""docs/319 (audit A2): regression gate for scripts/seg_stats.py against docs/316.

docs/316's numbers were independently recomputed from the 1,200-row ledger, so they are
the reference. The component must reproduce them bit-for-bit (tolerance 1e-9) BEFORE it
is allowed to judge anything new. If it does not, the component is wrong, not docs/316.

output: results/seg_stats_regression_20261108.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from scripts.seg_stats import segment_stats  # noqa: E402

R = ROOT / "results"
TOL = 1e-9


def main() -> int:
    out_path = R / "seg_stats_regression_20261108.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    led = json.loads((R / "segment_seed_ledger_20261108.json").read_text(encoding="utf-8"))
    ref = json.loads((R / "segment_stats_20261108.json").read_text(encoding="utf-8"))
    segs = [tuple(s) for s in led["design"]["segments"]]

    got = segment_stats(led["seed_rows"], segs, coverage_reps=0)
    g, r = got["summary"], ref["summary"]

    fields = ["E1_mean_pp", "E1_sd_pp", "E1_same_sign", "E2_mean", "E2_sd", "E2_same_sign"]
    checks, mism = [], []
    for f in fields:
        ok = abs(float(g[f]) - float(r[f])) <= TOL
        checks.append({"field": f, "component": g[f], "reference": r[f], "exact": ok})
        if not ok:
            mism.append(f)

    for key in ("E1_t7_ci", "E2_t7_ci"):
        ok = all(abs(a - b) <= TOL for a, b in zip(g[key], r[key]))
        checks.append({"field": key, "component": g[key], "reference": r[key], "exact": ok})
        if not ok:
            mism.append(key)

    # percentile depends on the RNG draw order; report but do not gate on it
    pct_note = {"E1_percentile_component": g["E1_percentile_ci"],
                "E1_percentile_reference": r["E1_percentile_ci"],
                "E2_percentile_component": g["E2_percentile_ci"],
                "E2_percentile_reference": r["E2_percentile_ci"]}

    out = {"registry": "docs/319", "reference": "results/segment_stats_20261108.json (docs/316)",
           "tolerance": TOL, "checks": checks, "mismatches": mism,
           "exact": not mism, "percentile_note": pct_note,
           "verdict_gate": got["verdict"]}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for c in checks:
        print(("OK  " if c["exact"] else "FAIL"), c["field"], c["component"], "vs", c["reference"])
    print("exact:", out["exact"], "mismatches:", mism)
    return 0 if not mism else 4


if __name__ == "__main__":
    raise SystemExit(main())
