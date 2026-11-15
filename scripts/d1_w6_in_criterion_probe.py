"""docs/1369: offline unit-level probe for the certification IN criterion.

D1 (apothem shrink) + W6 (same-place exclusion), four conditions:
  base / margin_only / w6_only / both

Device limits (pre-registered in docs/1369 §4, must be quoted with any result):
  * hit-disk intersection ONLY -- no visibility-flip half-planes;
  * criterion UNIT level, NOT a full-device rerun;
  * NO survival endpoint, no survival claim.

Reads inbox V15 streams read-only. Zero new band, zero new world.
Deterministic reduction: sorted by (band, seed, phase, eid).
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
OUT = ROOT / "results" / "d1_w6_in_criterion_1369.json"
N_POLY = 32


def build_in_region(centres, r, n, margin):
    """Replicate CertifiedCuriosityAgent._clip_disk_in exactly."""
    reg = ConvexRegion((0.0, 0.0, 20.0, 20.0), n)
    ap = r * math.cos(math.pi / n)
    delta = r * (1.0 - math.cos(math.pi / n))
    if margin:
        ap = ap - delta
    for p in centres:
        for k in range(n):
            ang = 2.0 * math.pi * (k + 0.5) / n
            ax, ay = math.cos(ang), math.sin(ang)
            reg.clip(ax, ay, ax * p[0] + ay * p[1] + ap, {"kind": "probe"})
            if reg.empty:
                return reg
    return reg


def claim_in(centres, p, r, n, margin, w6):
    reg = build_in_region(centres, r, n, margin)
    if reg.empty or reg.max_dist(p) > r:
        return False
    if w6:
        delta = r * (1.0 - math.cos(math.pi / n))
        if not any(math.hypot(c[0] - p[0], c[1] - p[1]) > delta for c in centres):
            return False
    return True


def main():
    d = json.loads(STREAMS.read_text(encoding="utf-8"))
    streams = d["streams"]
    meta = d["meta"]
    r = float(meta["r_nu"])
    delta = r * (1.0 - math.cos(math.pi / N_POLY))

    if len(streams) != 849:
        print("A6_device_error: stream count", len(streams))
        return 1

    conds = {"base": (False, False), "margin_only": (True, False),
             "w6_only": (False, True), "both": (True, True)}
    tally = {c: {"same": 0, "multi": 0} for c in conds}
    denom = {"same": 0, "multi": 0}
    food12_three = []
    seps = []
    boundary_equal = 0

    ordered = sorted(streams, key=lambda s: (s["band"], s["seed"], s["phase"], s["eid"]))
    for s in ordered:
        hp = [tuple(x) for x in (s.get("hit_pos") or [])]
        if not hp:
            continue
        uniq = sorted(set(hp))
        kind = "same" if len(uniq) == 1 else "multi"
        denom[kind] += 1
        if kind == "multi":
            seps.append(float(s.get("max_pair_sep") or 0.0))
        # query at every distinct hit position (deterministic order)
        for p in uniq:
            if kind == "same":
                reg0 = build_in_region(uniq, r, N_POLY, False)
                if not reg0.empty and reg0.max_dist(p) == r:
                    boundary_equal += 1
            for cname, (mg, w6) in conds.items():
                if claim_in(uniq, p, r, N_POLY, mg, w6):
                    tally[cname][kind] += 1
            if (s["eid"] == "food-12" and len(uniq) == 3
                    and abs(float(s.get("max_pair_sep") or 0) - 1.11668782) < 1e-6):
                food12_three.append({
                    "band": s["band"], "seed": s["seed"], "phase": s["phase"],
                    "sep": s.get("max_pair_sep"),
                    "claims": {c: claim_in(uniq, p, r, N_POLY, mg, w6)
                               for c, (mg, w6) in conds.items()}})

    if denom["same"] == 0 or denom["multi"] == 0:
        print("A6_device_error: zero denominator", denom)
        return 1

    base_same = tally["base"]["same"]
    both_same = tally["both"]["same"]
    both_multi = tally["both"]["multi"]
    anchor_ok = any(x["claims"]["both"] for x in food12_three)

    if base_same == 0:
        verdict = "A5_no_headroom"
    elif both_same > 0:
        verdict = "A3_w6_ineffective"
    elif both_multi == 0:
        verdict = "A2_over_shrink"
    elif not anchor_ok:
        verdict = "A2_over_shrink"
    else:
        verdict = "A1_fixed_anchor_met"

    res = {
        "docs": "1369", "date": "2026-11-15",
        "device": "hit-disk intersection only; criterion UNIT level; NO survival endpoint",
        "n_streams": len(streams), "denominators": denom,
        "r": r, "delta": delta, "n_poly": N_POLY,
        "min_multi_sep": min(seps) if seps else None,
        "min_sep_over_delta": (min(seps) / delta) if seps else None,
        "baseline_boundary_equal_count": boundary_equal,
        "tally": tally,
        "food12_three_point_anchor": food12_three,
        "anchor_food12_both_true": anchor_ok,
        "verdict": verdict,
    }
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "| denom", denom, "| tally", json.dumps(tally))
    print("boundary_equal(base, same-place)", boundary_equal,
          "| min_sep/delta", round(res["min_sep_over_delta"], 2),
          "| food12 anchor", anchor_ok)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())