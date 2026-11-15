"""docs/1371: independent recompute of the RED team's directional correction.

Question: is `miss` load-bearing for certification (RED inbox claim), or merely a
margin amplifier (V15 published claim)?

Criterion (re-implemented from the published definition, NOT imported from the
RED script, so a shared implementation bug cannot pass silently):

    h(q) = max_i d(q, hit_i)
    mu(q) = min_j d(q, miss_j)          (+inf when there are no misses)
    Fq   = {q : h(q) < mu(q) - TOL}
    M(p) = min_{q in Fq} [ h(q) - d(p, q) ]      p restricted to disk(q_true, h_true)
    M*   = max_p M(p)

Four cells: {with_miss, hits_only} x {full_box, local_window +-1.5}.
Zero new band, zero new world, inbox read-only.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
STREAMS = ROOT / "inbox" / "glm_v15_eh71_streams_20261115.json"
OUT = ROOT / "results" / "red_v15_direction_recheck_1371.json"

CR = 0.1767766952966369
TOL = 1e-9
BOX = 20.0
Q_STEP = 0.05
P_STEP = 0.02


def locate(streams):
    for s in streams:
        if (s["band"] == 2210100 and s["family"] == "sparse_8"
                and s["seed"] == 5 and s["phase"] == 2 and s["eid"] == "food-12"):
            return s
    return None


def geometry(s):
    hits = sorted({tuple(x) for x in s["hit_pos"]})
    q_true = np.array(s["q"], dtype=float)
    h_true = float(s["h_true"])
    edges = []
    for i in range(len(hits)):
        for j in range(i + 1, len(hits)):
            edges.append(math.dist(hits[i], hits[j]))
    return hits, q_true, h_true, sorted(edges)


def grid(lo, hi, step):
    n = int(round((hi - lo) / step)) + 1
    return np.linspace(lo, hi, n)


def margin_star(hits, misses, q_true, h_true, window):
    """Return (M*, n_p, n_Fq_at_argmax, empty_Fq_flag)."""
    if window is None:
        qx = grid(0.0, BOX, Q_STEP)
        qy = grid(0.0, BOX, Q_STEP)
    else:
        allh = np.array(hits)
        lo_x = max(0.0, allh[:, 0].min() - window)
        hi_x = min(BOX, allh[:, 0].max() + window)
        lo_y = max(0.0, allh[:, 1].min() - window)
        hi_y = min(BOX, allh[:, 1].max() + window)
        qx = grid(lo_x, hi_x, Q_STEP)
        qy = grid(lo_y, hi_y, Q_STEP)
    QX, QY = np.meshgrid(qx, qy, indexing="ij")
    QP = np.stack([QX.ravel(), QY.ravel()], axis=1)

    H = np.array(hits, dtype=float)
    hq = np.max(np.linalg.norm(QP[:, None, :] - H[None, :, :], axis=2), axis=1)
    if misses:
        Mm = np.array(misses, dtype=float)
        muq = np.min(np.linalg.norm(QP[:, None, :] - Mm[None, :, :], axis=2), axis=1)
    else:
        muq = np.full(len(QP), np.inf)
    sel = hq < muq - TOL
    if not sel.any():
        return None, 0, 0, True
    qF, hF = QP[sel], hq[sel]

    px = grid(max(0.0, q_true[0] - h_true), min(BOX, q_true[0] + h_true), P_STEP)
    py = grid(max(0.0, q_true[1] - h_true), min(BOX, q_true[1] + h_true), P_STEP)
    PX, PY = np.meshgrid(px, py, indexing="ij")
    P = np.stack([PX.ravel(), PY.ravel()], axis=1)
    keep = np.linalg.norm(P - q_true[None, :], axis=1) <= h_true
    P = P[keep]
    if len(P) == 0:
        return None, 0, int(sel.sum()), True

    best, best_nF = -math.inf, 0
    for p in P:
        d = np.linalg.norm(qF - p[None, :], axis=1)
        val = float(np.min(hF - d))
        if val > best:
            best, best_nF = val, len(qF)
    return best, len(P), best_nF, False


def main():
    d = json.loads(STREAMS.read_text(encoding="utf-8"))
    s = locate(d["streams"])
    if s is None:
        print("V5_device_error: stream not found")
        return 1
    hits, q_true, h_true, edges = geometry(s)
    misses = sorted({tuple(x) for x in (s.get("miss_pos") or [])})
    if len(hits) != 3 or not misses:
        print("V5_device_error: expected 3 hits and >=1 miss", len(hits), len(misses))
        return 1

    cells = {}
    for label, ms in (("with_miss", misses), ("hits_only", [])):
        for wlabel, w in (("full_box", None), ("local_1.5", 1.5)):
            m, n_p, n_f, empty = margin_star(hits, ms, q_true, h_true, w)
            cells[f"{label}__{wlabel}"] = {
                "M_star": m, "n_p": n_p, "n_Fq": n_f, "empty_Fq": empty,
                "ge_cr": (m is not None and m >= CR)}

    wm = cells["with_miss__full_box"]["M_star"]
    ho = cells["hits_only__full_box"]["M_star"]
    ho_local = cells["hits_only__local_1.5"]["M_star"]

    if any(c["empty_Fq"] for c in cells.values()):
        verdict = "V5_device_error"
    elif wm is not None and wm < CR:
        verdict = "V3_both_below"
    elif ho is not None and ho >= CR:
        verdict = "V2_direction_refuted"
    else:
        verdict = "V1_direction_confirmed"

    res = {
        "docs": "1371", "date": "2026-11-15",
        "stream": {"band": s["band"], "family": s["family"], "seed": s["seed"],
                   "phase": s["phase"], "eid": s["eid"]},
        "geometry": {"n_hits": len(hits), "n_misses": len(misses),
                     "edges": [round(e, 6) for e in edges],
                     "max_pair_sep": round(max(edges), 6),
                     "q_true": q_true.tolist(), "h_true": h_true},
        "cr": CR, "q_step": Q_STEP, "p_step": P_STEP,
        "cells": cells,
        "miss_contribution_full_box": (wm - ho) if (wm is not None and ho is not None) else None,
        "window_effect_hits_only": (ho_local - ho) if (ho_local is not None and ho is not None) else None,
        "verdict": verdict,
        "scope": "single food-12 stream only; NOT a 612-stream rescan; grid lower-bound estimate",
    }
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict)
    for k, v in cells.items():
        print(f"  {k:26s} M*={v['M_star']!r:>22} ge_cr={v['ge_cr']} nFq={v['n_Fq']}")
    print("miss_contribution", res["miss_contribution_full_box"],
          "| window_effect", res["window_effect_hits_only"])
    return 0


if __name__ == "__main__":
    sys.exit(main())