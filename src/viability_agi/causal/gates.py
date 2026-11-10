"""The five gates.  Pure functions, no I/O, so they can be unit-tested on synthetic data.

1. ``paired_contrast``  - block-paired difference between two arms, with interval and sign test
2. ``permutation_p95``  - label-randomisation threshold for the same difference
3. ``controlled_slope`` - child-to-outcome slope with block, arm and physiological controls
4. ``biological_sign_ok`` - does the fitted link agree with the physiological prior
5. ``sign_consistency``  - do the two links multiply out to the sign of the measured effect
"""

from __future__ import annotations

import math
import random
from typing import Iterable, Sequence

T_48 = 2.011
T_SMALL = 2.069


def mean(xs: Sequence[float]) -> float:
    return sum(xs) / len(xs)


def paired_contrast(a: dict[int, float], b: dict[int, float]) -> dict:
    """a and b are block -> mean; only blocks present in both are used."""
    shared = sorted(set(a) & set(b))
    d = [a[k] - b[k] for k in shared]
    n = len(d)
    if n < 2:
        return {"n": n, "mean": None, "ci95": [None, None], "mde": None,
                "positive": 0, "negative": 0, "sign_p": None}
    m = mean(d)
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    t = T_48 if n <= 48 else 1.98
    nz = [x for x in d if x != 0]
    p = 1.0
    if nz:
        k = sum(1 for x in nz if x > 0)
        nn = len(nz)
        tail = sum(math.comb(nn, i) for i in range(0, min(k, nn - k) + 1)) / 2 ** nn
        p = min(1.0, 2 * tail)
    return {"n": n, "mean": round(m, 6), "sd": round(sd, 6),
            "ci95": [round(m - t * se, 6), round(m + t * se, 6)],
            "mde": round(t * se, 6),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0),
            "sign_p": round(p, 4)}


def permutation_p95(deltas: Sequence[float], n: int = 1000, seed: int = 0) -> float:
    """Random sign flips of a paired difference; returns the 95th percentile of |mean|."""
    if not deltas:
        return 0.0
    rng = random.Random(seed)
    null = []
    for _ in range(n):
        acc = sum(x if rng.random() < 0.5 else -x for x in deltas) / len(deltas)
        null.append(abs(acc))
    null.sort()
    return round(null[max(0, int(0.95 * len(null)) - 1)], 6)


def _ols2(xs, ss, ys) -> dict:
    n = len(xs)
    sxx = sum(x * x for x in xs)
    sss = sum(s * s for s in ss)
    sxs = sum(x * s for x, s in zip(xs, ss))
    sxy = sum(x * y for x, y in zip(xs, ys))
    ssy = sum(s * y for s, y in zip(ss, ys))
    det = sxx * sss - sxs * sxs
    if abs(det) < 1e-12:
        return {"slope": None, "ci95": [None, None], "n": n}
    b1 = (sxy * sss - ssy * sxs) / det
    b2 = (ssy * sxx - sxy * sxs) / det
    rss = sum((y - b1 * x - b2 * s) ** 2 for x, s, y in zip(xs, ss, ys))
    dof = n - 3
    if dof <= 0:
        return {"slope": round(b1, 6), "ci95": [None, None], "n": n}
    s2 = rss / dof
    se = math.sqrt(max(s2 * sss / det, 0.0))
    t = 1.96 if n > 200 else T_48
    return {"slope": round(b1, 6), "se": round(se, 6),
            "ci95": [round(b1 - t * se, 6), round(b1 + t * se, 6)], "n": n}


def _wls2(xs, ss, ys, ws) -> dict:
    """Weighted least squares for y ~ x + s on centred data."""
    n = len(xs)
    sxx = sum(w * x * x for x, w in zip(xs, ws))
    sss = sum(w * s * s for s, w in zip(ss, ws))
    sxs = sum(w * x * s for x, s, w in zip(xs, ss, ws))
    sxy = sum(w * x * y for x, y, w in zip(xs, ys, ws))
    ssy = sum(w * s * y for s, y, w in zip(ss, ys, ws))
    det = sxx * sss - sxs * sxs
    if abs(det) < 1e-12:
        return {"slope": None, "ci95": [None, None], "n": n}
    b1 = (sxy * sss - ssy * sxs) / det
    b2 = (ssy * sxx - sxy * sxs) / det
    rss = sum(w * (y - b1 * x - b2 * s) ** 2 for x, s, y, w in zip(xs, ss, ys, ws))
    dof = n - 3
    if dof <= 0:
        return {"slope": round(b1, 6), "ci95": [None, None], "n": n}
    s2 = rss / dof
    se = math.sqrt(max(s2 * sss / det, 0.0))
    t = 1.96 if n > 200 else T_48
    return {"slope": round(b1, 6), "se": round(se, 6),
            "ci95": [round(b1 - t * se, 6), round(b1 + t * se, 6)], "n": n}


