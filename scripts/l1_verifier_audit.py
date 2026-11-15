"""Two controls on the L1 exhaustive toy (docs/106).

A. Verifier window scan: how often does the counterfactual verifier actually
   reject an update, as the shadow-replay window grows? If rejection stays
   near zero, "independent verification + rollback" is a rubber stamp.
B. Transfer of the surviving closed loops: move the world's regime switch
   from t=40 to t=20 and re-run ONLY the rules that passed all four criteria.
   Quantifies how brittle a solution found inside a closed language is.

Run: .venv\\Scripts\\python.exe scripts\\l1_verifier_audit.py
"""
from __future__ import annotations

import json
import sys
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import scripts.l1_exhaustive as m  # noqa: E402

WINDOWS = (1, 2, 4, 8, 16, 30)
RULES = list(product((0, 1, 2), repeat=9))


def scan(window: int) -> dict:
    m.SHADOW = window
    rej_rules = all_four = rej_events = acc_events = 0
    for rule in RULES:
        r = m.run_life(rule)
        rej_events += r["rejected"]
        acc_events += r["accepted"]
        if r["rejected"] > 0:
            rej_rules += 1
        if m.passes(r):
            all_four += 1
    return {"window": window,
            "rules_with_a_rejection": rej_rules,
            "rejection_rate": round(rej_rules / len(RULES), 5),
            "rejected_updates": rej_events,
            "accepted_updates": acc_events,
            "all_four": all_four}


def main() -> None:
    print("=== A: counterfactual verifier window ===", flush=True)
    print(f"{'window':>7} {'rules w/ rejection':>19} {'rate':>8} "
          f"{'rejected':>9} {'accepted':>9} {'all_four':>9}", flush=True)
    rows = []
    for w in WINDOWS:
        r = scan(w)
        rows.append(r)
        print(f"{r['window']:>7} {r['rules_with_a_rejection']:>19} "
              f"{r['rejection_rate']:>8.4f} {r['rejected_updates']:>9} "
              f"{r['accepted_updates']:>9} {r['all_four']:>9}", flush=True)

    print("\n=== B: transfer the passing closed loops ===", flush=True)
    m.SHADOW = 8
    m.SWITCH = 40
    passing = [rule for rule in RULES if m.passes(m.run_life(rule))]
    m.SWITCH = 20
    alive = sum(1 for rule in passing if m.run_life(rule)["alive"])
    still_pass = sum(1 for rule in passing if m.passes(m.run_life(rule)))
    print(f"passing rules at switch t=40 : {len(passing)}", flush=True)
    print(f"still ALIVE  at switch t=20  : {alive} "
          f"({alive/len(passing):.3f})", flush=True)
    print(f"still all-four at switch t=20: {still_pass} "
          f"({still_pass/len(passing):.3f})", flush=True)
    m.SWITCH = 40

    out = ROOT / "results" / "l1_verifier_audit.json"
    out.write_text(json.dumps({"version": "L1-verifier-audit",
                               "window_scan": rows,
                               "transfer": {"passing_at_40": len(passing),
                                            "alive_at_20": alive,
                                            "all_four_at_20": still_pass}},
                              indent=2))
    print(f"\nsaved -> {out}")


if __name__ == "__main__":
    main()
