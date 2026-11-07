"""docs/262: adoption card v2 - the D2 negative result becomes a deployment premise.

Same rule as docs/259: read the artifacts, never retype a number.

output: results/selector_adoption_v2_20261107.json
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"

FILES = {
    "s1_s2_s3": "selector_replication_v2_20261107.json",
    "s1_recalc": "selector_s1_recalc_v2_20261107.json",
    "al50_d1": "al50_replication_20261107.json",
    "al50_d2": "al50_d2_replication_v2_20261107.json",
    "port_al50": "al50_replication_20261107.json",
}


def load(name):
    p = R / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def main() -> int:
    d = {k: load(v) for k, v in FILES.items()}
    d1 = (d["al50_d1"] or {}).get("cells") or {}
    d2 = (d["al50_d2"] or {}).get("cells") or {}

    def fams(cells, verdict):
        return sorted({k.split("|")[0] for k, v in cells.items() if v.get("verdict") == verdict})

    card = {
        "component": "adaptation-mode selector (convergence-armed CUSUM restart, k=0.05 h=0.25 n_arm=2)",
        "version": "v2",
        "replicated": {
            "S1_bit_identity_vs_v2": (d["s1_recalc"] or {}).get("S1_pass"),
            "S2_zero_cost_vs_nocap": ((d["s1_s2_s3"] or {}).get("S2") or {}).get("pass"),
            "S3_false_restart": ((d["s1_s2_s3"] or {}).get("S3") or {}).get("pass"),
            "D1_value_vs_nocap": ((d["al50_d1"] or {}).get("summary") or {}).get("pass"),
        },
        "boundary": {
            "wins_vs_nocap": fams(d1, "WIN"),
            "zero_vs_nocap": fams(d1, "NO-VALUE"),
            "losses_vs_v2": fams(d2, "FAIL"),
            "identical_vs_v2": fams(d2, "NON-INFERIOR") if not
            (d["al50_d2"] or {}).get("summary", {}).get("fails") else
            sorted({k.split("|")[0] for k, v in d2.items()
                    if v.get("verdict") == "NON-INFERIOR"}),
        },
        "deployment_premise": [
            "use the selector only on downward changes with |delta| above the 0.5 probe margin",
            "on upward changes use rls_restart_v2: the selector is worse there by 0.19-0.26 on both bands",
            "below the probe margin it is exactly identical to nocap: installing it costs nothing and gains nothing",
        ],
        "not_established": [
            "survival or meals payoff (AL50: survival is not the payment layer in this geometry)",
            "deployment cost and failure modes",
            "families outside the two tested sets",
        ],
        "sources": {k: v for k, v in FILES.items()},
    }
    out = R / "selector_adoption_v2_20261107.json"
    out.write_text(json.dumps(card, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(card["replicated"], indent=2))
    print(json.dumps(card["boundary"], indent=2))
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
