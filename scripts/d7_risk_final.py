"""docs/1470: E1 must also check the AGGREGATE direction, not just per-bin gaps.

docs/1469 returned E1_best_calibrated with E_mid as the winner.  That was wrong.
E_mid and E_hi have NEGATIVE aggregate gaps: declared risk is LOWER than the
measured error rate, i.e. they are over-confident overall.

  E_mid: declared 0.000267 vs measured 0.002749 -> measured is 10.3x declared
  E_hi : declared 0.000024 vs measured 0.002749 -> measured is 114x  declared

The absolute gaps are tiny (0.0025) but the RELATIVE multiples are huge: the agent
would believe it almost never errs while its error rate is an order of magnitude
higher.  That is exactly "probability talk wrapping a black box".

Why the bins missed it: E_mid's bulk bin holds 6153 events with deviation
+0.002257, below the absolute threshold DEV=0.05 -- an absolute threshold is far
too lenient for candidates declaring risk at the 1e-5 scale.

Two extra E1 conditions, frozen (both TIGHTEN, never loosen):
  aggregate direction: gap >= 0, OR gap < 0 with |gap| <= 0.1 * measured_rate
  relative multiple  : measured_rate / mean_declared_alpha <= 2.0

Constants 0.1 and 2.0 are declared choices, not fitted.  Over-confidence is
dangerous in proportion to the relative multiple, not the absolute difference.

Expected outcome: E_hi/E_mid are blocked; E_h/E_mix are direction-safe but still
~0.19 off => NO candidate is truly calibrated.  That is a negative result and
must be reported as such.

Zero new band; recomputed from existing products.  No src/world/flag change.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "results" / "d7_risk_estimator_1469.json"
OUT = ROOT / "results" / "d7_risk_estimator_1470.json"
GAP_OK = 0.02
ECE_OK = 0.02
COVER_OK = 0.95
REL_TOL = 0.1
MULT_MAX = 2.0


def gates(s):
    measured = s["measured_rate"]
    declared = s["mean_declared_alpha"]
    gap = s["gap"]
    dir_ok = (gap >= 0.0) or (abs(gap) <= REL_TOL * measured)
    mult = (measured / declared) if declared > 0 else float("inf")
    mult_ok = mult <= MULT_MAX
    return {"aggregate_direction_ok": dir_ok, "relative_multiple": mult,
            "relative_multiple_ok": mult_ok,
            "ece_ok": (s["ece_valid"] is not None
                       and s["ece_valid"] <= ECE_OK),
            "gap_ok": abs(gap) <= GAP_OK,
            "coverage_ok": s["valid_bin_coverage"] >= COVER_OK,
            "no_valid_overconfident_bin": not s["overconfident_valid"]}


def passes_e1(s):
    g = gates(s)
    return all(g[k] for k in ("aggregate_direction_ok", "relative_multiple_ok",
                              "ece_ok", "gap_ok", "coverage_ok",
                              "no_valid_overconfident_bin"))


def judge(replay_ok, den_ok, stats, gap_lo):
    if not replay_ok:
        return "E5_replay_fail"
    if not den_ok:
        return "E4_no_denominator"
    if any(passes_e1(s) for s in stats):
        return "E1_best_calibrated"
    safe = [s for s in stats
            if gates(s)["aggregate_direction_ok"]
            and gates(s)["relative_multiple_ok"]
            and not s["overconfident_valid"]]
    if not safe:
        return "E2_all_overconfident_or_worse"
    if all(abs(s["gap"]) > abs(gap_lo) for s in safe):
        return "E2_all_overconfident_or_worse"
    if any(abs(s["gap"]) < abs(gap_lo) for s in safe):
        return "E3_improved_but_still_off"
    return "E2_all_overconfident_or_worse"


def mutations():
    def st(gap, measured, declared, ece=0.01, cover=1.0, over=None):
        return {"gap": gap, "measured_rate": measured,
                "mean_declared_alpha": declared, "ece_valid": ece,
                "valid_bin_coverage": cover, "overconfident_valid": over or []}
    cases = [
        {"id": "V12_small_gap_but_10x_blocked",
         "s": st(-0.0025, 0.002749, 0.000267),
         "pass": not passes_e1(st(-0.0025, 0.002749, 0.000267))},
        {"id": "V13_safe_direction_passes",
         "s": st(0.001, 0.0027, 0.0017),
         "pass": passes_e1(st(0.001, 0.0027, 0.0017))},
        {"id": "V14_within_relative_tol_passes",
         "s": st(-0.0002, 0.0027, 0.0029),
         "pass": passes_e1(st(-0.0002, 0.0027, 0.0029))},
        {"id": "V15_replay_first",
         "got": judge(False, True, [st(0.001, 0.0027, 0.0017)], 0.197),
         "expected": "E5_replay_fail"},
        {"id": "V16_denominator_second",
         "got": judge(True, False, [st(0.001, 0.0027, 0.0017)], 0.197),
         "expected": "E4_no_denominator"},
        {"id": "V17_all_overconfident",
         "got": judge(True, True, [st(-0.0025, 0.002749, 0.000267)], 0.197),
         "expected": "E2_all_overconfident_or_worse"},
        {"id": "V18_safe_but_far",
         "got": judge(True, True, [st(0.19, 0.0027, 0.1927)], 0.197),
         "expected": "E3_improved_but_still_off"},
    ]
    for c in cases:
        if "expected" in c:
            c["pass"] = c["got"] == c["expected"]
    return cases


def main():
    j = json.loads(SRC.read_text(encoding="utf-8"))
    stats = j["candidates"]
    oracle = j["oracle_ceiling_diagnostic_only"]
    for s in stats + [oracle]:
        s["gates_1470"] = gates(s)
        s["passes_E1_1470"] = passes_e1(s)
    base = stats[0]
    replay_ok = j["replay_ok"]
    den_ok = j["denominator_ok"]
    verdict = judge(replay_ok, den_ok, stats, base["gap"])
    safe = [s for s in stats
            if s["gates_1470"]["aggregate_direction_ok"]
            and s["gates_1470"]["relative_multiple_ok"]
            and not s["overconfident_valid"]]
    best_safe = min(safe, key=lambda s: abs(s["gap"])) if safe else None
    mut = mutations()
    payload = {
        "prereg": "docs/1470 (corrects docs/1469 E1 missing aggregate check)",
        "date": "2026-11-16",
        "verdict": verdict,
        "correction": "docs/1469 judged E1_best_calibrated with E_mid; that was "
                      "WRONG.  E_mid/E_hi have negative aggregate gaps "
                      "(declared risk below measured), i.e. over-confident "
                      "overall: measured is 10.3x / 114x declared.  Absolute "
                      "bin thresholds are too lenient at the 1e-5 risk scale.  "
                      "Two TIGHTENING gates added: aggregate direction and "
                      "relative multiple <= 2.0.",
        "constants_declared": {"relative_tolerance": REL_TOL,
                               "max_relative_multiple": MULT_MAX,
                               "note": "declared choices, not fitted"},
        "n_certified": j["n_certified"], "n_wrong": j["n_wrong"],
        "measured_rate": j["measured_rate"],
        "candidates": stats,
        "oracle_ceiling_diagnostic_only": oracle,
        "best_direction_safe_candidate": best_safe,
        "structural_fact_Eh": j["structural_fact_Eh"],
        "limits": "action threshold unchanged, certified set FIXED (n=6184), "
                  "capacity UNCHANGED; E_rt is an oracle ceiling, never usable; "
                  "zero new band; does not overturn R3/T1/C3/D1; calibration "
                  "is honest self-assessment not soundness; a small absolute "
                  "gap does NOT mean success when the relative multiple is large",
        "replay_ok": replay_ok, "denominator_ok": den_ok,
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    print("VERDICT:", verdict, "| replay_ok", replay_ok, "| den_ok", den_ok)
    for s in stats + [oracle]:
        g = s["gates_1470"]
        tag = " (ORACLE)" if s["candidate"] == "E_rt" else ""
        print("  %-7s gap=%+.6f mult=%8.2f dir_ok=%-5s mult_ok=%-5s E1=%-5s%s"
              % (s["candidate"], s["gap"], g["relative_multiple"],
                 g["aggregate_direction_ok"], g["relative_multiple_ok"],
                 s["passes_E1_1470"], tag))
    if best_safe:
        print("BEST DIRECTION-SAFE:", best_safe["candidate"],
              "gap", best_safe["gap"])
    for c in mut:
        print("  MUT %-34s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())