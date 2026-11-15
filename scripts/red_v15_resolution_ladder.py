"""docs/1371 follow-up: resolution ladder for the hits-only counterfactual.

The first pass (q_step 0.05) gave hits_only M* = 0.2549 >= cr, seemingly refuting
the RED team's 0.1391 < cr. But RED used q_step 0.01 on the SAME full box, and the
discrepancy 0.116 is far above the 0.03 precision budget the pre-registration
allowed. So the honest verdict is V4_resolution_insufficient, not V2.

This script walks q_step 0.05 -> 0.025 -> 0.01 on the full box and checks whether
M* decreases monotonically towards RED's value. M(p) = min over Fq, so a FINER q
grid can only LOWER M*; the far-field support constraint is direction-sensitive
and a coarse grid misses the worst direction.

p is scanned coarse then refined around the argmax, so the max over p is not
under-sampled. Zero new band, zero new world, inbox read-only.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
STREAMS = ROOT / "inbox" / "glm_v15_eh71_streams_20261115.json"
OUT = ROOT / "results" / "red_v15_resolution_ladder_1371.json"
CR = 0.1767766952966369
TOL = 1e-9
BOX = 20.0


def locate(streams):
    for s in streams:
        if (s["band"] == 2210100 and s["family"] == "sparse_8"
                and s["seed"] == 5 and s["phase"] == 2 and s["eid"] == "food-12"):
            return s
    return None


def make_q(step):
    n = int(round(BOX / step)) + 1
    ax = np.linspace(0.0, BOX, n)
    QX, QY = np.meshgrid(ax, ax, indexing="ij")
    return QX.ravel(), QY.ravel()


def h_of(qx, qy, hits):
    h = np.zeros(len(qx))
    for hx, hy in hits:
        d = np.sqrt((qx - hx) ** 2 + (qy - hy) ** 2)
        np.maximum(h, d, out=h)
    return h


def M_at(p, qx, qy, h, sel):
    dx = qx[sel] - p[0]
    dy = qy[sel] - p[1]
    return float(np.min(h[sel] - np.sqrt(dx * dx + dy * dy)))


def p_candidates(q_true, h_true, step, centre=None, half=None):
    if centre is None:
        lo_x, hi_x = max(0.0, q_true[0] - h_true), min(BOX, q_true[0] + h_true)
        lo_y, hi_y = max(0.0, q_true[1] - h_true), min(BOX, q_true[1] + h_true)
    else:
        lo_x, hi_x = max(0.0, centre[0] - half), min(BOX, centre[0] + half)
        lo_y, hi_y = max(0.0, centre[1] - half), min(BOX, centre[1] + half)
    nx = max(int(round((hi_x - lo_x) / step)) + 1, 2)
    ny = max(int(round((hi_y - lo_y) / step)) + 1, 2)
    PX, PY = np.meshgrid(np.linspace(lo_x, hi_x, nx),
                         np.linspace(lo_y, hi_y, ny), indexing="ij")
    P = np.stack([PX.ravel(), PY.ravel()], axis=1)
    return P[np.sqrt((P[:, 0] - q_true[0]) ** 2 + (P[:, 1] - q_true[1]) ** 2) <= h_true]


def run_cell(qx, qy, h, mu, q_true, h_true, p_coarse, p_fine_step):
    sel = h < mu - TOL
    if not sel.any():
        return None
    best, bp = -math.inf, None
    for p in p_coarse:
        v = M_at(p, qx, qy, h, sel)
        if v > best:
            best, bp = v, p
    if bp is not None:
        for p in p_candidates(q_true, h_true, p_fine_step, centre=bp, half=p_coarse_step_global):
            v = M_at(p, qx, qy, h, sel)
            if v > best:
                best, bp = v, p
    return {"M_star": best, "p_argmax": [float(bp[0]), float(bp[1])],
            "n_Fq": int(sel.sum()), "ge_cr": bool(best >= CR)}


p_coarse_step_global = 0.05


def main():
    t0 = time.time()
    d = json.loads(STREAMS.read_text(encoding="utf-8"))
    s = locate(d["streams"])
    if s is None:
        print("V5_device_error: stream not found")
        return 1
    hits = sorted({tuple(x) for x in s["hit_pos"]})
    misses = sorted({tuple(x) for x in (s.get("miss_pos") or [])})
    q_true = np.array(s["q"], dtype=float)
    h_true = float(s["h_true"])

    ladder = {}
    for step in (0.05, 0.025, 0.01):
        qx, qy = make_q(step)
        h = h_of(qx, qy, hits)
        pc = p_candidates(q_true, h_true, p_coarse_step_global)
        row = {}
        for label, ms in (("hits_only", []), ("with_miss", misses)):
            if ms:
                mu = np.full(len(qx), np.inf)
                for mx, my in ms:
                    np.minimum(mu, np.sqrt((qx - mx) ** 2 + (qy - my) ** 2), out=mu)
            else:
                mu = np.full(len(qx), np.inf)
            row[label] = run_cell(qx, qy, h, mu, q_true, h_true, pc, 0.005)
        ladder[f"q_{step}"] = row
        print(f"q_step {step}: hits_only M*={row['hits_only']['M_star']:.9f} "
              f"ge_cr={row['hits_only']['ge_cr']} | with_miss M*={row['with_miss']['M_star']:.9f}",
              flush=True)
        del qx, qy, h

    ho = [ladder[k]["hits_only"]["M_star"] for k in ("q_0.05", "q_0.025", "q_0.01")]
    monotone_decreasing = all(ho[i] >= ho[i + 1] - 1e-12 for i in range(len(ho) - 1))
    fine = ladder["q_0.01"]
    spread = max(ho) - min(ho)

    if spread > 0.03 and fine["hits_only"]["ge_cr"]:
        verdict = "V4_resolution_insufficient"
    elif (not fine["hits_only"]["ge_cr"]) and fine["with_miss"]["ge_cr"]:
        verdict = "V1_direction_confirmed"
    elif fine["hits_only"]["ge_cr"] and spread <= 0.03:
        verdict = "V2_direction_refuted"
    elif not fine["with_miss"]["ge_cr"]:
        verdict = "V3_both_below"
    else:
        verdict = "V4_resolution_insufficient"

    res = {"docs": "1371", "date": "2026-11-15", "cr": CR,
           "ladder": ladder, "hits_only_ladder": ho,
           "monotone_decreasing_in_q_resolution": monotone_decreasing,
           "spread": spread,
           "red_claim_hits_only": 0.139056763,
           "red_claim_with_miss_fullbox": 0.378150957,
           "elapsed_s": round(time.time() - t0, 1),
           "verdict": verdict,
           "scope": "single food-12 stream; grid estimate; p refined around coarse argmax"}
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict, "| monotone", monotone_decreasing, "| spread", round(spread, 6))
    return 0


if __name__ == "__main__":
    sys.exit(main())