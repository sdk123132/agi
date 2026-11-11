"""docs/832: how many bands would it take to estimate tau itself to +/-0.001?

Mean-level question only (docs/831 ruling A). Delta method on tau^2 = Var(band means) - s2/m:

    Var(tau^2) = 2 (tau^2 + sigma^2/m)^2 / (k-1)
    SE(tau)    = (tau^2 + sigma^2/m) / (tau * sqrt(2(k-1)))
    z*SE <= T  =>  k >= 1 + 2 z^2 (tau^2 + sigma^2/m)^2 / (tau^2 T^2)

A window whose point estimate is tau = 0 has no answer here: the expression divides by tau.
That is reported as not identifiable rather than as a number.
"""
from __future__ import annotations

import json
import os
from math import ceil, sqrt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "results", "causal_scm_power_pw_20261120.json")
BOOT = os.path.join(ROOT, "results", "tau_bootstrap_window_20261120.json")
OUT = os.path.join(ROOT, "results", "tau_precision_cost_20261120.json")

TOL = 0.001
ZS = (2.571, 1.96)
K_NOW = 6


def k_needed(tau: float, sigma: float, m: int, z: float, tol: float = TOL) -> int:
    num = 2 * z * z * (tau ** 2 + sigma ** 2 / m) ** 2
    den = tau ** 2 * tol ** 2
    return 1 + ceil(num / den)


def se_tau(tau: float, sigma: float, m: int, k: int) -> float:
    return (tau ** 2 + sigma ** 2 / m) / (tau * sqrt(2 * (k - 1)))


def main() -> int:
    src = json.load(open(SRC, encoding="utf-8"))
    boot = {r["window"]: r for r in json.load(open(BOOT, encoding="utf-8"))["rows"]}

    rows = []
    for w in src["windows"]:
        name, sig, tau, m = w["window"], w["sigma"], w["tau"], w["blocks_per_band"]
        b = boot.get(name, {})
        half_obs = (b["tau_ci"][1] - b["tau_ci"][0]) / 2 if b.get("tau_ci") else None
        entry = {"window": name, "sigma": sig, "tau": tau, "m": m,
                 "tau_ci_from_827": b.get("tau_ci"), "bootstrap_half_width": half_obs}
        if tau == 0.0:
            entry["k_needed"] = None
            entry["answer"] = "not_identifiable: tau=0 makes the expression divide by zero; " \
                              "no band count is quoted"
        else:
            entry["k_needed"] = {str(z): k_needed(tau, sig, m, z) for z in ZS}
            entry["se_at_6"] = {str(z): round(se_tau(tau, sig, m, K_NOW), 8) for z in ZS}
            entry["predicted_half_width_at_6"] = {str(z): round(z * se_tau(tau, sig, m, K_NOW), 6)
                                                  for z in ZS}
            if half_obs:
                entry["ratio_pred_over_observed"] = {
                    str(z): round((z * se_tau(tau, sig, m, K_NOW)) / half_obs, 3) for z in ZS}
            entry["answer"] = "k_needed for tau within +/-%.3f (mean level)" % TOL
        rows.append(entry)

    checks = [r["ratio_pred_over_observed"]["2.571"] for r in rows
              if r.get("ratio_pred_over_observed")]
    u2 = all(r["k_needed"] is None for r in rows if r["tau"] == 0.0) and \
        all(isinstance(r["k_needed"], dict) for r in rows if r["tau"] > 0)
    u3 = bool(checks) and all(0.5 <= c <= 2.0 for c in checks)

    res = {
        "registry": "docs/832",
        "level": "mean (docs/831 ruling A); new-band question is not answerable this way",
        "tolerance": TOL, "k_now": K_NOW, "z_values": list(ZS),
        "formula": "k >= 1 + 2 z^2 (tau^2 + sigma^2/m)^2 / (tau^2 T^2)",
        "rows": rows,
        "u2_all_windows_answered": bool(u2),
        "u3_delta_vs_bootstrap": bool(u3),
        "ratios": checks,
        "predicted": "W2 around 200; W4 20-30; W1/W3 not identifiable; ratio 0.7-0.9",
        "lives_used": 0,
        "verdict": "tau_precision_cost_estimated" if (u2 and u3) else
                   ("tau_precision_inconsistent" if u2 else "tau_precision_broken"),
    }
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in rows:
        if r["k_needed"] is None:
            print("  %s tau=0 -> not identifiable" % r["window"])
        else:
            print("  %s tau=%.6f sigma=%.6f | k(z=2.571)=%d k(z=1.96)=%d | half@6 %.6f (bootstrap %.6f, ratio %.2f)"
                  % (r["window"], r["tau"], r["sigma"], r["k_needed"]["2.571"], r["k_needed"]["1.96"],
                     r["predicted_half_width_at_6"]["2.571"], r["bootstrap_half_width"],
                     r["ratio_pred_over_observed"]["2.571"]))
    print("U2", u2, "| U3", u3, "| ratios", checks)
    print("verdict", res["verdict"])
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
