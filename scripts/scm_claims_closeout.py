"""docs/789: close the SCM line by asking, for each new claim, whether a prediction preceded it.

docs/746 attached ids to nine old claims after their fates were known and said so plainly.  This
script does the same audit forwards instead: the eleven conclusions produced between 748 and 788
are checked against predictions that were written before them, and the two coverages are reported
separately - by id, and by a *falsifiable* id, because P5 was reclassified as definitional.

Nothing here is inferred from the outcome.  An entry may carry an id only if that id existed in
writing before the claim's own document; otherwise it is empirical_only and may not be cited as a
tested prediction.

output: results/scm_claims_20261120.json  (refuses to overwrite)
"""
from __future__ import annotations

import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results")
OUT = os.path.join(R, "scm_claims_20261120.json")
LEDGER = os.path.join(R, "theory_ledger_20261120.json")

# claim -> (doc number, theory id or None, why)
CLAIMS = [
    ("the transport miss is the fit-band arm gap minus the test-band arm gap (the mean gate is "
     "an identity)", 748, "P5_transport_consistency",
     "P5 was written in 743, before 748 measured it; docs/748 then showed both routes are the "
     "same quantity, and it is registered as definitional in configs/theory_ledger_reclass.json"),
    ("the per-life Brier gate can be violated: |delta| is 3.2 x MDE and the shuffle is p=0.000",
     752, None, "no prediction before the run said a per-life score would separate the specs"),
    ("the sign flips with the fitting half (-0.0012 against +0.0058)", 752, None,
     "the halves disagreeing was not predicted; the docs/752 prereg predicted a stable sign"),
    ("a ladder judged by ordering point estimates is itself broken (L18 and L24 differ by less "
     "than either MDE)", 760, None, "this is a defect of my criterion, not a prediction"),
    ("on a new band pair all three rungs clear their gates (+0.0176 / +0.0165 / +0.0097)", 764,
     None, "no theory said where the advantage would be resolvable"),
    ("three band pairs share the sign and differ in resolvability", 768, None,
     "the distinction between sign and resolvability was not predicted"),
    ("sparse_mid6 has almost no arm gap, so the cross-family test was never run", 772, None,
     "a device fact discovered during the round"),
    ("the advantage crosses family, with the arm order reversed there", 776, None,
     "no prediction said the advantage would survive a reversed arm gap"),
    ("no decision value: the plain policy picks the candidate arm for every life", 780, None,
     "the degeneracy of the plain policy was not foreseen"),
    ("a single threshold on E20 is harmful out of sample (-0.0816 against the constant)", 784,
     None, "the prereg predicted no difference, not harm"),
    ("the sign of which arm is better is learnable (0.7139) while the payoff is not", 788, None,
     "no theory predicted that direction and payoff would separate"),
]


def doc_exists(number: int) -> bool:
    return bool(glob.glob(os.path.join(ROOT, "docs", f"{number}_*")))


def main() -> int:
    if os.path.exists(OUT):
        print("REFUSING to overwrite", OUT)
        return 2
    ledger = json.load(open(LEDGER, encoding="utf-8"))
    ids = {c["id"]: c for c in ledger["checks"]}
    reclass = {}
    try:
        rc = json.load(open(os.path.join(ROOT, "configs", "theory_ledger_reclass.json"),
                            encoding="utf-8"))
        reclass = {k: v.get("status") for k, v in rc["entries"].items()}
    except Exception:                              # noqa: BLE001 - optional
        reclass = {}

    rows, problems = [], []
    for text, doc_no, tid, why in CLAIMS:
        if not doc_exists(doc_no):
            problems.append(f"missing doc {doc_no}")
        if tid is not None and tid not in ids:
            problems.append(f"unknown theory id {tid}")
        status = "none"
        if tid is not None:
            status = reclass.get(tid, "prediction")
        rows.append({"claim": text, "doc": f"docs/{doc_no}", "theory_id": tid,
                     "status": status, "empirical_only": tid is None, "why": why})

    n = len(rows)
    by_id = sum(1 for r in rows if r["theory_id"])
    falsifiable = sum(1 for r in rows
                      if r["theory_id"] and r["status"] != "definitional")
    out = {"registry": "docs/789", "claims": rows, "total": n,
           "coverage_by_id": round(by_id / n, 4),
           "coverage_falsifiable": round(falsifiable / n, 4),
           "empirical_only": sum(1 for r in rows if r["empirical_only"]),
           "definitional": sum(1 for r in rows if r["status"] == "definitional"),
           "problems": problems,
           "rule": "an id requires a prediction written before the claim's own document; "
                   "definitional entries may be attached but never counted as verified",
           "verdict": "forward_coverage_measured" if not problems else "audit_broken",
           "predicted": "coverage_by_id 1/11 and coverage_falsifiable 0/11",
           "prediction_holds": bool(by_id == 1 and falsifiable == 0)}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in rows:
        print("%-4s %s  %-24s %s" % (r["doc"].split("/")[-1][:3],
                                     "ID" if r["theory_id"] else "--",
                                     r["theory_id"] or "empirical_only", r["status"]))
    print("total %d | by id %d (%.4f) | falsifiable %d (%.4f) | problems %s"
          % (n, by_id, by_id / n, falsifiable, falsifiable / n, problems or "none"))
    print("verdict", out["verdict"], "| prediction_holds", out["prediction_holds"])
    print("json", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
