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
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    rows = judge(check_predictions())
    failed = [r["id"] for r in rows if not r["ok"]]
    out = {"registry": "docs/743", "checks": rows, "failed": failed,
           "verdict": "all_predictions_hold" if not failed else "prediction_drift",
           "rule": "a theory prediction that stops reproducing blocks new rollups; a claim "
                   "without a theory id and a verification document does not enter one"}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in rows:
        print("%-24s predicted %-8s observed %-8s %s"
              % (r["id"], r["predicted"], r["observed"], "ok" if r["ok"] else "DRIFT"))
    print("verdict:", out["verdict"])
    print("json", OUT)
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
