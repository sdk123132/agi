"""docs/1464: calibration must be computed on the CERTIFIED set only.

The first version (docs/1462/1463) pooled 31168 events and got ECE 0.2760.  But
alpha > 0.5 means conf < 0.5 means d_obs > lo, i.e. the K0 criterion does NOT
certify at all.  Those 24984 events (80.2% of the pool) are NON-certifications;
counting them as "certifications" inflates the miscalibration.

Split, frozen up front:
  certified set   alpha <= 0.5 (includes the fact disjunct, conf=1)  -> PRIMARY
  uncertified set alpha >  0.5                                       -> diagnostic

Capacity baseline is the K0 certification count (6184), not the whole pool.

The corrected reading is still a NEGATIVE result, and a clearer one: declared
mean risk 0.199982 vs measured 0.002749 => over-conservative by ~73x.  Mechanism:
sigma_d = sigma = 0.2 overstates the DISTANCE error, because the radial component
of a 2-D Gaussian has smaller spread than sigma (the tangential component does
not change distance to first order).  This was declared as approximation (1) in
docs/1462; here its consequence is quantified, not hidden.

This does NOT claim "switching to a Rice law would fix calibration" -- that needs
its own pre-registration and measurement.

Zero new band.  Reads the existing product; no src/world/criterion/flag change.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "results" / "d7_confidence_1463.json"
OUT = ROOT / "results" / "d7_confidence_1464.json"
BINS = ((0.0, 0.01), (0.01, 0.05), (0.05, 0.10), (0.10, 0.25),
        (0.25, 0.50), (0.50, 1.0000001))
DEV_MAX = 0.05
ECE_MAX = 0.02
MIN_BIN_N = 30


def judge(replay_ok, total_ok, ece, max_dev, all_big, over, under):
    if not replay_ok:
        return "C5_replay_fail"
    if not total_ok:
        return "C4_no_denominator"
    if over:
        return "C2_overconfident"
    if ece <= ECE_MAX and max_dev <= DEV_MAX and all_big:
        return "C1_calibrated"
    if under:
        return "C3_overconservative"
    return "C2_overconfident" if max_dev > DEV_MAX else "C1_calibrated"


def mutations(n_cert, n_uncert, n_total, k0_sum):
    return [
        {"id": "V10_partition_exact", "n_cert": n_cert, "n_uncert": n_uncert,
         "n_total": n_total, "pass": n_cert + n_uncert == n_total},
        {"id": "V11_cert_equals_K0_reconcile", "n_cert": n_cert,
         "k0_sum": k0_sum, "pass": n_cert == k0_sum},
        {"id": "V12_overconservative_direction",
         "pass": judge(True, True, 0.20, 0.20, True, [], [("b", 0.0, 0.2)])
                 == "C3_overconservative"},
        {"id": "V13_overconfident_wins",
         "pass": judge(True, True, 0.20, 0.20, True, [("b", 0.2, 0.0)],
                       [("c", 0.0, 0.2)]) == "C2_overconfident"},
    ]


def main():
    j = json.loads(SRC.read_text(encoding="utf-8"))
    bins = j["bins"]
    cert_bins = [b for b in bins
                 if not b["skipped"] and b["bin"] != "[0.5,1.0000001)"]
    uncert = [b for b in bins if b["bin"] == "[0.5,1.0000001)"][0]

    n_cert = sum(b["n"] for b in cert_bins)
    w_cert = sum(b["n_wrong"] for b in cert_bins)
    n_uncert = uncert["n"]
    n_total = j["n_events_total"]
    k0_sum = sum(r["k0_nt"] for r in j["reconcile_K0_alpha_le_05"])
    replay_ok = all(r["match"] for r in j["reconcile_K0_alpha_le_05"])

    rows = []
    for b in cert_bins:
        rows.append({"bin": b["bin"], "n": b["n"], "n_wrong": b["n_wrong"],
                     "measured_rate": b["measured_rate"],
                     "declared_alpha_mean": b["declared_alpha_mean"],
                     "deviation": b["deviation"]})
    ece = sum((r["n"] / n_cert) * abs(r["deviation"]) for r in rows)
    max_dev = max(abs(r["deviation"]) for r in rows)
    all_big = all(r["n"] >= MIN_BIN_N for r in rows)
    over = [(r["bin"], r["measured_rate"], r["declared_alpha_mean"])
            for r in rows if r["deviation"] > DEV_MAX]
    under = [(r["bin"], r["measured_rate"], r["declared_alpha_mean"])
             for r in rows if r["deviation"] < -DEV_MAX]
    measured = w_cert / n_cert
    declared = sum(r["n"] * r["declared_alpha_mean"] for r in rows) / n_cert
    ratio = declared / measured if measured > 0 else None

    cap = []
    for c in j["capacity_by_alpha"]:
        cap.append({"alpha_threshold": c["alpha_threshold"],
                    "n_cert": c["n_cert"], "n_wrong": c["n_wrong"],
                    "rate": c["rate"],
                    "retention_vs_K0": c["n_cert"] / n_cert})

    verdict = judge(replay_ok, n_cert > 0, ece, max_dev, all_big, over, under)
    mut = mutations(n_cert, n_uncert, n_total, k0_sum)
    payload = {
        "prereg": "docs/1464 (corrects docs/1462/1463 pooling defect)",
        "date": "2026-11-16",
        "verdict": verdict,
        "certified_set": {
            "definition": "alpha <= 0.5 (includes fact disjunct conf=1)",
            "n": n_cert, "n_wrong": w_cert, "measured_rate": measured,
            "mean_declared_alpha": declared,
            "overconservative_by": declared - measured,
            "overconservative_ratio": ratio,
            "ECE_cert": ece, "max_abs_deviation_cert": max_dev,
            "all_bins_n_ge_30": all_big, "bins": rows,
            "overconfident_bins": over, "overconservative_bins": under},
        "uncertified_set_diagnostic": {
            "definition": "alpha > 0.5, i.e. NOT certified under K0",
            "n": n_uncert, "n_unreachable": uncert["n_wrong"],
            "measured_unreachable_rate": uncert["measured_rate"],
            "note": "these are abstentions, NOT certifications; excluded from "
                    "the primary calibration; reported to judge whether "
                    "abstaining was appropriate"},
        "first_version_defect": {
            "pooled_n": n_total, "pooled_ECE": j["ECE"],
            "uncertified_share": n_uncert / n_total,
            "why_wrong": "alpha>0.5 means the K0 criterion does not certify; "
                         "pooling abstentions into calibration inflates ECE",
            "retained_not_overwritten": "results/d7_confidence_1463.json"},
        "capacity_vs_K0": cap,
        "mechanism": "sigma_d = sigma = 0.2 overstates the DISTANCE error: the "
                     "radial component of a 2-D Gaussian has smaller spread "
                     "than sigma (tangential component does not change "
                     "distance to first order) => intervals too wide => conf "
                     "too low => alpha too high.  Declared as approximation "
                     "(1) in docs/1462; consequence quantified here.",
        "limits": "zero new band, recomputed from the existing product; does "
                  "NOT claim a Rice law would fix calibration (untested); does "
                  "NOT overturn R3 or T1; calibration is honest self-assessment "
                  "not soundness; capacity must be read with calibration",
        "replay_ok": replay_ok,
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    print("VERDICT:", verdict, "| replay_ok", replay_ok)
    print("CERTIFIED SET n=%d wrong=%d measured=%.6f declared=%.6f" %
          (n_cert, w_cert, measured, declared))
    print("  overconservative_by=%.6f ratio=%.1fx ECE_cert=%.6f max_dev=%.6f"
          % (declared - measured, ratio or -1, ece, max_dev))
    for r in rows:
        print("  %-16s n=%5d wrong=%3d measured=%.6f declared=%.6f dev=%+.6f"
              % (r["bin"], r["n"], r["n_wrong"], r["measured_rate"],
                 r["declared_alpha_mean"], r["deviation"]))
    print("UNCERTIFIED (diagnostic) n=%d unreachable_rate=%.6f"
          % (n_uncert, uncert["measured_rate"]))
    print("CAPACITY vs K0:")
    for c in cap:
        print("  alpha<=%.2f n=%5d wrong=%3d rate=%.6f retention=%.4f"
              % (c["alpha_threshold"], c["n_cert"], c["n_wrong"],
                 c["rate"] if c["rate"] is not None else -1,
                 c["retention_vs_K0"]))
    for c in mut:
        print("  MUT %-32s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())