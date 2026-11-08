"""docs/385: map census branches to action kinds (code-confirmed) and recompute shares.

Code facts (scripts/curiosity_exploration.py):
  L1318 move_full  -> MOVE      L1323 rest_hold -> REST (a branch, not a kind)
  L1368 rest       -> REST      L1330 target_chain / L1336 target_frontier -> MOVE
  L1361 gamble_entity -> MOVE   L1154 forage -> FORAGE   L1136 flee -> MOVE
So rest_hold is a DECISION BRANCH of the REST action, not an independent action: the
A/B ambiguity in docs/383/384 dissolves, and shares must be computed per action KIND.

output: results/action_mix_by_kind_v2_20261110.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"

KIND = {
    "forage": "FORAGE",
    "rest": "REST", "rest_hold": "REST", "rest_floor": "REST",
    "move_full": "MOVE", "target_chain": "MOVE", "target_frontier": "MOVE",
    "gamble_entity": "MOVE", "flee": "MOVE",
    "probe": "SENSE", "self_pred_follow": "SENSE",
    "plan_chain": "PLAN", "plan_frontier": "PLAN", "plan_hook_chain": "PLAN",
    "plan_hook_frontier": "PLAN",
}


def main() -> int:
    out_path = R / "action_mix_by_kind_v2_20261110.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    d = json.loads((R / "action_mix_20261110.json").read_text(encoding="utf-8"))
    t, steps = d["census_totals"], d["steps_total"]

    by_kind, unmapped, plan_layer = {}, {}, {}
    for k, v in t.items():
        kind = KIND.get(k)
        if kind is None:
            unmapped[k] = v
        elif kind == "PLAN":
            plan_layer[k] = v
        else:
            by_kind[kind] = by_kind.get(kind, 0) + v

    shares = {k: v / steps for k, v in by_kind.items()}
    accounted = sum(by_kind.values())
    out = {
        "registry": "docs/385",
        "steps_total": steps,
        "by_kind_counts": by_kind,
        "by_kind_shares": shares,
        "plan_layer_counts": plan_layer,
        "plan_layer_share_of_steps": sum(plan_layer.values()) / steps,
        "unmapped_branches": unmapped,
        "accounted_steps": accounted,
        "unaccounted_share": 1.0 - accounted / steps,
        "note": ("rest_hold is a decision branch of REST (L1318/1323/1368), not a separate "
                 "action; PLAN keys are a second layer and are excluded from action shares"),
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for k in sorted(shares, key=lambda x: -shares[x]):
        print(f"{k:7s} {shares[k]:.4f}")
    print("unaccounted %.4f | unmapped %s" % (out["unaccounted_share"], unmapped))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
