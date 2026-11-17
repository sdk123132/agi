"""docs/1381: exhaustive sweep of the IN-criterion geometry, looking for a device
where the BASELINE genuinely mis-certifies co-located streams as IN.

docs/1370 found A5_no_headroom: with the current inscribed 32-gon the vertex sits
~5 ULP OUTSIDE r, so `max_dist(p) <= r` is always false and co-located IN is 0/486.
Owner asked for a brute-force search rather than stopping at "no headroom".

Geometry note correcting the task payload: a CIRCUMSCRIBED polygon has vertex
radius r/cos(pi/n) > r, which makes `<= r` MORE false, not less. It cannot create
headroom. The dimension that can is the radius ratio rho < 1 (vertex rho*r < r),
which really exists in this repo: _chain_invariant_pilot.py:73 uses r*0.5 -- and
its own comment marks that rule "(FALSE)", i.e. a deliberately wrong probe rule.

96 configs = 2 polygon types x 6 n_poly x 4 rho x 2 phase offsets.
Four conditions each: base / margin_only / w6_only / both.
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
OUT = ROOT / "results" / "d1_space_sweep_1381_rerun.json"

TYPES = ("inscribed", "circumscribed")
NS = (8, 16, 32, 64, 128, 256)
RHOS = (1.0, 0.99, 0.95, 0.5)
PHASES = ("half", "int")
CONDS = {"base": (False, False), "margin_only": (True, False),
         "w6_only": (False, True), "both": (True, True)}


def apothem(kind, r, n, rho):
    base = r * math.cos(math.pi / n) if kind == "inscribed" else r
    return base * rho


def build(centres, r, n, kind, rho, phase, margin):
    reg = ConvexRegion((0.0, 0.0, 20.0, 20.0), n)
    ap = apothem(kind, r, n, rho)
    delta = r * (1.0 - math.cos(math.pi / n))
    if margin:
        ap = ap - delta
    off = 0.5 if phase == "half" else 0.0
    for p in centres:
        for k in range(n):
            ang = 2.0 * math.pi * (k + off) / n
            ax, ay = math.cos(ang), math.sin(ang)
            reg.clip(ax, ay, ax * p[0] + ay * p[1] + ap, {"kind": "sweep"})
            if reg.empty:
                return reg
    return reg


def claim(centres, p, r, n, kind, rho, phase, margin, w6):
    reg = build(centres, r, n, kind, rho, phase, margin)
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
    r = float(d["meta"]["r_nu"])
    if len(streams) != 849:
        print("A6_device_error: stream count", len(streams))
        return 1

    same, multi, anchor = [], [], []
    for s in sorted(streams, key=lambda x: (x["band"], x["seed"], x["phase"], x["eid"])):
        hp = [tuple(x) for x in (s.get("hit_pos") or [])]
        if not hp:
            continue
        u = sorted(set(hp))
        if len(u) == 1:
            same.append(u)
        else:
            multi.append(u)
            if (s["eid"] == "food-12" and len(u) == 3
                    and abs(float(s.get("max_pair_sep") or 0) - 1.11668782) < 1e-6):
                anchor.append(u)
    if not same or not multi or not anchor:
        print("A6_device_error: denominators", len(same), len(multi), len(anchor))
        return 1

    rows = []
    for kind in TYPES:
        for n in NS:
            for rho in RHOS:
                for phase in PHASES:
                    tally = {c: {"same": 0, "multi": 0} for c in CONDS}
                    anchor_both = False
                    for centres in same:
                        for c, (mg, w6) in CONDS.items():
                            if claim(centres, centres[0], r, n, kind, rho, phase, mg, w6):
                                tally[c]["same"] += 1
                    for centres in multi:
                        for p in centres:
                            for c, (mg, w6) in CONDS.items():
                                if claim(centres, p, r, n, kind, rho, phase, mg, w6):
                                    tally[c]["multi"] += 1
                    for centres in anchor:
                        for p in centres:
                            if claim(centres, p, r, n, kind, rho, phase, True, True):
                                anchor_both = True
                    # analytic geometry cross-check
                    ap = apothem(kind, r, n, rho)
                    vertex_r = ap / math.cos(math.pi / n)
                    rows.append({
                        "kind": kind, "n": n, "rho": rho, "phase": phase,
                        "apothem": ap, "vertex_radius": vertex_r,
                        "vertex_within_r": vertex_r < r,
                        "tally": tally, "anchor_both_true": anchor_both,
                    })

    with_space = [x for x in rows if x["tally"]["base"]["same"] > 0]
    a1, a2, a3 = [], [], []
    for x in with_space:
        b, both = x["tally"]["base"], x["tally"]["both"]
        if both["same"] > 0:
            a3.append(x)
        elif not x["anchor_both_true"]:
            a3.append(x)
        elif both["multi"] > b["multi"]:
            a2.append(x)
        else:
            a1.append(x)

    if a1:
        verdict = "A1_space_found_and_fixed"
    elif a2:
        verdict = "A2_space_found_but_widened"
    elif a3:
        verdict = "A3_space_found_w6_fails"
    else:
        verdict = "A5_no_space_anywhere"

    def brief(x):
        return {"kind": x["kind"], "n": x["n"], "rho": x["rho"], "phase": x["phase"],
                "vertex_radius": round(x["vertex_radius"], 12),
                "base": x["tally"]["base"], "both": x["tally"]["both"],
                "anchor_both": x["anchor_both_true"]}

    res = {
        "docs": "1381", "date": "2026-11-15",
        "n_configs": len(rows), "denominators": {"same": len(same), "multi": len(multi),
                                                "anchor_streams": len(anchor)},
        "configs_with_headroom": len(with_space),
        "headroom_by_rho": {str(rho): sum(1 for x in with_space if x["rho"] == rho) for rho in RHOS},
        "headroom_by_kind": {k: sum(1 for x in with_space if x["kind"] == k) for k in TYPES},
        "A1": [brief(x) for x in a1], "A2": [brief(x) for x in a2], "A3": [brief(x) for x in a3],
        "verdict": verdict,
        "payload_geometry_claim_refuted": all(
            x["tally"]["base"]["same"] == 0 for x in rows
            if x["kind"] == "circumscribed" and x["rho"] == 1.0),
        "rows": rows,
        "caveats": [
            "rho=0.5 exists in _chain_invariant_pilot.py:73 but its own comment marks the rule "
            "'(FALSE)' -- a deliberately wrong probe rule, NOT a real certification need.",
            "rho in (0.95,0.99) is a conservative margin, physically arguable, but NOT used by "
            "current code.",
            "A1 requires both.multi <= base.multi to exclude wholesale widening (docs/1370 lesson).",
            "Offline unit level only; no survival endpoint; src and default flags untouched.",
        ],
    }
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "| configs", len(rows), "| with headroom", len(with_space))
    print("headroom by rho", res["headroom_by_rho"], "| by kind", res["headroom_by_kind"])
    print("payload circumscribed claim refuted:", res["payload_geometry_claim_refuted"])
    for lbl in ("A1", "A2", "A3"):
        if res[lbl]:
            print(lbl, "count", len(res[lbl]), "first", json.dumps(res[lbl][0], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())