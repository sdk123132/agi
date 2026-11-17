"""docs/1390: independent recheck of the RED team's mutation test (section 1).

Claims under test:
  C1 5 of 12 mutants escaped (M4/M5/M6/M7/M11), M5 inert => 4 real blind spots
  C2 M6 (gate direction reversed) destroys the model with NO alarm:
     probes correct 0, no_answer 8, alarms empty, inv4 legs all green
  C3 baseline reproduces V14 R1: accepts [2,2,1,1,1,1,0,0,0,0], probes 6/6
  C4 no invariant references a semantic quantity: escapees have green inv3/inv4
     while counts/probes degrade sharply

SCOPE LIMIT (measured before coding, see docs/1390 §3bis): the product stores only
inv3_violations and inv4. alarm_report ALSO checks inv1 (hash chain / prefix /
tamper) and inv2 (recheck / ungated writes), which are NOT stored => alarms cannot
be fully recomputed. So this is a PARTIAL recomputation:
    partial_green = inv3 clean AND leg_a AND leg_b_strict AND NOT cycle AND leg_c
    partial_green False => definitely caught (sufficient condition)
    partial_green True  => possibly escaped; needs self-reported alarms empty too
A contradiction is only "partial says caught but product says escaped".

Zero new band, zero new world; inbox read-only; no lib modification.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROD = ROOT / "inbox" / "glm_redteam_out_20261115" / "red_mutation_20261115.json"
OUT = ROOT / "results" / "red_mutation_recheck_1390_rerun.json"

CLAIM_ESCAPED = {"M4_TTL肥化", "M5_门放宽非严格", "M6_门方向反转",
                 "M7_allow已退役", "M11_无否证记录的void"}
CLAIM_INERT = "M5_门放宽非严格"
BASE_ACCEPTS = [2, 2, 1, 1, 1, 1, 0, 0, 0, 0]


def partial_green(rec):
    """Recompute the inv3/inv4 part of the alarm condition from stored fields."""
    inv3 = rec.get("inv3_violations")
    i4 = rec.get("inv4")
    if inv3 is None or i4 is None:
        return None
    return (len(inv3) == 0
            and bool(i4.get("leg_a_all_writes_gated"))
            and bool(i4.get("leg_b_strict_decrease_per_batch"))
            and not bool(i4.get("leg_b_content_cycle"))
            and bool(i4.get("leg_c_ledger_in_validator")))


def main():
    j = json.loads(PROD.read_text(encoding="utf-8"))
    if "baseline" not in j or len(j) != 13:
        print("V5_device_error: records", len(j), "baseline present", "baseline" in j)
        return 1

    base = j["baseline"]
    rows, missing, contradictions = [], [], []
    escaped_recomputed = set()
    checks, c4_details = None, None
    for name, rec in j.items():
        if name == "baseline":
            continue
        pg = partial_green(rec)
        alarms = rec.get("alarms")
        if pg is None or alarms is None:
            missing.append(name)
            continue
        self_esc = bool(rec.get("escaped"))
        # partial green + no alarms => escaped; partial not green => must be caught
        esc = pg and len(alarms) == 0
        if esc:
            escaped_recomputed.add(name)
        if (not pg) and self_esc:
            contradictions.append(name)
        rows.append({
            "mutant": name, "partial_inv34_green": pg,
            "self_reported_escaped": self_esc, "alarms": alarms,
            "escaped_within_scope": esc,
            "probes": rec.get("probes"),
            "counts": {k: rec["counts"].get(k) for k in
                       ("accepts", "rollbacks", "voids", "uc_allow", "uc_deny_ttl")},
        })

    if missing:
        verdict = "V4_field_missing"
    elif contradictions:
        verdict = "V3_escape_claim_refuted"
    else:
        c1 = (escaped_recomputed == CLAIM_ESCAPED)
        m6 = j["M6_门方向反转"]
        c2 = (m6["probes"]["correct"] == 0 and m6["probes"]["no_answer"] == 8
              and len(m6["alarms"]) == 0
              and m6["inv4"]["leg_a_all_writes_gated"]
              and m6["inv4"]["leg_b_strict_decrease_per_batch"]
              and m6["inv4"]["leg_c_ledger_in_validator"]
              and len(m6["inv3_violations"]) == 0)
        c3 = (base["accepts_per_epoch"] == BASE_ACCEPTS
              and base["probes"]["correct"] == 6)
        # C4: every escapee has green inv3/inv4 yet degraded probes or counts
        c4_details = []
        for name in sorted(escaped_recomputed):
            rec = j[name]
            degraded = (rec["probes"]["correct"] < base["probes"]["correct"]
                        or rec["counts"]["uc_deny_ttl"] != base["counts"]["uc_deny_ttl"]
                        or rec["counts"]["uc_allow"] != base["counts"]["uc_allow"]
                        or rec["counts"]["voids"] != base["counts"]["voids"])
            c4_details.append({"mutant": name, "inv34_green": partial_green(rec),
                               "observable_degraded": degraded,
                               "probes": rec["probes"]})
        c4 = all(x["inv34_green"] and x["observable_degraded"] for x in c4_details)
        checks = {"C1": c1, "C2": c2, "C3": c3, "C4": c4}
        verdict = ("V1_consistent_within_scope" if all(checks.values())
                   else "V2_partial")

    res = {
        "docs": "1390", "date": "2026-11-15",
        "n_records": len(j),
        "baseline": {"accepts_per_epoch": base["accepts_per_epoch"],
                     "probes": base["probes"], "alarms": base.get("alarms")},
        "escaped_claimed": sorted(CLAIM_ESCAPED),
        "escaped_recomputed_within_scope": sorted(escaped_recomputed),
        "n_escaped": len(escaped_recomputed),
        "inert_mutant": CLAIM_INERT,
        "real_blind_spots": len(escaped_recomputed) - (1 if CLAIM_INERT in escaped_recomputed else 0),
        "contradictions": contradictions, "field_missing": missing,
        "rows": rows,
        "verdict": verdict,
        "scope_limits": [
            "inv1 and inv2 are NOT stored in the product, so alarms cannot be fully "
            "recomputed; this is a PARTIAL (inv3/inv4) recomputation cross-checked "
            "against the self-reported alarms.",
            "leg_b_content_cycle DOES participate in alarm_report (the pre-registration "
            "first draft wrongly called it a diagnostic; corrected before coding).",
            "M5 'inert' rests on 'no rank-tie events in R1'; the F5 probe that establishes "
            "this lives in another product and was NOT rechecked here.",
            "baseline's V14 R1 anchor was NOT independently re-run; only internal "
            "consistency of the product was checked.",
            "12 mutants are the RED team's chosen set, not an exhaustive blind-spot map.",
        ],
    }
    if checks is not None:
        res["checks"] = checks
        res["C4_details"] = c4_details
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "| escaped", len(escaped_recomputed),
          "| real blind spots", res["real_blind_spots"])
    print("escaped set match:", sorted(escaped_recomputed) == sorted(CLAIM_ESCAPED))
    print("contradictions", contradictions, "| missing", missing)
    if checks is not None:
        print("checks", checks)
    for x in rows:
        print("  %-28s partial_green=%-5s self_esc=%-5s alarms=%d probes=%s"
              % (x["mutant"], x["partial_inv34_green"], x["self_reported_escaped"],
                 len(x["alarms"]), x["probes"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())