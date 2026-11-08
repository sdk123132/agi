"""docs/384: the two conditional branches of the action-mix share (F160).

If rest_hold is an independent action, the labelled layer covers 0.9151 of steps and
REST is 63.0% of it. If rest_hold is only an annotation of rest, the labelled layer
covers 0.5690 and REST is 40.5%. Both numbers are computed here, not in prose.

output: results/action_mix_conditional_20261110.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"


def main() -> int:
    out_path = R / "action_mix_conditional_20261110.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    d = json.loads((R / "action_mix_20261110.json").read_text(encoding="utf-8"))
    t, steps = d["census_totals"], d["steps_total"]
    rest = t.get("rest", 0) + t.get("rest_hold", 0)
    forage = t.get("forage", 0)
    flee = t.get("flee", 0)
    rest_hold = t.get("rest_hold", 0)

    a_coverage = (forage + rest + flee) / steps          # rest_hold counts as an action
    b_coverage = (forage + t.get("rest", 0) + flee) / steps  # rest_hold is an annotation
    out = {
        "registry": "docs/384",
        "steps_total": steps,
        "branch_A_rest_hold_is_action": {
            "labelled_coverage": a_coverage,
            "rest_share_within_labelled": rest / (forage + rest + flee),
            "unlabelled_share": 1.0 - a_coverage,
        },
        "branch_B_rest_hold_is_annotation": {
            "labelled_coverage": b_coverage,
            "rest_share_within_labelled": t.get("rest", 0) / (forage + t.get("rest", 0) + flee),
            "unlabelled_share": 1.0 - b_coverage,
        },
        "swing_pp": abs(rest / (forage + rest + flee)
                        - t.get("rest", 0) / (forage + t.get("rest", 0) + flee)) * 100,
        "flee_share_of_steps": flee / steps,
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for k in ("branch_A_rest_hold_is_action", "branch_B_rest_hold_is_annotation"):
        v = out[k]
        print(k, "coverage %.4f rest_share %.4f unlabelled %.4f" % (
            v["labelled_coverage"], v["rest_share_within_labelled"], v["unlabelled_share"]))
    print("swing %.1f pp | flee %.4f%%" % (out["swing_pp"], out["flee_share_of_steps"] * 100))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
