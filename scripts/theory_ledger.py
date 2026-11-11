"""docs/743: a standing ledger so that theory and verification are the default, not a phase.

Every theory result in this repo so far lived in one document and was then forgotten.  This
script turns them into checks: each prediction has a number it must produce from stored data,
and the script exits non-zero if any prediction stops matching.  That makes "the foundation is
solid" a test rather than a claim.
"""
from __future__ import annotations

import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))

from viability_agi.theory import bands_needed, decision_information_bits, policy_class_size  # noqa: E402
from viability_agi.theory.info import signature_entropy_bits  # noqa: E402

OUT = os.path.join(ROOT, "results", "theory_ledger_20261120.json")


def load(name):
    with open(os.path.join(ROOT, "results", name), encoding="utf-8") as f:
        return json.load(f)


def check_predictions() -> list[dict]:
    rows = []

    # P1: seven bands for a 0.03 half-width, as docs/732 back-solved empirically
    sigma = 0.0402 * 24 ** 0.5
    rows.append({"id": "P1_precision",
                 "prediction": "7 bands reach a 0.03 half-width at se 0.0402",
                 "predicted": 7, "observed": bands_needed(0.03, 24, sigma),
                 "source": "docs/732 / docs/741"})

    # P2: the selector's decision information
    rows.append({"id": "P2_policy_bits",
                 "prediction": "log2 of the pose count",
                 "predicted": round(math.log2(30), 4),
                 "observed": round(decision_information_bits(policy_class_size()), 4),
                 "source": "docs/741"})

    # P3: the world-entropy estimator saturates at the sample cap
    theory = load("theory_check_20261120.json")
    per = theory["world_entropy"]["per_family"]
    sat = all(abs(v["entropy_bits"] - round(math.log2(v["n"]), 4)) < 5e-3
              for v in per.values())
    rows.append({"id": "P3_entropy_saturation",
                 "prediction": "each family's entropy equals log2(n); the estimate is a "
                               "lower bound only",
                 "predicted": True, "observed": sat, "source": "docs/741"})

    # P4: first-pass positive survival rate measured from the project's own record
    fate = load("claim_fate_20261120.json")
    rows.append({"id": "P4_claim_survival",
                 "prediction": "3 of 9 re-tested positives survive",
                 "predicted": round(3 / 9, 4),
                 "observed": fate["survival_rate"], "source": "docs/742"})

    # P5: two independent routes to the same transport miss must agree
    scm = load("causal_scm_20261120.json")
    route_a = round(abs(scm["ate_model_fit_bands"] - scm["ate_observed_test_bands"]), 4)
    route_b = abs(scm["transports"]["T1_base_to_cand"]["mean_diff"])
    rows.append({"id": "P5_transport_consistency",
                 "prediction": "model-minus-observed ATE equals the transport miss",
                 "predicted": route_a, "observed": round(route_b, 4),
                 "source": "docs/739",
                 "tolerance": 0.002})
    return rows


def judge(rows: list[dict]) -> list[dict]:
    for r in rows:
        tol = r.get("tolerance", 0.0)
        if isinstance(r["predicted"], bool):
            r["ok"] = r["predicted"] == r["observed"]
        elif isinstance(r["predicted"], int) and isinstance(r["observed"], int):
            r["ok"] = r["predicted"] == r["observed"]
        else:
            r["ok"] = abs(float(r["predicted"]) - float(r["observed"])) <= tol
    return rows


def main() -> int:
    out_path = OUT
    if "--out" in sys.argv:
        out_path = sys.argv[sys.argv.index("--out") + 1]
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    rows = judge(check_predictions())

    # docs/748 showed P5 compares a quantity with itself; docs/797 applies the registration.
    reclass = {}
    try:
        reclass = json.load(open(os.path.join(ROOT, "configs", "theory_ledger_reclass.json"),
                                 encoding="utf-8"))["entries"]
    except Exception:                              # noqa: BLE001 - optional
        reclass = {}
    for r in rows:
        r["status"] = reclass.get(r["id"], {}).get("status", "prediction")

    # docs/796 judged P7; it enters as a status, not as a reproduction check.
    p7_path = os.path.join(ROOT, "results", "theory_p7_judgement_20261120.json")
    if os.path.exists(p7_path):
        j = json.load(open(p7_path, encoding="utf-8"))
        bound = ("< 0.004" if j["clause"] == "low_gap"
                 else "[0.004, 0.015] and >= MDE" if j["clause"] == "high_gap"
                 else "grey zone: no prediction")
        rows.append({"id": "P7_resolvability_scaling",
                     "prediction": "within sparse_8: g >= 0.060 -> delta in [0.004, 0.015] "
                                   "and >= MDE; g <= 0.045 -> delta < 0.004",
                     "predicted": bound,
                     "clause": j["clause"], "fit_gap": j["fit_gap"],
                     "observed": j["delta"], "mde": j["mde"],
                     "ok": j["verdict"] == "p7_holds",
                     "status": ("holds_threshold_only" if j["verdict"] == "p7_holds"
                                else j["verdict"]),
                     "monotone_in_gap": j["monotone_in_gap"],
                     "inversions": len(j["inversions"]),
                     "source": "docs/795, docs/796"})

    # a drift check only applies to entries that were ever meant to keep reproducing
    falsifiable = [r for r in rows if r["status"] == "prediction"]
    failed = [r["id"] for r in falsifiable if not r["ok"]]
    counts = {"falsifiable_entries": len(falsifiable),
              "falsifiable_holding": sum(1 for r in falsifiable if r["ok"]),
              "definitional": sum(1 for r in rows if r["status"] == "definitional"),
              "threshold_only": sum(1 for r in rows if r["status"] == "holds_threshold_only")}
    out = {"registry": "docs/797", "checks": rows, "failed": failed, "counts": counts,
           "verdict": "all_predictions_hold" if not failed else "prediction_drift",
           "rule": "a theory prediction that stops reproducing blocks new rollups; a claim "
                   "without a theory id and a verification document does not enter one; "
                   "definitional and threshold-only entries are recorded but never counted "
                   "as verified predictions"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in rows:
        print("%-24s %-22s predicted %-18s observed %-10s %s"
              % (r["id"], r["status"], str(r["predicted"])[:18], str(r.get("observed"))[:10],
                 "ok" if r["ok"] else "DRIFT/NO"))
    print("counts", counts, "| failed", failed or "none")
    print("verdict:", out["verdict"])
    print("json", out_path)
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
