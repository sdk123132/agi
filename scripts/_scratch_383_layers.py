"""docs/383: verify the two-layer accounting in the action-mix census before rewriting
its conclusion. Zero new lives - reads results/action_mix_20261110.json only.

output: results/action_mix_layers_20261110.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"

ACTION_KEYS = {"forage", "rest", "rest_hold", "flee"}
PLAN_KEYS = {"plan_chain", "plan_frontier", "target_chain", "target_frontier"}


def main() -> int:
    out_path = R / "action_mix_layers_20261110.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    d = json.loads((R / "action_mix_20261110.json").read_text(encoding="utf-8"))
    totals = d["census_totals"]
    steps = d["steps_total"]
    shares = {k: v / steps for k, v in totals.items()}

    action_sum = sum(shares[k] for k in ACTION_KEYS if k in shares)
    plan_sum = sum(shares[k] for k in PLAN_KEYS if k in shares)
    other = {k: v for k, v in shares.items() if k not in ACTION_KEYS | PLAN_KEYS}

    out = {
        "registry": "docs/383",
        "steps_total": steps,
        "shares": shares,
        "layer_sums": {"action_layer": action_sum, "plan_layer": plan_sum,
                       "both_layers_total": action_sum + plan_sum},
        "keys_absent_from_disk": [k for k in ("move", "sense") if k not in totals],
        "unrecorded_share_if_rest_hold_is_action": 1.0 - (action_sum - shares.get("rest_hold", 0.0)),
        "unrecorded_share_if_rest_hold_is_annotation": 1.0 - action_sum,
        "other_keys": other,
        "rest_share_raw": d["rest_share"],
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("action layer %.4f | plan layer %.4f | both %.4f" % (
        action_sum, plan_sum, action_sum + plan_sum))
    print("absent keys:", out["keys_absent_from_disk"])
    print("unrecorded: if rest_hold is action %.4f, if annotation %.4f" % (
        out["unrecorded_share_if_rest_hold_is_action"],
        out["unrecorded_share_if_rest_hold_is_annotation"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
