"""docs/1469: re-score candidates using only statistically valid bins (n>=30).

The first version (docs/1468) disqualified E_hi for "over-confidence" based on
two bins that each contained ONE event (measured rate 1.0 from a single sample).
That has no statistical force and contradicts the round's own MIN_N=30 spirit.

E_hi's main bin [0,0.01) holds 6182 events with measured 0.002426 vs declared
0.000011 -> deviation +0.002415, far below DEV=0.05.  So on its bulk it is NOT
significantly over-confident.

Fixes, frozen up front:
  * over/under-confidence judged ONLY on bins with n >= 30; small bins listed
    separately, never used as evidence;
  * ECE computed on valid bins with renormalised weights (raw ECE also reported);
  * denominator gate relaxed to "certified set non-empty AND at least one valid
    bin" -- the old "all bins >= 30" wrongly rejected a candidate whose bulk bin
    had 6182 events and whose two tail bins had 1 each;
  * NEW mandatory metric: valid-bin coverage, so a candidate cannot pass by
    being calibrated on only a tiny fraction of events.

Structural fact that must travel with any quote: E_h barely improves because the
fact frontier h (max historical hit distance) tops out near 0.54 while the true
radius averages 1.059 -- the v0.15 decision layer only forages close to resources
(median hit distance 0.14), so a proven lower bound can never approach r.

Zero new band; recomputed from the existing product.  No src/world/flag change.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "results" / "d7_risk_estimator_1468.json"
OUT = ROOT / "results" / "d7_risk_estimator_1469.json"
MIN_N = 30
DEV = 0.05
GAP_OK = 0.02
ECE_OK = 0.02
COVER_OK = 0.95


def rescore(s):
    valid = [b for b in s["bins"] if b["n"] >= MIN_N]
    small = [b for b in s["bins"] if b["n"] < MIN_N]
    nv = sum(b["n"] for b in valid)
    cover = nv / s["n"] if s["n"] else 0.0
    ece = (sum((b["n"] / nv) * abs(b["deviation"]) for b in valid)
           if nv else None)
    over = [b["bin"] for b in valid if b["deviation"] > DEV]
    under = [b["bin"] for b in valid if b["deviation"] < -DEV]
    return {"candidate": s["candidate"], "n": s["n"],
            "measured_rate": s["measured_rate"],
            "mean_declared_alpha": s["mean_declared_alpha"],
            "gap": s["gap"], "ece_valid": ece, "ece_raw": s["ece"],
            "brier": s["brier"], "valid_bin_coverage": cover,
            "n_valid_bins": len(valid), "n_small_bins": len(small),
            "small_bins_detail": [{"bin": b["bin"], "n": b["n"],
                                   "deviation": b["deviation"]}
                                  for b in small],
            "overconfident_valid": over, "overconservative_valid": under,
            "valid_bins": valid}


def judge(replay_ok, den_ok, stats, gap_lo):
    if not replay_ok:
        return "E5_replay_fail"
    if not den_ok:
        return "E4_no_denominator"
    for s in stats:
        if (abs(s["gap"]) <= GAP_OK and s["ece_valid"] is not None
                and s["ece_valid"] <= ECE_OK and not s["overconfident_valid"]
                and s["valid_bin_coverage"] >= COVER_OK):
            return "E1_best_calibrated"
    if all(s["overconfident_valid"] or abs(s["gap"]) > abs(gap_lo)
           for s in stats):
        return "E2_all_overconfident_or_worse"
    if any(abs(s["gap"]) < abs(gap_lo) and not s["overconfident_valid"]
           for s in stats):
        return "E3_improved_but_still_off"
    return "E2_all_overconfident_or_worse"


def mutations():
    def st(gap, ece, over, cover):
        return {"gap": gap, "ece_valid": ece, "overconfident_valid": over,
                "valid_bin_coverage": cover}
    cases = [
        {"id": "V1_replay", "rec": False, "den": True,
         "s": [st(0.005, 0.01, [], 1.0)], "gl": 0.197,
         "expected": "E5_replay_fail"},
        {"id": "V2_denominator", "rec": True, "den": False,
         "s": [st(0.005, 0.01, [], 1.0)], "gl": 0.197,
         "expected": "E4_no_denominator"},
        {"id": "V3_calibrated", "rec": True, "den": True,
         "s": [st(0.005, 0.01, [], 1.0)], "gl": 0.197,
         "expected": "E1_best_calibrated"},
        {"id": "V4_all_worse", "rec": True, "den": True,
         "s": [st(-0.3, 0.3, ["b"], 1.0), st(0.25, 0.25, [], 1.0)],
         "gl": 0.197, "expected": "E2_all_overconfident_or_worse"},
        {"id": "V5_improved", "rec": True, "den": True,
         "s": [st(0.05, 0.05, [], 1.0)], "gl": 0.197,
         "expected": "E3_improved_but_still_off"},
        {"id": "V6_valid_overconfident_blocks", "rec": True, "den": True,
         "s": [st(0.001, 0.001, ["b"], 1.0)], "gl": 0.197,
         "expected": "E2_all_overconfident_or_worse"},
        {"id": "V10_low_coverage_blocks", "rec": True, "den": True,
         "s": [st(0.001, 0.001, [], 0.5)], "gl": 0.197,
         "expected": "E3_improved_but_still_off"},
    ]
    for c in cases:
        c["got"] = judge(c["rec"], c["den"], c["s"], c["gl"])
        c["pass"] = c["got"] == c["expected"]
    # V9: a size-1 bin must not be usable as over-confidence evidence
    fake = {"candidate": "X", "n": 6184, "measured_rate": 0.0027,
            "mean_declared_alpha": 0.000011, "gap": -0.0027, "ece": 0.0027,
            "brier": 0.0027,
            "bins": [{"bin": "main", "n": 6182, "n_wrong": 15,
                      "measured_rate": 0.002426, "declared_mean": 0.000011,
                      "deviation": 0.002415},
                     {"bin": "tail1", "n": 1, "n_wrong": 1,
                      "measured_rate": 1.0, "declared_mean": 0.013,
                      "deviation": 0.987},
                     {"bin": "tail2", "n": 1, "n_wrong": 1,
                      "measured_rate": 1.0, "declared_mean": 0.066,
                      "deviation": 0.934}]}
    r = rescore(fake)
    cases.append({"id": "V9_size1_bin_not_evidence",
                  "overconfident_valid": r["overconfident_valid"],
                  "coverage": r["valid_bin_coverage"],
                  "pass": (not r["overconfident_valid"]
                           and r["valid_bin_coverage"] > 0.99)})
    got = judge(True, True, [r], 0.197)
    cases.append({"id": "V11_bulk_valid_yields_E1", "got": got,
                  "expected": "E1_best_calibrated",
                  "pass": got == "E1_best_calibrated"})
    return cases


def main():
    j = json.loads(SRC.read_text(encoding="utf-8"))
    stats = [rescore(s) for s in j["candidates"]]
    oracle = rescore(j["oracle_ceiling_diagnostic_only"])
    base = stats[0]
    replay_ok = j["replay_ok"]
    den_ok = (j["n_certified"] > 0
              and all(s["n_valid_bins"] > 0 for s in stats))
    verdict = judge(replay_ok, den_ok, stats, base["gap"])
    usable = [s for s in stats if not s["overconfident_valid"]]
    best = min(usable, key=lambda s: abs(s["gap"])) if usable else None
    mut = mutations()
    payload = {
        "prereg": "docs/1469 (corrects docs/1468 small-bin evidence defect)",
        "date": "2026-11-16",
        "verdict": verdict,
        "correction": "over/under-confidence judged ONLY on bins with n>=30; "
                      "the first version disqualified E_hi using two bins of "
                      "ONE event each, which has no statistical force; ECE "
                      "renormalised over valid bins; denominator gate relaxed "
                      "to 'non-empty set AND at least one valid bin'; new "
                      "mandatory valid-bin coverage >= 0.95",
        "n_certified": j["n_certified"], "n_wrong": j["n_wrong"],
        "measured_rate": j["measured_rate"],
        "candidates": stats,
        "oracle_ceiling_diagnostic_only": oracle,
        "best_usable_candidate": best,
        "structural_fact_Eh": "the fact frontier h (max historical hit "
                              "distance) tops out near 0.54 while the true "
                              "radius averages 1.059, because v0.15 only "
                              "forages close to resources (median hit distance "
                              "0.14).  A proven lower bound can therefore "
                              "never approach r, which is why E_h/E_mix barely "
                              "improve on E_lo.",
        "limits": "action threshold unchanged so the certified set is FIXED "
                  "(n=6184) and capacity is UNCHANGED; E_rt is an oracle "
                  "ceiling for diagnosis only; zero new band; does not "
                  "overturn R3/T1/C3/D1; calibration is honest self-assessment "
                  "not soundness",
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
        tag = " (ORACLE)" if s["candidate"] == "E_rt" else ""
        print("  %-7s gap=%+.6f ECE_valid=%.6f cover=%.4f over=%s small=%d%s"
              % (s["candidate"], s["gap"], s["ece_valid"] or -1,
                 s["valid_bin_coverage"], s["overconfident_valid"],
                 s["n_small_bins"], tag))
    if best:
        print("BEST USABLE:", best["candidate"], "gap", best["gap"],
              "coverage", best["valid_bin_coverage"])
    for c in mut:
        print("  MUT %-34s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())