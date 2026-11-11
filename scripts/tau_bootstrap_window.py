"""docs/826: cluster bootstrap of tau per window from the stored 576-block digest.

Bands are resampled with replacement, then blocks within each drawn band; no engine is run.

tau^2 = max(0, Var(band means) - s2_within/m), m = blocks per band
g(m->2m) = sqrt(Var(k,2m)/Var(k,m)), Var = tau^2/k + sigma^2/(k*m)
"""
from __future__ import annotations

import json
import os
import random
import statistics
from math import sqrt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "results", "causal_scm_power_pw_20261120.json")
OUT = os.path.join(ROOT, "results", "tau_bootstrap_window_20261120.json")

K = 6
REPS = 2000
SEED = 20261120
Z = 2.571


def bands_of(digest: dict) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for key, val in digest.items():
        band, _ = key.split("|")
        out.setdefault(band, []).append(val)
    return out


def point_estimate(bands: dict[str, list[float]]) -> tuple[float, float]:
    means = [statistics.fmean(v) for v in bands.values()]
    m = len(next(iter(bands.values())))
    within = statistics.fmean(variance(v) for v in bands.values())
    var_means = variance(means)
    tau2 = max(0.0, var_means - within / m)
    return sqrt(tau2), sqrt(within)


def variance(xs: list[float]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    mu = sum(xs) / n
    return sum((x - mu) ** 2 for x in xs) / (n - 1)


def quantile(xs: list[float], q: float) -> float:
    s = sorted(xs)
    i = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
    return s[i]


def main() -> int:
    src = json.load(open(SRC, encoding="utf-8"))
    stored = {w["window"]: w for w in src["windows"]}
    rng = random.Random(SEED)

    rows = []
    t1 = True
    for name, digest in src["block_digest"].items():
        bands = bands_of(digest)
        m = len(next(iter(bands.values())))
        tau_hat, sigma_hat = point_estimate(bands)
        w = stored[name]
        diff = abs(tau_hat - w["tau"])
        t1 &= diff <= 0.0015

        keys = list(bands)
        taus, sigmas, gs, ceilings, collapses = [], [], [], [], 0
        for _ in range(REPS):
            draw = [rng.choice(keys) for _ in range(K)]
            resampled = {}
            for i, b in enumerate(draw):
                vals = bands[b]
                resampled[f"{b}#{i}"] = [rng.choice(vals) for _ in range(m)]
            t_star, s_star = point_estimate(resampled)
            if t_star == 0.0:
                collapses += 1
            taus.append(t_star)
            sigmas.append(s_star)
            v24 = t_star ** 2 / K + s_star ** 2 / (K * m)
            v48 = t_star ** 2 / K + s_star ** 2 / (K * 2 * m)
            gs.append(sqrt(v48 / v24))
            ceilings.append(sqrt((t_star ** 2 / K) / v24))

        rows.append({
            "window": name, "source": w["source"], "bands": K, "blocks_per_band": m,
            "tau_stored": w["tau"], "tau_hat": round(tau_hat, 6), "tau_diff": round(diff, 6),
            "sigma_stored": w["sigma"], "sigma_hat": round(sigma_hat, 6),
            "tau_ci": [round(quantile(taus, 0.025), 6), round(quantile(taus, 0.975), 6)],
            "tau_median": round(statistics.median(taus), 6),
            "p_tau_zero": round(collapses / REPS, 4),
            "g_median": round(statistics.median(gs), 4),
            "g_ci": [round(quantile(gs, 0.025), 4), round(quantile(gs, 0.975), 4)],
            "p_g_below_1_99": round(sum(1 for g in gs if g < 1.99) / REPS, 4),
            "ceiling_median": round(statistics.median(ceilings), 4),
            "ceiling_ci": [round(quantile(ceilings, 0.025), 4), round(quantile(ceilings, 0.975), 4)],
        })

    t2 = all(r["p_tau_zero"] < 0.50 for r in rows if r["tau_stored"] > 0)
    t3 = all(r["p_g_below_1_99"] >= 0.95 for r in rows if r["tau_stored"] > 0)
    t4 = all(r["g_median"] >= 1.90 for r in rows if r["tau_stored"] == 0.0)

    if not t1:
        verdict = "tau_bootstrap_broken"
    elif t2 and t3 and t4:
        verdict = "tau_bootstrap_windowwise"
    else:
        # docs/827: T4 fails because g was defined as an MDE ratio here and as a variance
        # ratio in docs/823; the criterion is not met, so the word says so.
        verdict = "tau_bootstrap_partial"

    res = {
        "registry": "docs/826", "source_json": os.path.relpath(SRC, ROOT).replace("\\", "/"),
        "reps": REPS, "seed": SEED, "k": K,
        "estimator": "tau^2 = max(0, Var(band means) - s2_within/m)",
        "rows": rows,
        "t1_point_estimate_matches": bool(t1),
        "t2_not_hopeless": bool(t2),
        "t3_qualitative_stable": bool(t3),
        "t4_zero_tau_equivalence": bool(t4),
        "failed_windows_t3": [r["window"] for r in rows if r["tau_stored"] > 0 and r["p_g_below_1_99"] < 0.95],
        "predicted": "T1 pass; W4 p_tau_zero 5-40%; W4 T3 may fail (p_g<1.99 about 0.75-0.95)",
        "lives_used": 0,
        "verdict": verdict,
    }
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("T1 %s | T2 %s | T3 %s | T4 %s" % (t1, t2, t3, t4))
    for r in rows:
        print("  %s tau %.6f (stored %.6f) ci %s | p0 %.3f | g %.3f %s | P(g<1.99) %.3f"
              % (r["window"], r["tau_hat"], r["tau_stored"], r["tau_ci"], r["p_tau_zero"],
                 r["g_median"], r["g_ci"], r["p_g_below_1_99"]))
    print("verdict", verdict, "| failed T3:", res["failed_windows_t3"])
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
