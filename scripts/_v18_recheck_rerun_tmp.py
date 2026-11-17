"""docs/1388: independent recheck of V18's agent-side readiness readings.

Five claims from the V18 report's readiness table:
  C1 RA2 bracket width median 1.4663 => shrink 73.34% (W0 = 5.5)
  C2 truth inside final bracket 160/160
  C3 bracket inversions 0
  C4 RA1 decision surface bit-identical to base 160/160
  C5 RA1 passive bracket does not shrink (median 5.5, shrink 0%)

Independent implementation: does NOT import V18's readings script.
Zero new band, zero new world, zero lives; inbox read-only.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIVES = ROOT / "inbox" / "glm_v18_lives_v4_20261115.json"
READ = ROOT / "inbox" / "glm_v18_bracket_readings_v4_20261115.json"
OUT = ROOT / "results" / "v18_ready_recheck_1388_rerun.json"

W0 = 5.5
CLAIM_WIDTH = 1.4663
CLAIM_SHRINK = 73.34
CMP_FIELDS = ("alive", "steps", "meals", "steps_log", "forage_log", "bites",
              "n_cert_in", "n_geo_veto", "n_drift_fires")


def key(r):
    return (r["band"], r["family"], r["seed"])


def widths(rows):
    out = []
    for r in rows:
        b = r.get("bracket")
        if not b or "lo_final" not in b or "hi_final" not in b:
            return None
        out.append(b["hi_final"] - b["lo_final"])
    return out


def main():
    j = json.loads(LIVES.read_text(encoding="utf-8"))
    rd = json.loads(READ.read_text(encoding="utf-8"))
    lives = j["lives"]
    r_true = float(j["meta"]["r_true"])

    for arm in ("base", "ra1", "ra2"):
        if arm not in lives or len(lives[arm]) != 160:
            print("V5_device_error: arm", arm, "n=", len(lives.get(arm, [])))
            return 1
    base = sorted(lives["base"], key=key)
    ra1 = sorted(lives["ra1"], key=key)
    ra2 = sorted(lives["ra2"], key=key)
    kb, k1, k2 = [key(x) for x in base], [key(x) for x in ra1], [key(x) for x in ra2]
    if not (kb == k1 == k2):
        print("V5_device_error: seed sets not paired")
        return 1

    w2, w1 = widths(ra2), widths(ra1)
    if w2 is None or w1 is None:
        print("V4_field_missing: bracket fields absent")
        return 1

    med2, med1 = statistics.median(w2), statistics.median(w1)
    shrink2 = (W0 - med2) / W0 * 100.0
    shrink1 = (W0 - med1) / W0 * 100.0

    truth_in = sum(1 for r in ra2
                   if r["bracket"]["lo_final"] <= r_true <= r["bracket"]["hi_final"])
    inv_recomputed = sum(1 for r in ra2
                         if r["bracket"]["lo_final"] > r["bracket"]["hi_final"])
    inv_reported = sum(int(r["bracket"].get("n_inv", 0)) for r in ra2)
    inv_ra1 = sum(1 for r in ra1
                  if r["bracket"]["lo_final"] > r["bracket"]["hi_final"])

    mism = []
    for b, a in zip(base, ra1):
        for f in CMP_FIELDS:
            if b.get(f) != a.get(f):
                mism.append({"seed": b["seed"], "band": b["band"],
                             "family": b["family"], "field": f})
                break
    c4_ok = (len(mism) == 0)

    c1_ok = (abs(med2 - CLAIM_WIDTH) <= 1e-4) and (abs(shrink2 - CLAIM_SHRINK) <= 0.01)
    c2_ok = (truth_in == 160)
    c3_ok = (inv_recomputed == 0 and inv_reported == 0 and inv_ra1 == 0)
    c5_ok = (abs(med1 - W0) <= 1e-9 and abs(shrink1) <= 1e-9)

    checks = {"C1": c1_ok, "C2": c2_ok, "C3": c3_ok, "C4": c4_ok, "C5": c5_ok}
    n_ok = sum(checks.values())
    if n_ok == 5:
        verdict = "V1_all_confirmed"
    elif not (c1_ok and c2_ok and c4_ok):
        verdict = "V3_ready_claim_refuted"
    else:
        verdict = "V2_partial"

    res = {
        "docs": "1388", "date": "2026-11-15",
        "n_lives_per_arm": {a: len(lives[a]) for a in ("base", "ra1", "ra2")},
        "r_true": r_true, "W0": W0,
        "C1": {"width_median_ra2": med2, "claimed": CLAIM_WIDTH,
               "shrink_pct": shrink2, "claimed_shrink_pct": CLAIM_SHRINK,
               "v18_readings_width": rd["width_median"]["ra2"], "match": c1_ok},
        "C2": {"truth_in_final": truth_in, "of": 160, "match": c2_ok},
        "C3": {"inversions_recomputed_ra2": inv_recomputed,
               "inversions_reported_sum_n_inv": inv_reported,
               "inversions_ra1": inv_ra1, "match": c3_ok},
        "C4": {"mismatch_lives": len(mism), "fields_compared": list(CMP_FIELDS),
               "first_mismatches": mism[:5], "match": c4_ok},
        "C5": {"width_median_ra1": med1, "shrink_pct": shrink1,
               "v18_readings_width": rd["width_median"]["ra1"], "match": c5_ok},
        "checks": checks, "verdict": verdict,
        "scope": "readings reproducibility ONLY; does not establish guard soundness, "
                 "device design quality, or world-upgrade feasibility; no p_body extrapolation",
    }
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "| checks", checks)
    print("C1 width_median %.10f (claim %.4f) shrink %.4f%% (claim %.2f%%)"
          % (med2, CLAIM_WIDTH, shrink2, CLAIM_SHRINK))
    print("C2 truth_in %d/160 | C3 inv rec=%d reported=%d ra1=%d"
          % (truth_in, inv_recomputed, inv_reported, inv_ra1))
    print("C4 mismatch lives %d | C5 ra1 median %.10f shrink %.6f%%"
          % (len(mism), med1, shrink1))
    return 0


if __name__ == "__main__":
    sys.exit(main())