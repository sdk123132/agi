"""docs/1386 follow-up: a GENUINE soundness test with an INDEPENDENT truth.

Self-correction: the first probe's "truth" was `md <= r + TOL`, i.e. the SAME
computed quantity with a looser bound. Since the criterion is `md <= r`,
criterion TRUE logically IMPLIES truth TRUE, so FP == 0 was guaranteed by
construction, not measured. That is a constant-conservative comparator -- the
same defect pattern as docs/1376 / 1382 / 1385.

Here the truth is computed INDEPENDENTLY: the feasible region's vertices are
obtained by exact half-plane intersection using Fraction arithmetic (rational,
no floating point drift), then containment in disk(p, r) is decided from those
exact vertices. The criterion still uses the production ConvexRegion (float).
Only now can a false certification be observed if it exists.

Because the polygon apothem involves cos(pi/n) (irrational), the exact model uses
a rational apothem approximation with a stated bound, and the comparison is
reported with that caveat rather than claimed exact.

Zero new band, zero new world, inbox read-only, src untouched.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import json
import math
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
from invariant_chain_agent import ConvexRegion  # noqa: E402

STREAMS = ROOT / "inbox" / "glm_v15_eh71_streams_20261115.json"
OUT = ROOT / "results" / "cert_soundness_independent_1386.json"
NS = (8, 32)
SCALE = 10 ** 12          # rational grid for exact arithmetic


def to_frac(x):
    return Fraction(int(round(x * SCALE)), SCALE)


def exact_clip(poly, ax, ay, rhs):
    """Sutherland-Hodgman with exact rational arithmetic."""
    if not poly:
        return []
    out = []
    n = len(poly)
    for i in range(n):
        cur, nxt = poly[i], poly[(i + 1) % n]
        dc = ax * cur[0] + ay * cur[1] - rhs
        dn = ax * nxt[0] + ay * nxt[1] - rhs
        if dc <= 0:
            out.append(cur)
        if (dc < 0 < dn) or (dn < 0 < dc):
            t = dc / (dc - dn)
            out.append((cur[0] + t * (nxt[0] - cur[0]),
                        cur[1] + t * (nxt[1] - cur[1])))
    return out if len(out) >= 3 else []


def exact_region(centres, r, n):
    poly = [(to_frac(0.0), to_frac(0.0)), (to_frac(20.0), to_frac(0.0)),
            (to_frac(20.0), to_frac(20.0)), (to_frac(0.0), to_frac(20.0))]
    ap = r * math.cos(math.pi / n)
    for c in centres:
        for k in range(n):
            a = 2.0 * math.pi * (k + 0.5) / n
            ax, ay = to_frac(math.cos(a)), to_frac(math.sin(a))
            rhs = ax * to_frac(c[0]) + ay * to_frac(c[1]) + to_frac(ap)
            poly = exact_clip(poly, ax, ay, rhs)
            if not poly:
                return []
    return poly


def float_region(centres, r, n):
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

    # cap workload: exact rational clipping is slow; sample deterministically
    same_s = same[:60]
    multi_s = multi[:30]

    rows = []
    for n in NS:
        fp = fn = agree = 0
        skipped = 0
        max_exact_excess = None
        fp_witness = None
        for group, streams in (("same", same_s), ("multi", multi_s)):
            for centres in streams:
                queries = [centres[0]] if group == "same" else centres
                g = float_region(centres, r, n)
                ex = exact_region(centres, r, n)
                if g.empty or not ex:
                    skipped += len(queries)
                    continue
                for p in queries:
                    md = g.max_dist(p)
                    crit = (md <= r)
                    # INDEPENDENT truth from exact rational vertices
                    px, py = to_frac(p[0]), to_frac(p[1])
                    rr = to_frac(r) ** 2
                    d2max = max((vx - px) ** 2 + (vy - py) ** 2 for vx, vy in ex)
                    truth = (d2max <= rr)
                    if crit and not truth:
                        fp += 1
                        if fp_witness is None:
                            fp_witness = {"p": list(p), "centres": [list(c) for c in centres],
                                          "md": md, "exact_max_dist": math.sqrt(float(d2max))}
                    elif (not crit) and truth:
                        fn += 1
                    else:
                        agree += 1
                    ex_dist = math.sqrt(float(d2max)) - r
                    if max_exact_excess is None or ex_dist > max_exact_excess:
                        max_exact_excess = ex_dist
        rows.append({"n": n, "false_certifications": fp, "missed_certifications": fn,
                     "agree": agree, "skipped_empty": skipped,
                     "max_exact_excess_over_r": max_exact_excess,
                     "fp_witness": fp_witness,
                     "sampled": {"same": len(same_s), "multi": len(multi_s)}})

    fp_tot = sum(x["false_certifications"] for x in rows)
    fn_tot = sum(x["missed_certifications"] for x in rows)
    verdict = "T2_unsound_found" if fp_tot > 0 else (
        "T1_conservative_only_independent" if fn_tot > 0 else "T3_no_failure")

    res = {
        "docs": "1386", "date": "2026-11-15",
        "truth_source": "exact rational (Fraction) half-plane intersection, independent of "
                        "the float ConvexRegion used by the criterion",
        "rational_scale": SCALE,
        "rows": rows, "totals": {"FP": fp_tot, "FN": fn_tot},
        "verdict": verdict,
        "self_correction": "the first probe used md<=r+TOL as truth, which the criterion "
                           "logically implies; FP==0 there was guaranteed, not measured. "
                           "This probe removes that defect.",
        "caveats": [
            "cos(pi/n) is irrational: the exact model uses a rational approximation at "
            "scale 1e-12, so 'exact' means exact w.r.t. that rationalised input, not the "
            "true transcendental geometry.",
            "Deterministic subsample (60 same-place, 30 multi-place) because rational "
            "clipping is slow; NOT a full 612-stream scan.",
            "IN side only; OUT side not audited.",
        ],
    }
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "| totals", res["totals"])
    for x in rows:
        print("  n=%3d FP=%d FN=%d agree=%d skipped=%d max_exact_excess=%s"
              % (x["n"], x["false_certifications"], x["missed_certifications"],
                 x["agree"], x["skipped_empty"], x["max_exact_excess_over_r"]))
        if x["fp_witness"]:
            print("    FP witness:", json.dumps(x["fp_witness"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())