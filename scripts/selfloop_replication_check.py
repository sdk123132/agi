"""docs/736: judge the replication - same six gates on fresh bands, plus a consistency band.

The two chains that reached the last gate in docs/734 are re-run on six new bands per world.
A chain replicates only if it clears the same six gates again AND its parent-link estimate
lands within two pooled standard errors of the original.

output: results/causal_chain_replication_check_20261120.json
        configs/selfloop_proposals/chain_replicated_20261120.json (only if replicated)
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEW = os.path.join(ROOT, "results", "causal_chain_framework_v7_20261120.json")
OLD = os.path.join(ROOT, "results", "causal_chain_framework_v6_20261119_b.json")
OUT = os.path.join(ROOT, "results", "causal_chain_replication_check_20261120.json")
PROP = os.path.join(ROOT, "configs", "selfloop_proposals", "chain_replicated_20261120.json")
T5 = 2.571
CHAINS = ("early_reserve", "early_intake")


def se_from_ci(ci):
    return (ci[1] - ci[0]) / (2 * T5)


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    new = json.load(open(NEW, encoding="utf-8"))
    old = json.load(open(OLD, encoding="utf-8"))

    rows = {}
    replicated = []
    for name in CHAINS:
        ev_new, ev_old = new["chains"][name], old["chains"][name]
        a_new = ev_new["A_parent_to_child"]["contrast"]
        a_old = ev_old["A_parent_to_child"]["contrast"]
        gates_new = {
            "A": ev_new["A_parent_to_child"]["pass"],
            "B": ev_new["B_child_to_outcome"]["pass"],
            "C": ev_new["C_biological_sign"]["pass"],
            "D": ev_new["D_direction"]["ok"],
            "E2": ev_new["E_specificity"]["E2_quantified"]["pass"],
            "F": ev_new["F_selection"]["pass"]}
        all_gates = all(gates_new.values())
        se_new, se_old = se_from_ci(a_new["ci95"]), se_from_ci(a_old["ci95"])
        diff = abs(a_new["mean"] - a_old["mean"])
        band = 2 * (se_new ** 2 + se_old ** 2) ** 0.5
        consistent = diff <= band
        ok = bool(all_gates and consistent)
        if ok:
            replicated.append(name)
        rows[name] = {"gates": gates_new, "all_gates": all_gates,
                      "a_new": a_new["mean"], "ci_new": a_new["ci95"], "se_new": round(se_new, 4),
                      "a_old": a_old["mean"], "ci_old": a_old["ci95"], "se_old": round(se_old, 4),
                      "abs_diff": round(diff, 4), "consistency_band": round(band, 4),
                      "consistent": bool(consistent), "replicated": ok}

    verdict = ("replicated" if len(replicated) == len(CHAINS) else
               "partially_replicated" if replicated else "not_replicated")
    out = {"registry": "docs/736", "new_run": os.path.basename(NEW),
           "old_run": os.path.basename(OLD),
           "bands": {k: v.get("bands") for k, v in new["worlds"].items()},
           "worlds": {k: {"survival": v["survival"], "total": v["total_effect"]}
                      for k, v in new["worlds"].items()},
           "chains": rows, "replicated": replicated, "verdict": verdict}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    if replicated and not os.path.exists(PROP):
        os.makedirs(os.path.dirname(PROP), exist_ok=True)
        json.dump({"proposal_id": "selfloop_chain_replicated_20261120", "line": "rsi",
                   "registry": "docs/736",
                   "kind": "causal_chain_replicated_across_two_band_pairs",
                   "chains": {k: rows[k] for k in replicated},
                   "status": "proposal_only_policy_untouched",
                   "note": "replication means stability across bands, not an independent "
                           "replication by other researchers, and not a mediation effect"},
                  open(PROP, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for name, r in rows.items():
        print("%-14s gates %s | a %.3f -> %.3f | diff %.3f vs band %.3f -> %s"
              % (name, "".join(k if v else "-" for k, v in r["gates"].items()),
                 r["a_old"], r["a_new"], r["abs_diff"], r["consistency_band"],
                 "replicated" if r["replicated"] else "no"))
    print("verdict:", verdict, "| replicated:", replicated or "none")
    print("json", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
