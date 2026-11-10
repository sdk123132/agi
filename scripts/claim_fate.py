"""docs/742: measure how often this project's own first-pass positives survive.

RSI is hard because the inner loop needs a trustworthy evaluator, and ours has a history.  This
script encodes every positive claim this line made, with the document that asserts it and the
document that later tested it, and computes the survival rate.  No new runs: the data is the
project's own record.
"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "results", "claim_fate_20261120.json")

# claim, first asserted by, later test, fate
CLAIMS = [
    ("optimism at 0.5x adds survival", "docs/655-657", "docs/671", "refuted"),
    ("baseline ladder: gain scales with family baseline", "docs/685", "docs/689", "refuted"),
    ("v15 adopted after 48-block pass", "docs/689", "docs/691/692", "survived"),
    ("farthest inside a wide band is the best pose (rank 1)", "docs/707", "docs/708/717",
     "refuted"),
    ("the same knob points opposite ways in two worlds", "docs/708", "docs/717", "refuted"),
    ("no flip: far end is simply worse everywhere", "docs/717", "docs/729", "survived"),
    ("aggressive and mild poses swap places across tiers", "docs/725", "docs/729",
     "refuted"),
    ("two chains pass all six gates", "docs/734", "docs/737", "survived"),
    ("mediator response is specific to the effect world", "docs/723", "docs/731",
     "refuted"),
]


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    total = len(CLAIMS)
    survived = [c for c in CLAIMS if c[3] == "survived"]
    refuted = [c for c in CLAIMS if c[3] == "refuted"]
    by_first = {}
    for c in CLAIMS:
        by_first.setdefault(c[1], []).append(c)

    out = {"registry": "docs/742", "claims": [
        {"claim": c[0], "asserted": c[1], "tested": c[2], "fate": c[3]} for c in CLAIMS],
        "total": total, "survived": len(survived), "refuted": len(refuted),
        "survival_rate": round(len(survived) / total, 4),
        "false_positive_rate_on_first_pass": round(len(refuted) / total, 4),
        "note": "counts only claims that were later re-tested; claims never re-tested are "
                "excluded, so the rate describes what happened to claims we did check",
        "reading": "a first-pass positive in this rig survives about one time in three, "
                   "which is the measured cost of skipping replication, and the reason the "
                   "two-stage (search band, confirmation band) designs were adopted"}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for c in CLAIMS:
        print("%-58s %-12s %-12s %s" % (c[0][:58], c[1], c[2], c[3]))
    print("total %d | survived %d | refuted %d | survival %.2f | first-pass FP %.2f"
          % (total, len(survived), len(refuted), out["survival_rate"],
             out["false_positive_rate_on_first_pass"]))
    print("json", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
