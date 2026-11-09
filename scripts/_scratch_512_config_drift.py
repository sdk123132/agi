"""docs/512 audit: does configs/policy_axisA_v7.json still describe the evidence?

The live policy config records per-family statuses and evidence strings from the 2-block /
6-block era. Since then every family has been re-measured at 31 blocks (docs/471-511).
This compares what v7 says with what the block-level files say now, and proposes a status
per family under the project's own vocabulary rules.

No config is modified: the proposal is written to results/ only.

output: results/config_drift_20261113.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results")

# current evidence: file -> (family, blocks, mean, lo, hi)
EVID = {
    "sparse_short6": ("(502+506 pooled)", 62, 0.13029, 0.11408, 0.14650),
    "sparse_8": ("p3_sparse8_family_blocks_20261113.json", 31, -0.01966, -0.04206, 0.00274),
    "sparse_short": ("p3_sparse_short_blocks_20261113.json", 31, -0.02017, -0.04261, 0.00227),
    "sparse_mid": ("p3_sparse_mid_blocks_20261113.json", 31, -0.07635, -0.10191, -0.05080),
    "sense_long": ("p3_sense_long_blocks_20261113.json", 31, -0.04865, -0.06738, -0.02992),
}


def status_of(mean, lo, hi, mde, blocks):
    """project vocabulary: >=6 blocks; significant needs CI off 0 and p<0.05 (p not stored
    per family here, so report the weaker of the two readings)."""
    if lo > 0:
        return "significant better" if blocks >= 6 else "better"
    if hi < 0:
        return "significant worse" if blocks >= 6 else "worse"
    if abs(mean) < mde:
        return "below the gate"
    return "direction only"


def main() -> int:
    out_path = os.path.join(R, "config_drift_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    v7 = json.load(open(os.path.join(ROOT, "configs", "policy_axisA_v7.json"),
                        encoding="utf-8"))["per_family"]
    rows = []
    for fam, (src, blocks, mean, lo, hi) in EVID.items():
        mde = 0.0
        p = os.path.join(R, src) if src.endswith(".json") else None
        if p and os.path.exists(p):
            mde = json.load(open(p, encoding="utf-8"))["block_delta"]["mde"]
        rows.append({"family": fam,
                     "v7_status": v7.get(fam, {}).get("status"),
                     "v7_flag": v7.get(fam, {}).get("plan_full_lo"),
                     "now_source": src, "now_blocks": blocks,
                     "now_mean": mean, "now_ci": [lo, hi], "now_mde": mde,
                     "now_status": status_of(mean, lo, hi, mde, blocks),
                     "drift": (v7.get(fam, {}).get("status") or "") != status_of(mean, lo, hi, mde, blocks)})
    out = {"registry": "docs/512", "config": "configs/policy_axisA_v7.json",
           "rows": rows, "stale": sum(1 for r in rows if r["drift"])}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for r in rows:
        print("%-14s v7=%-26s now=%-18s blocks %2d mean %+.5f ci [%+.5f,%+.5f] %s"
              % (r["family"], r["v7_status"], r["now_status"], r["now_blocks"], r["now_mean"],
                 r["now_ci"][0], r["now_ci"][1], "DRIFT" if r["drift"] else ""))
    print("stale %d/%d" % (out["stale"], len(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
