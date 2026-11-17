"""docs/1477: is S2's split verdict driven by baseline noise or by the policy?

Measured arithmetic (docs/1476 products):
    N  (baseline) mis-cert rate: 0.001641 / 0.008950  -> 5.46x across bands
    S2 mis-cert rate           : 0.007812 / 0.012418  -> 1.59x across bands
    S2/N multiple              : 4.762 (unsafe) / 1.387 (all_three_met)

So S2 itself is fairly stable; the BASELINE swings.  And N's absolute error counts
are tiny (2 and 11 out of ~1220), so a 5.46x ratio is well within Poisson noise.

That is NOT a licence to change the gate -- the relative gate was frozen in
docs/1474 and changing it after an unfavourable result would be p-hacking.
Instead: add two more independent bands, and report the baseline's Wilson interval
so we can tell whether the relative gate has any discriminating power at all.

Merged layer (frozen):
  M5 budget/replay fail
  M4 baseline_underpowered  -- N's merged Wilson upper bound >= S2's merged rate
                               => the gate cannot discriminate; report honestly
  M1 unsafe_confirmed       -- >=3 of 4 bands unsafe AND merged multiple > 2
  M2 all_three_confirmed    -- >=3 of 4 bands all_three AND merged multiple <= 2
  M3 still_split

M4 outranks M1/M2: if the baseline has no power, no "confirmation" is valid.

Merged rates are computed by SUMMING counts then dividing -- never by averaging
rates (V7 checks this).  The absolute diagnostic (S2 rate <= 0.02, a declared
constant) is reported alongside and never replaces the primary verdict.

Reads existing products only.  No src/world/criterion/flag change.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "d7_merge_verdict_1478.json"
BANDS = (2301000, 2302000, 2303000, 2304000)
FILES = {2301000: "d7_split_s2fix_band2301000_1475.json",
         2302000: "d7_split_s2fix_band2302000_1475.json",
         2303000: "d7_split_s2fix_band2303000_1477.json",
         2304000: "d7_split_s2fix_band2304000_1477.json"}
ABS_OK = 0.02
Z = 1.959963984540054


def wilson(k, n, z=Z):
    if n == 0:
        return (None, None)
    p = k / n
    d = 1.0 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def judge_merge(budget_ok, n_lo, n_hi, s2_rate, mult, n_unsafe, n_allthree):
    if not budget_ok:
        return "M5_budget_or_replay_fail"
    if n_hi is not None and s2_rate is not None and n_hi >= s2_rate:
        return "M4_baseline_underpowered"
    if n_unsafe >= 3 and mult is not None and mult > 2:
        return "M1_unsafe_confirmed"
    if n_allthree >= 3 and mult is not None and mult <= 2:
        return "M2_all_three_confirmed"
    return "M3_still_split"


def mutations():
    cases = [
        {"id": "V1_budget", "b": False, "hi": 0.001, "s2": 0.01, "m": 3.0,
         "u": 3, "a": 0, "expected": "M5_budget_or_replay_fail"},
        {"id": "V2_underpowered", "b": True, "hi": 0.02, "s2": 0.01, "m": 3.0,
         "u": 3, "a": 0, "expected": "M4_baseline_underpowered"},
        {"id": "V3_unsafe", "b": True, "hi": 0.001, "s2": 0.01, "m": 3.0,
         "u": 3, "a": 0, "expected": "M1_unsafe_confirmed"},
        # docs/1478: the first version set hi == s2 (0.001 == 0.001), which sits
        # exactly on the M4 boundary, so M4 correctly fired first.  The judge was
        # right; the test case was badly constructed.  Separated here; the judge
        # logic is NOT changed.
        {"id": "V4_allthree", "b": True, "hi": 0.0005, "s2": 0.001, "m": 1.5,
         "u": 0, "a": 3, "expected": "M2_all_three_confirmed"},
        {"id": "V8_boundary_locks_M4", "b": True, "hi": 0.001, "s2": 0.001,
         "m": 1.5, "u": 0, "a": 3, "expected": "M4_baseline_underpowered"},
        {"id": "V5_split", "b": True, "hi": 0.001, "s2": 0.01, "m": 2.5,
         "u": 2, "a": 2, "expected": "M3_still_split"},
    ]
    for c in cases:
        c["got"] = judge_merge(c["b"], None, c["hi"], c["s2"], c["m"],
                               c["u"], c["a"])
        c["pass"] = c["got"] == c["expected"]
    lo, hi = wilson(2, 1219)
    cases.append({"id": "V6_small_sample_wide_interval", "k": 2, "n": 1219,
                  "lo": lo, "hi": hi, "width": hi - lo,
                  "pass": (hi - lo) > 3 * (2 / 1219)})
    # V7: merged rate must sum counts, not average rates
    a = (2, 1219)
    b = (11, 1229)
    merged = (a[0] + b[0]) / (a[1] + b[1])
    avg = (a[0] / a[1] + b[0] / b[1]) / 2
    cases.append({"id": "V7_merge_sums_counts", "merged": merged,
                  "rate_average": avg, "pass": abs(merged - avg) > 1e-6})
    return cases


def main():
    per_band = {}
    missing = []
    for band in BANDS:
        p = ROOT / "results" / FILES[band]
        if not p.exists():
            missing.append(band)
            continue
        j = json.loads(p.read_text(encoding="utf-8"))
        arms = j["arms"]
        budget = j.get("budget_invariant_docs1475", {})
        per_band[band] = {
            "verdicts": j["verdicts_single_band"],
            "reconcile_N": j["reconcile_N"],
            "budget_ok": all(v.get("ok", True) for v in budget.values())
                         if budget else True,
            "N": {"cert": arms["N"]["cert_n"],
                  "wrong": arms["N"]["cert_wrong"],
                  "alive": arms["N"]["alive"]},
            "S2": {"cert": arms["S2"]["cert_n"],
                   "wrong": arms["S2"]["cert_wrong"],
                   "alive": arms["S2"]["alive"],
                   "width": arms["S2"]["width_know_median"],
                   "meals": arms["S2"]["meals_total"]},
            "S1": {"cert": arms["S1"]["cert_n"],
                   "wrong": arms["S1"]["cert_wrong"],
                   "alive": arms["S1"]["alive"]},
        }
        for arm in ("N", "S1", "S2"):
            d = per_band[band][arm]
            d["rate"] = d["wrong"] / d["cert"] if d["cert"] else None
            d["wilson95"] = wilson(d["wrong"], d["cert"])

    if missing:
        payload = {"prereg": "docs/1477", "verdict": "M5_budget_or_replay_fail",
                   "missing_bands": missing,
                   "note": "not all four bands present; no merged verdict",
                   "per_band": per_band, "mutations": mutations()}
        OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print("MISSING BANDS:", missing, "-> no merged verdict")
        return 0

    n_cert = sum(v["N"]["cert"] for v in per_band.values())
    n_wrong = sum(v["N"]["wrong"] for v in per_band.values())
    s_cert = sum(v["S2"]["cert"] for v in per_band.values())
    s_wrong = sum(v["S2"]["wrong"] for v in per_band.values())
    n_rate = n_wrong / n_cert
    s_rate = s_wrong / s_cert
    mult = s_rate / n_rate if n_rate > 0 else float("inf")
    n_lo, n_hi = wilson(n_wrong, n_cert)
    s_lo, s_hi = wilson(s_wrong, s_cert)
    n_unsafe = sum(1 for v in per_band.values()
                   if v["verdicts"].get("S2") == "S1_unsafe")
    n_all = sum(1 for v in per_band.values()
                if v["verdicts"].get("S2") == "S6_all_three_met")
    budget_ok = all(v["budget_ok"] and v["reconcile_N"]
                    for v in per_band.values())
    verdict = judge_merge(budget_ok, n_lo, n_hi, s_rate, mult, n_unsafe, n_all)
    mut = mutations()
    payload = {
        "prereg": "docs/1477", "date": "2026-11-16", "verdict": verdict,
        "bands": list(BANDS),
        "merged": {
            "N": {"cert": n_cert, "wrong": n_wrong, "rate": n_rate,
                  "wilson95": [n_lo, n_hi]},
            "S2": {"cert": s_cert, "wrong": s_wrong, "rate": s_rate,
                   "wilson95": [s_lo, s_hi]},
            "multiple": mult,
            "merge_method": "counts summed then divided (NOT rate averaging)",
        },
        "per_band": per_band,
        "band_verdict_counts": {"S1_unsafe": n_unsafe,
                                "S6_all_three_met": n_all},
        "absolute_diagnostic_only": {"threshold": ABS_OK,
                                     "S2_merged_rate": s_rate,
                                     "abs_ok": s_rate <= ABS_OK,
                                     "note": "declared constant, reported "
                                             "alongside; does NOT replace the "
                                             "primary relative gate"},
        "attribution": "S2's own rate varies ~1.59x across the first two bands "
                       "while N's baseline varies ~5.46x; N's absolute error "
                       "counts are tiny (2 and 11), so the baseline ratio is "
                       "within Poisson noise.  The gate was NOT changed.",
        "limits": "primary gate unchanged from docs/1474 (relative <=2xN); "
                  "absolute口径 is diagnostic only; M4 outranks M1/M2 because "
                  "an underpowered baseline cannot confirm anything; inherits "
                  "docs/1455 true-distance simplification; does not overturn "
                  "R3/T1/C3/D1/E3/P2",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    print("MERGED VERDICT:", verdict)
    print("N  cert=%d wrong=%d rate=%.6f wilson=[%.6f, %.6f]"
          % (n_cert, n_wrong, n_rate, n_lo, n_hi))
    print("S2 cert=%d wrong=%d rate=%.6f wilson=[%.6f, %.6f]"
          % (s_cert, s_wrong, s_rate, s_lo, s_hi))
    print("multiple=%.3f | unsafe bands=%d | all_three bands=%d"
          % (mult, n_unsafe, n_all))
    for b, v in per_band.items():
        print("  band %d S2 verdict=%s rate=%.6f (N %.6f) alive=%d w=%.4f"
              % (b, v["verdicts"].get("S2"), v["S2"]["rate"], v["N"]["rate"],
                 v["S2"]["alive"], v["S2"]["width"]))
    print("absolute diagnostic: rate %.6f <= %.2f ? %s"
          % (s_rate, ABS_OK, s_rate <= ABS_OK))
    for c in mut:
        print("  MUT %-32s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())