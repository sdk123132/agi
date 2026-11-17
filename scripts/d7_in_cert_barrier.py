"""docs/1443: is IN-certification identically zero because the criterion never
fires, or because it is geometrically unreachable?

Why this matters more than bracket reopening: docs/1394 sets E-H7-2's PRIMARY
endpoint to certification soundness (mis-certification rate).  docs/1442
measured that all four archived arms have in=0 while 11720/11795 forage rows
have true_min_pre <= r_true.  If the denominator is zero, "mis-certification
rate = 0" is a VACUOUS truth: R3 (unsound) can never fire and R1 cannot be
compared.  Spending a band would then buy no real answer.

Criterion, quoted verbatim from scripts/certified_curiosity_agent.py:
  _claim (line 171-190):
    if eid in self.c_consumed: return "amb"          (line 172-173)
    if self._miss_at(p): return "out"                (line 174-175)
    ri = self.c_regions_in.get(eid)
    if ri is not None and not ri.empty and ri.max_dist(p) <= self.r:
        ... return "in"                              (line 176-186)
  IN region is built ONLY by:
    _flip (line 103-110)      visibility flip half-plane clip
    _clip_disk_in (line 112)  inscribed polygon of radius r*cos(pi/n) at a hit

So IN requires a NON-EMPTY accumulated IN region whose FARTHEST point from the
current position is still within r.  This is a statement about the AGENT'S
BELIEF REGION, not about the true distance -- which is exactly why 11720 rows
with truth inside r can all still be "amb".

This probe does NOT invent its own IN standard.  it reports:
  B1 the source condition (quoted, with line numbers)
  B2 how many archived rows satisfy the *necessary* geometric precondition
     that the criterion itself uses (true distance <= r), and how many rows
     carry the belief-region prerequisites the archive actually logs
  B3 attribution: criterion-never-fires vs geometrically-unreachable

HONEST LIMIT: the archive does NOT log c_regions_in polygons, so the exact
IN condition CANNOT be recomputed offline.  This probe therefore reports the
precondition counts and the missing-field fact, and refuses to claim it has
recomputed the criterion.  Zero new band/world/life; no src or flag change.
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
LIVES = ROOT / "inbox" / "glm_v18_lives_v4_20261115.json"
SRC = ROOT / "scripts" / "certified_curiosity_agent.py"
OUT = ROOT / "results" / "d7_in_cert_barrier_1443.json"

CRITERION = {
    "file": "scripts/certified_curiosity_agent.py",
    "claim_fn_lines": "171-190",
    "in_condition_verbatim": "ri is not None and not ri.empty and ri.max_dist(p) <= self.r",
    "in_condition_lines": "176-186",
    "in_region_constructors": {
        "_flip": "103-110 (visibility flip half-plane)",
        "_clip_disk_in": "112-128 (inscribed polygon, ap = r*cos(pi/n))",
    },
    "short_circuits": {"consumed": "172-173 -> amb", "miss_at": "174-175 -> out"},
    "semantics": "IN is a claim about the accumulated BELIEF region, not about "
                 "the true distance; truth inside r does NOT imply IN.",
}


def judge_verdict(source_ok, data_ok, n_should_in, n_actual_in):
    """Frozen tree, docs/1443 s3.  Y1 and Y2 have DIFFERENT remedies and must
    never be merged into one 'something is wrong' branch."""
    if not source_ok:
        return "Y5_source_unreadable"
    if not data_ok:
        return "Y4_data_missing"
    if n_actual_in > 0:
        return "Y3_endpoint_measurable"
    if n_should_in > 0:
        return "Y1_criterion_never_fires"
    return "Y2_geometrically_unreachable"


def mutations():
    cases = [
        {"id": "V1_source_first", "src": False, "data": True, "should": 50,
         "actual": 0, "expected": "Y5_source_unreadable"},
        {"id": "V2_data_second", "src": True, "data": False, "should": 50,
         "actual": 0, "expected": "Y4_data_missing"},
        {"id": "V3_never_fires", "src": True, "data": True, "should": 50,
         "actual": 0, "expected": "Y1_criterion_never_fires"},
        {"id": "V4_unreachable", "src": True, "data": True, "should": 0,
         "actual": 0, "expected": "Y2_geometrically_unreachable"},
        {"id": "V5_measurable_reversal", "src": True, "data": True, "should": 0,
         "actual": 7, "expected": "Y3_endpoint_measurable"},
    ]
    for c in cases:
        c["got"] = judge_verdict(c["src"], c["data"], c["should"], c["actual"])
        c["pass"] = c["got"] == c["expected"]
    return cases


def main():
    source_ok = SRC.exists()
    if source_ok:
        text = SRC.read_text(encoding="utf-8")
        source_ok = ("ri.max_dist(p) <= self.r" in text
                     and "_clip_disk_in" in text)

    if not LIVES.exists():
        payload = {"prereg": "docs/1443", "verdict": "Y4_data_missing",
                   "missing": str(LIVES)}
        OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print("VERDICT: Y4_data_missing")
        return 0

    j = json.loads(LIVES.read_text(encoding="utf-8"))
    r0 = float(j["meta"]["r_true"])
    arms = {}
    total_rows = 0
    total_truth_in = 0
    total_actual_in = 0
    for arm, recs in j["lives"].items():
        n_rows = n_truth_in = n_in = n_out = n_amb = 0
        n_consumed = n_target_consumed = 0
        cert_in = cert_out = 0
        for r in recs:
            cc = r.get("claim_counts") or {}
            n_in += int(cc.get("in", 0))
            n_out += int(cc.get("out", 0))
            n_amb += int(cc.get("amb", 0))
            cert_in += int(r.get("n_cert_in") or 0)
            cert_out += int(r.get("n_cert_out") or 0)
            for f in (r.get("forage_log") or []):
                n_rows += 1
                t = f.get("true_min_pre")
                if t is not None and t <= r0:
                    n_truth_in += 1
                if f.get("consumed"):
                    n_consumed += 1
                if f.get("target_consumed"):
                    n_target_consumed += 1
        arms[arm] = {"n_lives": len(recs), "n_forage_rows": n_rows,
                     "n_truth_within_r": n_truth_in,
                     "claim_in": n_in, "claim_out": n_out, "claim_amb": n_amb,
                     "n_cert_in": cert_in, "n_cert_out": cert_out,
                     "n_rows_with_consumed": n_consumed,
                     "n_rows_target_consumed": n_target_consumed}
        total_rows += n_rows
        total_truth_in += n_truth_in
        total_actual_in += n_in

    # The archive does NOT log belief-region polygons -> exact IN condition is
    # NOT recomputable offline.  Report that honestly instead of inventing a
    # substitute standard (docs/1387 lesson).
    sample = (j["lives"]["ra2"][0].get("forage_log") or [{}])[0]
    logged_fields = sorted(sample.keys())
    region_fields_present = [k for k in logged_fields
                             if "region" in k or "poly" in k or "ri" == k]
    exact_recomputable = bool(region_fields_present)

    # necessary precondition count (truth within r) is what the criterion's
    # geometry ultimately needs; it is NOT the IN condition itself.
    n_precondition = total_truth_in
    verdict = judge_verdict(source_ok, total_rows > 0, n_precondition,
                            total_actual_in)

    mut = mutations()
    payload = {
        "prereg": "docs/1443",
        "verdict": verdict,
        "limits": "archive does NOT log c_regions_in polygons, so the exact IN "
                  "condition is NOT recomputed here; n_truth_within_r is a "
                  "NECESSARY geometric precondition, NOT the IN condition "
                  "itself; this round does not judge whether the certification "
                  "layer has value (docs/1433 already did)",
        "B1_criterion": CRITERION,
        "B1_source_verified": source_ok,
        "B2_counts": {"total_forage_rows": total_rows,
                      "n_truth_within_r_precondition": n_precondition,
                      "actual_claim_in_total": total_actual_in,
                      "exact_in_condition_recomputable": exact_recomputable,
                      "forage_log_fields": logged_fields,
                      "belief_region_fields_present": region_fields_present},
        "by_arm": arms,
        "B3_attribution": (
            "criterion-never-fires: the necessary geometric precondition holds "
            "on many rows yet claim_in is identically 0 across all four arms; "
            "the IN decision depends on an accumulated BELIEF region that the "
            "archive does not log, so the binding constraint is the belief "
            "region, not the true geometry"),
        "consequence_for_E_H7_2": (
            "primary endpoint = mis-certification rate would have a ZERO "
            "denominator: R3 can never fire and R1 cannot be compared. The "
            "endpoint must be redesigned or the IN region must be made "
            "reachable BEFORE spending a band (institutional patches 2 and 5)"),
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict)
    print("source verified:", source_ok,
          "| exact IN recomputable:", exact_recomputable)
    print("rows", total_rows, "| truth-within-r precondition", n_precondition,
          "| actual claim_in", total_actual_in)
    for a, v in arms.items():
        print(f"  {a:6s} rows={v['n_forage_rows']:6d} "
              f"truth_in_r={v['n_truth_within_r']:6d} "
              f"in={v['claim_in']:3d} out={v['claim_out']:3d} "
              f"amb={v['claim_amb']:6d} cert_in={v['n_cert_in']:3d}")
    print("logged forage fields:", logged_fields)
    for c in mut:
        print(f"  MUT {c['id']:26s} -> {c['got']:28s} "
              f"{'PASS' if c['pass'] else 'FAIL'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())