"""docs/315: E1 segment-level test and small-cluster CI reading, from the stored ledger.

Input: results/segment_seed_ledger_20261108.json (1200 seed rows).
Outputs per-segment E1/E2, percentile and t(7) intervals, and a coverage simulation
comparing percentile against t for 8 clusters.

output: results/segment_stats_20261108.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
T975_7 = 2.364624


def main() -> int:
    out_path = R / "segment_stats_20261108.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    led = json.loads((R / "segment_seed_ledger_20261108.json").read_text(encoding="utf-8"))
    segs = [tuple(s) for s in led["design"]["segments"]]
    rows = led["seed_rows"]

    by = {}
    for r in rows:
        si = max(i for i, (b, n) in enumerate(segs) if b <= r["seed"] < b + n)
        by.setdefault(si, {}).setdefault(r["arm"], []).append(r)

    per = []
    for si, (base, n) in enumerate(segs):
        a = by[si]
        tr, sc = a["transfer"], a["scratch"]
        e1 = (np.mean([x["alive"] for x in tr]) - np.mean([x["alive"] for x in sc])) * 100
        e2 = float(np.mean([x["meals50"] for x in tr]) - np.mean([x["meals50"] for x in sc]))
        per.append({"segment": si, "base": base, "n": len(tr), "E1_pp": float(e1), "E2": e2})

    e1s = np.array([p["E1_pp"] for p in per])
    e2s = np.array([p["E2"] for p in per])
    rng = np.random.default_rng(20261108)

    def pct_ci(v):
        b = v[rng.integers(0, len(v), size=(2000, len(v)))].mean(axis=1)
        return [float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))]

    def t_ci(v):
        m, sd = v.mean(), v.std(ddof=1)
        half = T975_7 * sd / math.sqrt(len(v))
        return [float(m - half), float(m + half)], float(sd)

    e1_pct, e2_pct = pct_ci(e1s), pct_ci(e2s)
    e1_t, e1_sd = t_ci(e1s)
    e2_t, e2_sd = t_ci(e2s)

    # coverage simulation: 8 clusters from N(mean, sd) of the observed values
    def coverage(v, reps=3000):
        m, sd = v.mean(), v.std(ddof=1)
        hit_p = hit_t = 0
        for _ in range(reps):
            s = rng.normal(m, sd, size=len(v))
            bp = s[rng.integers(0, len(s), size=(400, len(s)))].mean(axis=1)
            lo, hi = np.quantile(bp, 0.025), np.quantile(bp, 0.975)
            hit_p += lo <= m <= hi
            mm, ss = s.mean(), s.std(ddof=1)
            half = T975_7 * ss / math.sqrt(len(s))
            hit_t += (mm - half) <= m <= (mm + half)
        return {"percentile": hit_p / reps, "t": hit_t / reps, "reps": reps}

    cov_e1, cov_e2 = coverage(e1s), coverage(e2s)

    e1_same = int((np.sign(e1s) == np.sign(e1s.mean())).sum())
    e2_same = int((np.sign(e2s) == np.sign(e2s.mean())).sum())
    e1_ok = (e1_t[0] > 0 or e1_t[1] < 0) and e1_same >= 6
    e2_ok = e2_t[0] > 0 and e2_same == len(e2s)

    out = {
        "registry": "docs/315",
        "input": "results/segment_seed_ledger_20261108.json",
        "segments": per,
        "summary": {
            "E1_mean_pp": float(e1s.mean()), "E1_sd_pp": e1_sd,
            "E1_percentile_ci": e1_pct, "E1_t7_ci": e1_t, "E1_same_sign": e1_same,
            "E2_mean": float(e2s.mean()), "E2_sd": e2_sd,
            "E2_percentile_ci": e2_pct, "E2_t7_ci": e2_t, "E2_same_sign": e2_same,
            "coverage_E1": cov_e1, "coverage_E2": cov_e2,
            "t975_7": T975_7,
        },
        "verdict": {"E1_main_endpoint": bool(e1_ok), "E2_main_endpoint": bool(e2_ok)},
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    s = out["summary"]
    print("E1 mean %.3f sd %.3f pct %s t7 %s same %d/%d" % (
        s["E1_mean_pp"], s["E1_sd_pp"], [round(x, 3) for x in s["E1_percentile_ci"]],
        [round(x, 3) for x in s["E1_t7_ci"]], s["E1_same_sign"], len(per)))
    print("E2 mean %.4f sd %.4f pct %s t7 %s same %d/%d" % (
        s["E2_mean"], s["E2_sd"], [round(x, 3) for x in s["E2_percentile_ci"]],
        [round(x, 3) for x in s["E2_t7_ci"]], s["E2_same_sign"], len(per)))
    print("coverage E1", s["coverage_E1"], "E2", s["coverage_E2"])
    print("verdict", out["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
