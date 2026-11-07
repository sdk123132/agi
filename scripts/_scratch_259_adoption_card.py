"""docs/259: assemble the selector adoption card from the existing result JSONs.

Reads (never recomputes) the three replication artifacts and emits one table:
which criteria passed, on which bands, and where the component is worth zero.

output: results/selector_adoption_20261107.json
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"

SRC = {
    "port_parity_al48": "al48sel_port_smoke_20261107.json",
    "replication_al48": "selector_replication_v2_20261107.json",
    "s1_recalc": "selector_s1_recalc_v2_20261107.json",
    "replication_al50": "al50_replication_20261107.json",
}


def load(name):
    p = R / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def main() -> int:
    d = {k: load(v) for k, v in SRC.items()}
    missing = [k for k, v in d.items() if v is None]

    al50 = d.get("replication_al50") or {}
    cells = al50.get("cells") or {}
    wins = [k for k, v in cells.items() if v.get("verdict") == "WIN"]
    zero = [k for k, v in cells.items() if v.get("verdict") == "NO-VALUE"]
    losses = [k for k, v in cells.items() if v.get("verdict") == "LOSS"]

    s1 = d.get("s1_recalc") or {}
    rep = d.get("replication_al48") or {}
    parity = d.get("port_parity_al48") or {}

    card = {
        "component": "adaptation-mode selector (convergence-armed two-sided CUSUM, k=0.05, h=0.25, n_arm=2)",
        "status": "replicated on mainline bands",
        "evidence": {
            "port_smoke_parity": {"identical": parity.get("identical"),
                                  "total": parity.get("total")},
            "al48_S1_bit_identity": {
                "registered": s1.get("per_band", {}).get("registered", {}),
                "independent": s1.get("per_band", {}).get("independent", {}),
                "pass": s1.get("S1_pass")},
            "al48_S2_zero_cost": rep.get("S2"),
            "al48_S3_false_restart": rep.get("S3"),
            "al50_bifurcation_value": {
                "wins": wins, "zero_value": zero, "losses": losses,
                "pass": (al50.get("summary") or {}).get("pass")},
        },
        "deployment_boundary": {
            "worth_using": [c for c in wins],
            "worth_zero": [c for c in zero],
            "measured_only_on": "families tested: F1/F2/F3 dynamic, S07/S14/F0 static (AL48); G1_up/G1_down/G2_wprior_down/G2_wprior_up (AL50)",
            "not_measured": ["AL50 D2 non-inferiority vs rls_restart_v2 (lab: FAIL)",
                             "deployment cost / failure modes",
                             "families outside the two sets",
                             "survival as a payment layer (AL50: not the payment layer in this geometry)"],
        },
        "missing_inputs": missing,
        "note": "numbers are read from the result files, not retyped",
    }
    out = R / "selector_adoption_20261107.json"
    out.write_text(json.dumps(card, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wins", wins)
    print("zero", zero)
    print("losses", losses)
    print("S1 pass", s1.get("S1_pass"), "| S2", (rep.get("S2") or {}).get("pass"),
          "| S3", (rep.get("S3") or {}).get("pass"))
    print("missing", missing)
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
