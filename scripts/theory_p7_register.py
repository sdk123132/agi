"""docs/793: check that P7 is registered well enough to be falsified later.

A prediction is only worth writing if a machine can tell, afterwards, whether it was met.  This
script does not test P7 - no experiment exists yet.  It checks the registration: every field a
judge needs is present, the antecedent is a quantity that is measured before the judgement is
made, the four prior points reproduce the stored JSONs exactly, and the entry is marked pending
so it is not quietly counted as a theory that holds.

output: results/theory_p7_registration_20261120.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(ROOT, "configs", "theory_P7_20261120.json")
LEDGER = os.path.join(ROOT, "results", "theory_ledger_20261120.json")
OUT = os.path.join(ROOT, "results", "theory_p7_registration_20261120.json")
REQUIRED = ("theory_id", "status", "claim", "scope", "antecedent", "prediction", "falsifier",
            "prior_points")
TOL = 1e-6


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    cfg = json.load(open(CFG, encoding="utf-8"))
    problems = []

    missing = [k for k in REQUIRED if k not in cfg]
    if missing:
        problems.append(f"missing fields: {missing}")

    ant = cfg.get("antecedent", {})
    if ant.get("field") != "device.fit_gap" or not ant.get("measurable_before_judging"):
        problems.append("antecedent must be device.fit_gap measured before judging")

    pred = cfg.get("prediction", {})
    hi, lo = pred.get("if_gap_ge"), pred.get("if_gap_le")
    rng = pred.get("delta_range")
    if not (isinstance(hi, (int, float)) and isinstance(lo, (int, float)) and hi > lo):
        problems.append("thresholds must be numeric and ordered")
    if not (isinstance(rng, list) and len(rng) == 2 and rng[0] < rng[1]):
        problems.append("delta_range must be a two-number interval")

    checked = []
    for p in cfg.get("prior_points", []):
        path = os.path.join(ROOT, p["file"])
        try:
            d = json.load(open(path, encoding="utf-8"))
        except Exception as exc:                    # noqa: BLE001
            problems.append(f"{p['source']}: cannot read {p['file']} ({exc})")
            continue
        gap, delta = d["device"]["fit_gap"], d["ladder"]["L24"]["mean"]
        ok = abs(gap - p["fit_gap"]) <= TOL and abs(delta - p["delta"]) <= TOL
        if not ok:
            problems.append(f"{p['source']}: recorded {p['fit_gap']}/{p['delta']} vs "
                            f"stored {gap}/{delta}")
        checked.append({"source": p["source"], "family": p["family"], "in_scope": p["in_scope"],
                        "fit_gap": gap, "delta": delta, "reproduces": ok})

    in_scope = [c for c in checked if c["in_scope"]]
    out_of_scope = [c for c in checked if not c["in_scope"]]
    if len(in_scope) != 3 or len(out_of_scope) != 1:
        problems.append("expected three in-scope and one out-of-scope prior point")
    if any(c["family"] != "sparse_8" for c in in_scope):
        problems.append("an in-scope point is not sparse_8")
    # the in-scope points must sit on the side of the thresholds their deltas imply
    for c in in_scope:
        if c["fit_gap"] >= hi and not (rng[0] <= c["delta"] <= rng[1]):
            problems.append(f"{c['source']}: in-scope point violates the high-gap clause")
        if c["fit_gap"] <= lo and not (c["delta"] < pred.get("delta_lt", 0.004)):
            problems.append(f"{c['source']}: in-scope point violates the low-gap clause")

    ledger_ids = []
    if os.path.exists(LEDGER):
        ledger_ids = [c["id"] for c in json.load(open(LEDGER, encoding="utf-8"))["checks"]]
    if cfg.get("theory_id") in ledger_ids:
        problems.append("P7 already present in the ledger; this round registers, it does not judge")
    if cfg.get("status") != "pending":
        problems.append("status must be pending")

    out = {"registry": "docs/793", "theory_id": cfg.get("theory_id"), "status": cfg.get("status"),
           "checked_points": checked, "ledger_ids": ledger_ids, "problems": problems,
           "verdict": "p7_registered_pending" if not problems else "p7_registration_broken",
           "rule": "a prediction is registered only if the field it conditions on is measured "
                   "before the judgement, and its in-scope priors reproduce the stored numbers"}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("theory_id", cfg.get("theory_id"), "| status", cfg.get("status"))
    for c in checked:
        print("  %-10s %-11s gap %+.4f delta %+.4f %s"
              % (c["source"], c["family"], c["fit_gap"], c["delta"],
                 "in-scope" if c["in_scope"] else "out-of-scope"))
    print("problems", problems or "none")
    print("verdict", out["verdict"])
    print("json", OUT)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
