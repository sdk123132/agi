"""Reusable segment-level statistics (docs/314 vocabulary, docs/315 arithmetic).

Every judgment from now on calls this instead of re-deriving:
  - per-segment E1 (alive pp) and E2 (meals_first50 delta) from seed_rows
  - percentile and t(7) intervals over segments (t is the one to report for <= 10 clusters)
  - same-sign counts
  - coverage simulation for the two interval kinds

Usage:
    from scripts.seg_stats import segment_stats
    out = segment_stats(seed_rows, segments)

seed_rows: iterable of {"seed": int, "arm": "transfer|scratch|neutral", "alive": 0/1,
                        "meals50": float}
"""
from __future__ import annotations

import math

import numpy as np

T975_7 = 2.364624


def _assign(seed_rows, segments):
    by = {}
    for r in seed_rows:
        idx = None
        for i, (base, n) in enumerate(segments):
            if base <= r["seed"] < base + n:
                idx = i
                break
        if idx is None:
            raise ValueError(f"seed {r['seed']} not in any segment")
        by.setdefault(idx, {}).setdefault(r["arm"], []).append(r)
    return by


def _ci(v, rng, n_boot=2000):
    boots = v[rng.integers(0, len(v), size=(n_boot, len(v)))].mean(axis=1)
    pct = [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))]
    m, sd = float(v.mean()), float(v.std(ddof=1))
    half = T975_7 * sd / math.sqrt(len(v))
    return pct, [m - half, m + half], sd


def coverage(values, reps=3000, seed=20261108):
    """How often each interval covers the observed mean, drawing 8 clusters from N(mean, sd)."""
    rng = np.random.default_rng(seed)
    m, sd = float(values.mean()), float(values.std(ddof=1))
    hp = ht = 0
    for _ in range(reps):
        s = rng.normal(m, sd, size=len(values))
        boots = s[rng.integers(0, len(s), size=(400, len(s)))].mean(axis=1)
        lo, hi = float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))
        hp += lo <= m <= hi
        mm, ss = float(s.mean()), float(s.std(ddof=1))
        half = T975_7 * ss / math.sqrt(len(s))
        ht += (mm - half) <= m <= (mm + half)
    return {"percentile": hp / reps, "t": ht / reps, "reps": reps}


def segment_stats(seed_rows, segments, n_boot=2000, boot_seed=20261108,
                  coverage_reps=0) -> dict:
    by = _assign(seed_rows, segments)
    rng = np.random.default_rng(boot_seed)
    rows = []
    for i, (base, n) in enumerate(segments):
        arms = by[i]
        tr, sc = arms["transfer"], arms["scratch"]
        e1 = (np.mean([x["alive"] for x in tr]) - np.mean([x["alive"] for x in sc])) * 100
        e2 = float(np.mean([x["meals50"] for x in tr]) - np.mean([x["meals50"] for x in sc]))
        row = {"segment": i, "base": base, "n": len(tr),
               "E1_pp": float(e1), "E2": e2}
        if "neutral" in arms:
            row["E3_pp"] = float((np.mean([x["alive"] for x in tr])
                                  - np.mean([x["alive"] for x in arms["neutral"]])) * 100)
        rows.append(row)

    e1s = np.array([r["E1_pp"] for r in rows])
    e2s = np.array([r["E2"] for r in rows])
    e1_pct, e1_t, e1_sd = _ci(e1s, rng, n_boot)
    e2_pct, e2_t, e2_sd = _ci(e2s, rng, n_boot)
    e1_same = int((np.sign(e1s) == np.sign(e1s.mean())).sum())
    e2_same = int((np.sign(e2s) == np.sign(e2s.mean())).sum())

    out = {
        "segments": rows,
        "summary": {
            "E1_mean_pp": float(e1s.mean()), "E1_sd_pp": e1_sd,
            "E1_percentile_ci": e1_pct, "E1_t7_ci": e1_t, "E1_same_sign": e1_same,
            "E2_mean": float(e2s.mean()), "E2_sd": e2_sd,
            "E2_percentile_ci": e2_pct, "E2_t7_ci": e2_t, "E2_same_sign": e2_same,
            "n_segments": len(rows), "t975_7": T975_7,
        },
        "verdict": {
            "E1_gate_ok": bool((e1_t[0] > 0 or e1_t[1] < 0) and e1_same >= 6),
            "E2_main_ok": bool(e2_t[0] > 0 and e2_same == len(rows)),
        },
    }
    if coverage_reps:
        out["summary"]["coverage_E1"] = coverage(e1s, coverage_reps)
        out["summary"]["coverage_E2"] = coverage(e2s, coverage_reps)
    return out
