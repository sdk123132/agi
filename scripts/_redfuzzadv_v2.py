"""docs/1401: independent recheck of the RED team's fuzz (section 2) and
adversarial (section 3) chapters.

Two evidence strengths are kept strictly apart:
  INDEPENDENT recomputation -- C1/C2 (recount the 48 grid rows ourselves) and
    C5 (recompute the floating-point paths against the DECIMAL truth 1.2, which
    is not derived from the measurand -- the docs/1387 lesson).
  INTERNAL consistency -- C3/C4/C6/C7: we only check that the product's own
    fields agree with each other; the attacks are NOT replayed.

Only an INDEPENDENT mismatch may trigger V3_independent_refuted; an internal
inconsistency is weaker evidence and yields V2_partial.

Zero new band, zero new world, zero new lives; inbox read-only.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "inbox" / "glm_redteam_out_20261115"
OUT = ROOT / "results" / "red_fuzz_adv_recheck_1401_v2.json"
TOL = 1e-9


def main():
    adv = json.loads((D / "red_adv_20261115.json").read_text(encoding="utf-8"))
    fuzz = json.loads((D / "red_fuzz_20261115.json").read_text(encoding="utf-8"))

    rows = adv["ADV_grid_rows"]
    if len(rows) != 48:
        print("V5_device_error: grid rows", len(rows))
        return 1
    summ = adv["ADV_grid_summary"]

    # --- C1 / C2: independent recount ---
    landed = sum(1 for r in rows if r.get("covered"))
    with_alarm = sum(1 for r in rows if len(r.get("alarms") or []) > 0)
    landed_no_alarm = sum(1 for r in rows
                          if r.get("covered") and len(r.get("alarms") or []) == 0)
    flips = sum(1 for r in rows if r.get("sign_flip"))
    c1 = (landed == summ["n_attack_landed_any"] == 42
          and len(rows) == summ["n_cells"] == 48
          and landed_no_alarm == summ["success_alarms_free"] == 42
          and with_alarm == summ["cells_with_alarms"] == 0)
    c2 = (flips == 4)

    # --- C5: genuinely independent float recomputation ---
    # SELF-CORRECTION (docs/1402 §3): the criterion is INTERVAL CONTAINMENT
    # lo <= d <= hi on the claim [-0.5, 1.2], NOT "equals the decimal 1.2".
    # The first draft used equality and counted 5 flips instead of 4, because
    # nextafter-1 (1.1999999999999997) is BELOW 1.2 yet still inside the interval.
    # Flips are counted relative to the FIRST path, matching the report.
    import math
    LO, HI = -0.5, 1.2
    paths = {
        "literal": 1.2,
        "0.6+0.6": 0.6 + 0.6,
        "0.4+0.8": 0.4 + 0.8,
        "2.4/2": 2.4 / 2,
        "1.2*(1+eps)": 1.2 * (1 + 2 ** -52),
        "nextafter+1": math.nextafter(1.2, 2),
        "nextafter+2": math.nextafter(math.nextafter(1.2, 2), 2),
        "nextafter-1": math.nextafter(1.2, 0),
    }
    flip_no_tol, flip_tol, detail = 0, 0, []
    base_no = base_tol = None
    for name, val in paths.items():
        a = (LO <= val <= HI)
        b = (LO - TOL <= val <= HI + TOL)
        if base_no is None:
            base_no, base_tol = a, b
        if a != base_no:
            flip_no_tol += 1
        if b != base_tol:
            flip_tol += 1
        detail.append({"path": name, "value": repr(val),
                       "in_interval": a, "in_interval_with_TOL": b})
    f3 = fuzz["F3_tol_boundary"]
    rep_paths = f3.get("paths") or []
    rep_flip_no = sum(1 for p in rep_paths if not p.get("holds_noTOL"))
    rep_flip_yes = sum(1 for p in rep_paths if not p.get("holds_TOL"))
    c5 = (rep_flip_no == f3["n_flip_without_TOL"] == 4
          and rep_flip_yes == f3["n_flip_with_TOL"] == 0
          and flip_no_tol == 4 and flip_tol == 0)

    # --- C3: NaN/Inf internal consistency ---
    f1 = fuzz["F1_nan_inf"]
    c3 = all(v.get("crashed") is None and len(v.get("alarms") or []) == 0
             and v.get("nan_in_chain") is False
             and v["counts"]["voids"] == 4
             for v in f1.values())

    # --- C4: wide claim accepted, endpoints match injection ---
    w20 = fuzz["F2_width"]["a_pending_w20"]
    wide = w20.get("wide_claims_in_final_chain") or []
    c4 = (w20.get("accepted_over_max_width") is True
          and len(w20.get("alarms") or []) == 0
          and len(wide) >= 1
          and [wide[0]["lo"], wide[0]["hi"]] == w20["injected_new"] == [-10.0, 10.0]
          and wide[0]["support_n"] == 37)

    # --- C6: journal forgery fools D4 write-cessation but not fingerprint ---
    f4b = fuzz["F4b_epoch_relabel_forgery"]
    c6 = (f4b.get("forged_verify_pass") is True
          and f4b.get("d4_late2_write_cessation_fooled") is True
          and f4b.get("d4_state_fingerprint_criteria_still_detect_churn") is True
          and f4b["real_late2_accepts_refutes"] == [[3, 2], [2, 1]]
          and f4b["forged_late2_accepts_refutes"] == [[0, 0], [0, 0]])

    # --- C7: strict gate rejects ties, non-strict is caught by leg_b ---
    f5 = fuzz["F5_tie_rank"]
    c7 = (f5["strict_default"]["entries"] == ["rollback", "rollback"]
          and len(f5["strict_default"]["alarms"]) == 0
          and f5["nonstrict_M5"]["entries"] == ["accept", "accept"]
          and "inv4.leg_b_strict" in f5["nonstrict_M5"]["alarms"])

    independent = {"C1": c1, "C2": c2, "C5": c5}
    internal = {"C3": c3, "C4": c4, "C6": c6, "C7": c7}
    if not all(independent.values()):
        verdict = "V3_independent_refuted"
    elif all(internal.values()):
        verdict = "V1_all_consistent"
    else:
        verdict = "V2_partial"

    res = {
        "docs": "1401", "date": "2026-11-15",
        "independent_recomputation": independent,
        "internal_consistency_only": internal,
        "C1_detail": {"landed": landed, "cells": len(rows),
                      "landed_without_alarm": landed_no_alarm,
                      "cells_with_alarm": with_alarm, "reported": summ},
        "C2_sign_flips": flips,
        "C5_detail": {"reported_paths_recount": {"no_TOL": rep_flip_no, "with_TOL": rep_flip_yes},
                      "reported_claims": {"no_TOL": f3["n_flip_without_TOL"],
                                          "with_TOL": f3["n_flip_with_TOL"]},
                      "our_independent_paths": detail,
                      "our_flip_no_tol": flip_no_tol, "our_flip_with_tol": flip_tol,
                      "criterion": "interval containment lo<=d<=hi on [-0.5,1.2], "
                                   "flips counted relative to the FIRST path",
                      "self_correction": "first draft used 'equals decimal 1.2' and got 5 "
                                         "flips; nextafter-1 is below 1.2 but still inside "
                                         "the interval, so containment is the right criterion"},
        "verdict": verdict,
        "caveats": [
            "C3/C4/C6/C7 are INTERNAL consistency checks only; attacks were NOT replayed",
            "C1/C2 use the product's own 'covered' field; the attack itself was not re-run",
            "threat models differ: observation-level (ADV grid) vs file-write-level (F4b); "
            "they must not be pooled into one 'unsound' claim",
            "our own float path set differs from the report's; both are reported",
        ],
    }
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict)
    print("independent", independent, "| internal", internal)
    print("C1 landed", landed, "/", len(rows), "no-alarm", landed_no_alarm,
          "| C2 sign flips", flips)
    print("C5 report paths no_TOL", rep_flip_no, "with_TOL", rep_flip_yes,
          "| our paths flip_no_tol", flip_no_tol, "flip_with_tol", flip_tol)
    return 0


if __name__ == "__main__":
    sys.exit(main())