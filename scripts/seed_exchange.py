"""docs/822: what does a larger m (blocks per band) buy, given the fitted tau/sigma?

Analytic only - reads the 811 per-window JSON, never runs the engine.
MDE(k, m) = Z * sqrt(tau^2/k + sigma^2/(k*m))   [the repo's own variance model]
"""
from __future__ import annotations

import json
import os
import sys
from math import sqrt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from causal_scm_power_per_window import Z, bands_for  # noqa: E402

ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "results", "causal_scm_power_pw_20261120.json")
OUT = os.path.join(ROOT, "results", "seed_exchange_20261120.json")

K = 6                      # bands actually run per window
TARGET = 0.004
GRID = (24, 48, 96, 192, None)   # None == m -> inf (ceiling)


def mde(k: int, m: float, sigma: float, tau: float) -> float:
    return Z * sqrt(tau ** 2 / k + sigma ** 2 / (k * m))


def main() -> int:
    src = json.load(open(SRC, encoding="utf-8"))
    stored = {(t["window"], t["target"]): t for t in src["table"]}

    rows = []
    e1 = True
    for w in src["windows"]:
        name, sig, tau, m = w["window"], w["sigma"], w["tau"], w["blocks_per_band"]
        k004 = bands_for(TARGET, m, sig, tau)
        e1 &= (k004 == stored[(name, TARGET)]["formula_k"])

        curve = {}
        for mm in GRID:
            curve["inf" if mm is None else str(mm)] = (
                0.0 if mm is None else  # placeholder, replaced below
                round(mde(K, mm, sig, tau), 9))

        var24 = tau ** 2 / K + sig ** 2 / (K * m)
        var48 = tau ** 2 / K + sig ** 2 / (K * 2 * m)
        var_inf = tau ** 2 / K
        ratio = sqrt(var48 / var24)
        ceiling_ratio = sqrt(var_inf / var24) if var_inf > 0 else 0.0
        curve["inf"] = round(Z * sqrt(var_inf), 9)

        rows.append({
            "window": name, "source": w["source"], "sigma": sig, "tau": tau,
            "blocks_per_band": m, "k": K,
            "mde_curve": curve,
            "ratio_48_over_24": round(ratio, 9),
            "equivalent_bands_gain_g": round(var24 / var48, 6),
            "ceiling_ratio_inf_over_24": round(ceiling_ratio, 6),
            "share_of_variance_seeds_could_remove": round(
                (sig ** 2 / (K * m)) / var24, 6),
            "tau_is_zero": tau == 0.0,
        })

    e2 = all(abs(r["ratio_48_over_24"] - 1 / sqrt(2)) <= 1e-9
             for r in rows if r["tau_is_zero"])
    e3 = all(r["ratio_48_over_24"] > 1 / sqrt(2) for r in rows if not r["tau_is_zero"])
    tau_rows = [r["window"] for r in rows if not r["tau_is_zero"]]

    if e1 and e2 and e3:
        verdict = "seed_value_analytic"
    elif e1 and e2:
        verdict = "seed_value_partial"
    else:
        verdict = "seed_value_broken"

    res = {
        "registry": "docs/822",
        "source_json": os.path.relpath(SRC, ROOT).replace("\\", "/"),
        "model": "MDE(k,m) = Z*sqrt(tau^2/k + sigma^2/(k*m))",
        "z": Z, "bands_k": K, "grid_m": ["24", "48", "96", "192", "inf"],
        "rows": rows,
        "e1_matches_811": bool(e1),
        "e2_tau_zero_ratio_exact": bool(e2),
        "e3_tau_positive_ratio_worse": bool(e3),
        "tau_positive_windows": tau_rows,
        "predicted": "W2 worst (largest tau & sigma), roughly 0.80-0.88; W4 0.71-0.75",
        "prediction_hits": {r["window"]: bool(
            0.80 <= r["ratio_48_over_24"] <= 0.88 if r["window"] == "W2"
            else 0.71 <= r["ratio_48_over_24"] <= 0.75) for r in rows if not r["tau_is_zero"]},
        "caveat": "τ 的区间宽 0.003027（803）；本表是模型算的，不是实测",
        "verdict": verdict,
        "lives_used": 0,
    }
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("E1 matches 811 %s | E2 tau=0 exact %s | E3 tau>0 worse %s" % (e1, e2, e3))
    for r in rows:
        c = r["mde_curve"]
        print("  %s tau=%.6f sigma=%.6f | mde24 %.6f mde48 %.6f (%.4f) | g %.4f | ceiling %.6f (%.3f) | seeds-share %.3f"
              % (r["window"], r["tau"], r["sigma"], c["24"], c["48"], r["ratio_48_over_24"],
                 r["equivalent_bands_gain_g"], c["inf"], r["ceiling_ratio_inf_over_24"],
                 r["share_of_variance_seeds_could_remove"]))
    print("verdict", verdict)
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
