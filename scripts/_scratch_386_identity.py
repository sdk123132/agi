"""docs/386: check whether "action layer sums to 1.0" is a real check or an identity.

Every step increments exactly one focus-branch counter by design (docs/109 2.2), so the
sum is 1.0 by construction. This script prints the per-branch table and states the
identity explicitly, plus the zero-valued branches (F164).

output: results/action_branch_identity_20261110.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"

FOCUS = ["target_chain", "target_frontier", "flee", "forage",
         "rest_hold", "rest_floor", "move_full", "gamble_entity",
         "rest", "self_pred_follow"]


def main() -> int:
    out_path = R / "action_branch_identity_20261110.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    d = json.loads((R / "action_mix_20261110.json").read_text(encoding="utf-8"))
    t, steps = d["census_totals"], d["steps_total"]

    focus_sum = sum(t.get(k, 0) for k in FOCUS)
    out = {
        "registry": "docs/386",
        "steps_total": steps,
        "per_branch": {k: {"count": t.get(k, 0), "share": t.get(k, 0) / steps} for k in FOCUS},
        "focus_branch_sum": focus_sum,
        "focus_sum_equals_steps": focus_sum == steps,
        "identity_note": ("sum == steps by construction: each step increments exactly one "
                          "FOCUS_BRANCHES counter, so 'no unaccounted steps' is not a check"),
        "move_is_residual": {
            "value": t.get("target_chain", 0) + t.get("target_frontier", 0)
                     + t.get("move_full", 0) + t.get("gamble_entity", 0) + t.get("flee", 0),
            "note": "there is no 'move' counter; MOVE in docs/385 was a derived sum",
        },
        "zero_branches": [k for k in FOCUS if t.get(k, 0) == 0],
        "census_keys_not_in_focus": sorted(set(t) - set(FOCUS) - {"plan_chain", "plan_frontier"}),
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for k in FOCUS:
        print(f"{k:18s} {t.get(k,0):6d}  {t.get(k,0)/steps:.4f}")
    print("sum %d vs steps %d -> identity %s" % (focus_sum, steps, out["focus_sum_equals_steps"]))
    print("zero branches:", out["zero_branches"])
    print("keys outside focus/plan:", out["census_keys_not_in_focus"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