def controlled_slope(records: Iterable, world: str, variable: str, anchor: int,
                     outcome: str = "alive", control: str = "spawn_d",
                     weights: dict[str, float] | None = None) -> dict:
    """Slope of outcome on an early-anchored mediator, with block and arm means removed.

    Removing (arm, block) means takes out both the treatment effect and block difficulty;
    the remaining variation is life-to-life inside the same cell, and the spawn distance is
    added as a second regressor so spawn luck cannot masquerade as a mechanism.
    """
    buckets: dict[tuple, list[tuple[float, float, float]]] = {}
    for r in records:
        if r.world != world:
            continue
        v = r.value(variable, anchor)
        if v is None:
            continue
        c = getattr(r, control, None)
        if c is None:
            continue
        y = getattr(r, outcome, None)
        if y is None:
            continue
        buckets.setdefault((r.arm, getattr(r, "band", None), r.block), []).append(
            (float(v), float(c), float(y)))
    xs, ss, ys, ws = [], [], [], []
    used = 0
    for (arm, _band, _b), trio in buckets.items():
        if len(trio) < 2:
            continue
        if all(t[2] == trio[0][2] for t in trio):
            continue          # no outcome variation inside the cell: contributes nothing
        w = (weights or {}).get(arm, 1.0)
        mx = mean([t[0] for t in trio])
        ms = mean([t[1] for t in trio])
        my = mean([t[2] for t in trio])
        xs += [t[0] - mx for t in trio]
        ss += [t[1] - ms for t in trio]
        ys += [t[2] - my for t in trio]
        ws += [w] * len(trio)
        used += len(trio)
    if used <= 10:
        return {"slope": None, "ci95": [None, None], "n": used}
    ess = (sum(ws) ** 2) / sum(w * w for w in ws) if ws else 0.0
    fit = _wls2(xs, ss, ys, ws) if weights else _ols2(xs, ss, ys)
    fit["ess"] = round(ess, 1)
    return fit


def biological_sign_ok(slope: float | None, expected_sign: int) -> bool:
    if slope is None:
        return False
    if expected_sign == 0:
        return True
    return (slope > 0) == (expected_sign > 0)


def sign_consistency(a_mean: float | None, b_slope: float | None,
                     total_mean: float | None) -> dict:
    def s(x):
        if x is None or abs(x) < 1e-12:
            return 0
        return 1 if x > 0 else -1

    a, b, t = s(a_mean), s(b_slope), s(total_mean)
    path = a * b
    return {"a_sign": a, "b_sign": b, "path_sign": path, "total_sign": t,
            "ok": bool(path != 0 and path == t)}


def excludes_zero(ci: Sequence[float | None]) -> bool:
    lo, hi = ci
    return bool(lo is not None and hi is not None and (lo > 0 or hi < 0))


def cluster_robust_mean(clusters: dict, df_t: float | None = None) -> dict:
    """Pooled mean of block-level values with a cluster-robust (CR1) standard error.

    docs/733: bands are clusters, not independent blocks.  Treating blocks from the same
    band as independent understates the error, and treating bands as the only unit throws
    away within-band precision; CR1 keeps the blocks and inflates by the cluster design.
    """
    vals = [v for vs in clusters.values() for v in vs]
    n = len(vals)
    g = len([k for k, vs in clusters.items() if vs])
    if n < 2 or g < 2:
        return {"n": n, "g": g, "mean": None, "ci95": [None, None], "mde": None}
    m = mean(vals)
    acc = 0.0
    for vs in clusters.values():
        if not vs:
            continue
        s = sum(v - m for v in vs)
        acc += s * s
    cr1 = g / (g - 1)
    var = cr1 * acc / (n * n)
    se = math.sqrt(var)
    t = df_t if df_t is not None else _t_for_df(g - 1)
    return {"n": n, "g": g, "mean": round(m, 6), "se": round(se, 6),
            "ci95": [round(m - t * se, 6), round(m + t * se, 6)],
            "mde": round(t * se, 6), "t": t}


def _t_for_df(df: int) -> float:
    table = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571,
             6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228}
    return table.get(df, 1.96)


def random_effects(ds: Sequence[float], ses: Sequence[float]) -> dict:
    """DerSimonian-Laird pooling with bands as the independent unit.

    docs/730: the direction gate must not lean on a single band's sign when the between-band
    spread is as large as the effect itself.
    """
    k = len(ds)
    if k == 0:
        return {"k": 0, "pooled": None, "ci95": [None, None], "tau2": None}
    ws = [1.0 / (se * se) if se > 0 else 0.0 for se in ses]
    sw = sum(ws)
    fixed = sum(w * d for w, d in zip(ws, ds)) / sw if sw > 0 else mean(ds)
    q = sum(w * (d - fixed) ** 2 for w, d in zip(ws, ds))
    c = sw - sum(w * w for w in ws) / sw if sw > 0 else 0.0
    tau2 = max(0.0, (q - (k - 1)) / c) if c > 0 else 0.0
    wr = [1.0 / (se * se + tau2) if se > 0 else 0.0 for se in ses]
    swr = sum(wr)
    pooled = sum(w * d for w, d in zip(wr, ds)) / swr if swr > 0 else mean(ds)
    se_pooled = (1.0 / swr) ** 0.5 if swr > 0 else 0.0
    z = 1.96
    return {"k": k, "pooled": round(pooled, 6), "se": round(se_pooled, 6),
            "ci95": [round(pooled - z * se_pooled, 6), round(pooled + z * se_pooled, 6)],
            "tau2": round(tau2, 6), "tau": round(tau2 ** 0.5, 6),
            "q": round(q, 6), "weights": [round(w, 4) for w in wr]}
