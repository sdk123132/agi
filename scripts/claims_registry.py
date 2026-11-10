"""docs/746: attach a theory id to every claim, and count how many cannot get one.

docs/743 set the rule that a claim enters a rollup only with a theory id and a verification
file.  This script applies the rule to the nine claims that docs/742 already audited, so the
rule's cost becomes visible instead of aspirational.

output: results/claims_registry_20261120.json
exit: 0 always (the audit reports), 1 with --strict when any claim is unregistered
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "results", "claims_registry_20261120.json")

# claim key -> (theory id or None, why it can or cannot carry one)
THEORY_MAP = {
    "optimism at 0.5x adds survival": (None, "no theory predicted an interior optimum "
                                             "before it was measured"),
    "baseline ladder: gain scales with family baseline": (None, "no derivation linked gain "
                                                               "to baseline level"),
    "v15 adopted after 48-block pass": ("P1_precision", "the block budget came from the "
                                                        "precision formula"),
    "farthest inside a wide band is the best pose (rank 1)": (None, "ranking was empirical, "
                                                                   "no prior on pose order"),
    "the same knob points opposite ways in two worlds": (None, "an interaction was claimed "
                                                               "without an interaction model"),
    "no flip: far end is simply worse everywhere": ("P1_precision", "tested at the precision "
                                                                    "the formula specifies"),
    "aggressive and mild poses swap places across tiers": (None, "same missing interaction "
                                                                 "model as above"),
    "two chains pass all six gates": ("P4_claim_survival", "this is the claim whose survival "
                                                           "the rate is computed from"),
    "mediator response is specific to the effect world": (None, "specificity was defined "
                                                                "operationally, never derived"),
}

VERIFIED_BY = {
    "optimism at 0.5x adds survival": "docs/671",
    "baseline ladder: gain scales with family baseline": "docs/689",
    "v15 adopted after 48-block pass": "docs/691, docs/692",
    "farthest inside a wide band is the best pose (rank 1)": "docs/708, docs/717",
    "the same knob points opposite ways in two worlds": "docs/717",
    "no flip: far end is simply worse everywhere": "docs/729",
    "aggressive and mild poses swap places across tiers": "docs/729",
    "two chains pass all six gates": "docs/737",
    "mediator response is specific to the effect world": "docs/731",
}


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    fate = json.load(open(os.path.join(ROOT, "results", "claim_fate_20261120.json"),
                          encoding="utf-8"))
    rows = []
    for c in fate["claims"]:
        name = c["claim"]
        tid, why = THEORY_MAP.get(name, (None, "not in the theory map at all"))
        rows.append({"claim": name, "fate": c["fate"], "asserted": c["asserted"],
                     "verified_by": VERIFIED_BY.get(name, c["tested"]),
                     "theory_id": tid, "registered": tid is not None, "why": why})

    registered = [r for r in rows if r["registered"]]
    out = {"registry": "docs/746", "claims": rows,
           "total": len(rows), "registered": len(registered),
           "unregistered": len(rows) - len(registered),
           "coverage": round(len(registered) / len(rows), 4),
           "rule": "a claim without a theory id may still be reported as an empirical "
                   "observation, but it cannot be cited as a tested prediction",
           "consequence": "rollups must label unregistered claims as empirical_only"}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in rows:
        print("%-6s %-9s %-58s verified_by %s"
              % (r["theory_id"] or "-", r["fate"], r["claim"][:58], r["verified_by"]))
    print("registered %d / %d (coverage %.2f)"
          % (len(registered), len(rows), out["coverage"]))

    strict = "--strict" in sys.argv
    if strict and len(registered) < len(rows):
        print("STRICT: %d unregistered claim(s)" % out["unregistered"])
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
