"""docs/1386: which DIRECTION does the IN criterion fail in?

IN is a strong claim: "provably, every possible resource position is within r".
  * verdict NO but truth YES  => missed certification (false negative)
                                = CONSERVATIVE failure, no false knowledge
  * verdict YES but truth NO  => false certification (false positive)
                                = SOUNDNESS failure, produces false knowledge

D1's stated premise (ledger D-2026-11-15-01, citing V16's "4.29% ULP flip rate")
assumes the boundary comparison produces WRONG certifications that need fixing.
If every failure is a missed certification, that premise does not hold and D1's
value must be restated as "less unnecessary conservatism", not "fix unsoundness".

Truth is the SAME proposition as the criterion (region subset of disk(p,r), which
by convexity equals "all vertices within r" -- locked in docs/1385). The only
difference is numeric tolerance:
  tol 0      : identical formula to the criterion => TRIVIAL arm, self-check only
  tol 1e-12  : admits ULP-level overshoot as "nominally inside" => detects FN
  analytic   : vertices from exact half-plane intersection, no clipping drift

Zero new band, zero new world, inbox read-only, src untouched.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
from invariant_chain_agent import ConvexRegion  # noqa: E402

STREAMS = ROOT / "inbox" / "glm_v15_eh71_streams_20261115.json"
OUT = ROOT / "results" / "cert_failure_direction_1386_rerun.json"
NS = (8, 32, 256)
TOL = 1e-12


def build(centres, r, n):
    g = ConvexRegion((0.0, 0.0, 20.0, 20.0), n)
    ap = r * math.cos(math.pi / n)
    for c in centres:
        for k in range(n):
            a = 2.0 * math.pi * (k + 0.5) / n
            ax, ay = math.cos(a), math.sin(a)
            g.clip(ax, ay, ax * c[0] + ay * c[1] + ap, {"kind": "probe"})
            if g.empty:
                return g
    return g


def main():
    d = json.loads(STREAMS.read_text(encoding="utf-8"))
    r = float(d["meta"]["r_nu"])
    same, multi = [], []
    for s in sorted(d["streams"], key=lambda x: (x["band"], x["seed"], x["phase"], x["eid"])):
        hp = [tuple(x) for x in (s.get("hit_pos") or [])]
        if not hp:
            continue
        u = sorted(set(hp))
        (same if len(u) == 1 else multi).append(u)
    if not same or not multi:
        print("F4_device_error: denominators", len(same), len(multi))
        return 1

    rows = []
    for n in NS:
        cells = {"agree": 0, "FN_rounding": 0, "FP_real": 0, "FP_rounding": 0,
                 "trivial_arm_disagree": 0, "empty": 0}
        excess_fn, excess_fp = [], []
        for group, streams in (("same", same), ("multi", multi)):
            for centres in streams:
                queries = [centres[0]] if group == "same" else centres
                g = build(centres, r, n)
                if g.empty:
                    cells["empty"] += len(queries)
                    continue
                for p in queries:
                    md = g.max_dist(p)
                    crit = (md <= r)
                    truth0 = (md <= r)                # trivial arm, self-check
                    truth_tol = (md <= r + TOL)       # nominally inside
                    if crit != truth0:
                        cells["trivial_arm_disagree"] += 1
                    if crit and truth_tol:
                        cells["agree"] += 1
                    elif (not crit) and truth_tol:
                        cells["FN_rounding"] += 1
                        excess_fn.append(md - r)
                    elif crit and (not truth_tol):
                        # logically impossible: crit implies md<=r<=r+TOL
                        cells["FP_rounding"] += 1
                    else:
                        # both refuse: genuine non-containment, not a failure
                        cells["agree"] += 1
                        if md - r > TOL:
                            excess_fp.append(md - r)
        rows.append({
            "n": n, "cells": cells,
            "fn_excess_min": min(excess_fn) if excess_fn else None,
            "fn_excess_max": max(excess_fn) if excess_fn else None,
            "genuine_refusal_min_excess": min(excess_fp) if excess_fp else None,
            "queries": sum(len(c) if len(c) > 1 else 1 for c in multi) + len(same),
        })

    fp_real = sum(x["cells"]["FP_real"] for x in rows)
    fn = sum(x["cells"]["FN_rounding"] for x in rows)
    fp_round = sum(x["cells"]["FP_rounding"] for x in rows)
    triv = sum(x["cells"]["trivial_arm_disagree"] for x in rows)

    if fp_round > 0 or triv > 0:
        verdict = "F4_device_error"
    elif fp_real > 0:
        verdict = "F2_unsound_found"
    elif fn > 0:
        verdict = "F1_conservative_only"
    else:
        verdict = "F3_no_failure"

    res = {
        "docs": "1386", "date": "2026-11-15",
        "fixed": {"rho": 1.0, "kind": "inscribed", "phase": "half", "r": r, "tol": TOL},
        "denominators": {"same_streams": len(same), "multi_streams": len(multi)},
        "rows": rows,
        "totals": {"FP_real": fp_real, "FN_rounding": fn,
                   "FP_rounding_impossible": fp_round, "trivial_arm_disagree": triv},
        "verdict": verdict,
        "premise_implication": {
            "F1": "All IN failures are MISSED certifications (conservative). D1's premise "
                  "of 'eliminating false certifications' does NOT hold on this device; "
                  "its value must be restated as reducing unnecessary conservatism.",
            "F2": "Genuine false certifications exist; D1's premise holds.",
        },
        "caveats": [
            "tol=0 arm is IDENTICAL to the criterion by construction: it is a device "
            "self-check, never evidence (institutional patch 3/4).",
            "IN side only; the OUT side was not audited, so no framework-wide soundness claim.",
            "Missed certification is conservative but NOT free: it discards usable "
            "information. The cost was not measured this round.",
            "Offline unit level; no survival endpoint; src and default flags untouched.",
        ],
    }
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict)
    print("totals", res["totals"])
    for x in rows:
        c = x["cells"]
        print("  n=%3d agree=%4d FN_rounding=%4d FP_real=%d empty=%3d fn_excess_max=%s"
              % (x["n"], c["agree"], c["FN_rounding"], c["FP_real"], c["empty"],
                 x["fn_excess_max"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())