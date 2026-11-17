"""docs/1383: why does the IN verdict swing 128x when only n_poly changes?

From results/d1_space_sweep_1381.json, at rho=1 / inscribed / half phase, the
base multi-place IN count goes 128 -> 32 -> 7 -> 1 -> 2 -> 1 as n goes 8..256,
even though the nominal vertex radius is 1.0 in every case.

An inscribed n-gon is a SUBSET of the disk and grows with n, so coverage should
be non-decreasing. The observed decrease is the anomaly to explain.

Two competing explanations, separated here:
  (a) criterion SHAPE defect: `max_dist(p) <= r` uses the largest VERTEX distance,
      which is not the same question as "is p covered by the region";
  (b) pure float landing: the vertex distance sits at r and rounding decides.

Independent check: evaluate membership by the analytic half-plane test, without
going through ConvexRegion clipping at all, and compare against claim_in.
Zero new band, zero new world, inbox read-only, src untouched.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import json
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
from invariant_chain_agent import ConvexRegion  # noqa: E402

STREAMS = ROOT / "inbox" / "glm_v15_eh71_streams_20261115.json"
OUT = ROOT / "results" / "cert_n_sensitivity_1383_rerun.json"
NS = (8, 16, 32, 64, 128, 256)
RHO = 1.0
PHASE_OFF = 0.5


def area(poly):
    if len(poly) < 3:
        return 0.0
    s = 0.0
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


def build(centres, r, n):
    reg = ConvexRegion((0.0, 0.0, 20.0, 20.0), n)
    ap = r * math.cos(math.pi / n) * RHO
    for p in centres:
        for k in range(n):
            ang = 2.0 * math.pi * (k + PHASE_OFF) / n
            ax, ay = math.cos(ang), math.sin(ang)
            reg.clip(ax, ay, ax * p[0] + ay * p[1] + ap, {"kind": "probe"})
            if reg.empty:
                return reg
    return reg


def analytic_covered(centres, p, r, n, tol=0.0):
    """True iff p lies in EVERY inscribed n-gon around each centre.

    This is the geometric ground truth for "p is in the intersection", computed
    without any polygon clipping. Note this is a DIFFERENT question from
    `max_dist(p) <= r`, which is what the criterion actually asks.
    """
    ap = r * math.cos(math.pi / n) * RHO
    for c in centres:
        for k in range(n):
            ang = 2.0 * math.pi * (k + PHASE_OFF) / n
            ax, ay = math.cos(ang), math.sin(ang)
            if ax * p[0] + ay * p[1] > ax * c[0] + ay * c[1] + ap + tol:
                return False
    return True


def main():
    d = json.loads(STREAMS.read_text(encoding="utf-8"))
    r = float(d["meta"]["r_nu"])
    multi, same = [], []
    for s in sorted(d["streams"], key=lambda x: (x["band"], x["seed"], x["phase"], x["eid"])):
        hp = [tuple(x) for x in (s.get("hit_pos") or [])]
        if not hp:
            continue
        u = sorted(set(hp))
        (same if len(u) == 1 else multi).append(u)
    if not multi or not same:
        print("S5_device_error: denominators", len(same), len(multi))
        return 1

    rows = []
    for n in NS:
        md_same, areas, verts, empties = [], [], [], 0
        in_count = 0
        analytic_count = 0
        disagree = 0
        over_r = 0
        # multi-place: query at every distinct hit position
        for centres in multi:
            reg = build(centres, r, n)
            if reg.empty:
                empties += 1
                continue
            areas.append(area(reg.poly))
            verts.append(len(reg.poly))
            for p in centres:
                md = reg.max_dist(p)
                crit = (md <= r)
                ana = analytic_covered(centres, p, r, n)
                if crit:
                    in_count += 1
                if ana:
                    analytic_count += 1
                if crit != ana:
                    disagree += 1
                if md > r:
                    over_r += 1
        # same-place: max_dist distribution
        for centres in same:
            reg = build(centres, r, n)
            if not reg.empty:
                md_same.append(reg.max_dist(centres[0]))
        rows.append({
            "n": n,
            "multi_queries_total": sum(len(c) for c in multi),
            "criterion_IN": in_count,
            "analytic_covered": analytic_count,
            "disagree": disagree,
            "max_dist_over_r": over_r,
            "empty_regions": empties,
            "area_median": statistics.median(areas) if areas else None,
            "area_min": min(areas) if areas else None,
            "verts_median": statistics.median(verts) if verts else None,
            "same_md_min": min(md_same) if md_same else None,
            "same_md_median": statistics.median(md_same) if md_same else None,
            "same_md_max": max(md_same) if md_same else None,
            "same_md_over_r": sum(1 for x in md_same if x > r),
            "same_md_eq_r": sum(1 for x in md_same if x == r),
            "same_md_under_r": sum(1 for x in md_same if x < r),
        })

    areas_mono = all((rows[i]["area_median"] or 0) <= (rows[i + 1]["area_median"] or 0) + 1e-9
                     for i in range(len(rows) - 1))
    counts = [x["criterion_IN"] for x in rows]
    counts_mono = all(counts[i] <= counts[i + 1] for i in range(len(counts) - 1))
    total_disagree = sum(x["disagree"] for x in rows)

    if total_disagree > 0:
        verdict = "S2_criterion_shape_defect"
    elif areas_mono and not counts_mono:
        verdict = "S4_float_only"
    elif areas_mono and counts_mono:
        verdict = "S3_legitimate_precision"
    else:
        verdict = "S5_device_error"

    res = {
        "docs": "1383", "date": "2026-11-15",
        "fixed": {"rho": RHO, "kind": "inscribed", "phase": "half", "r": r},
        "denominators": {"same_streams": len(same), "multi_streams": len(multi)},
        "rows": rows,
        "area_non_decreasing_in_n": areas_mono,
        "criterion_IN_non_decreasing_in_n": counts_mono,
        "criterion_IN_by_n": counts,
        "total_disagree_criterion_vs_analytic": total_disagree,
        "verdict": verdict,
        "interpretation": {
            "S2": "criterion asks max_dist(p)<=r (largest VERTEX distance), which is NOT "
                  "the same question as 'p is covered by the region'; analytic membership "
                  "disagrees => shape defect, heavier than a float lottery",
            "S4": "criterion and analytic agree; the swing is fully explained by ULP-level "
                  "landing of the vertex distance relative to r",
        },
        "caveats": [
            "analytic_covered uses tol=0 (exact half-plane test); the criterion uses <= r "
            "on a computed hypot, so boundary cases can differ by construction",
            "n_poly is an approximation parameter: larger n means a LARGER inscribed region, "
            "so coverage should be non-decreasing -- a decrease is the anomaly",
            "offline unit level; no survival endpoint; src and default flags untouched",
        ],
    }
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict)
    print("area non-decreasing:", areas_mono, "| IN non-decreasing:", counts_mono)
    print("criterion IN by n:", counts)
    print("analytic covered by n:", [x["analytic_covered"] for x in rows])
    print("total disagree:", total_disagree)
    for x in rows:
        print("  n=%3d area_med=%.6f verts=%s IN=%3d ana=%3d dis=%3d same_md over/eq/under=%d/%d/%d"
              % (x["n"], x["area_median"] or -1, x["verts_median"], x["criterion_IN"],
                 x["analytic_covered"], x["disagree"],
                 x["same_md_over_r"], x["same_md_eq_r"], x["same_md_under_r"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())