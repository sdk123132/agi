"""docs/818: split 791's "positive mean, negative median block" sentence into what can be
recomputed from the stored aggregates and what cannot.

Read only. Writes results/risk_profile_20261120.json.
"""
from __future__ import annotations

import json
import os
from math import comb

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS = {
    "791": os.path.join(ROOT, "results", "causal_scm_logistic_confirm_20261120.json"),
    "787": os.path.join(ROOT, "results", "causal_scm_logistic_20261120.json"),
}
OUT = os.path.join(ROOT, "results", "risk_profile_20261120.json")


def binom_two_sided(k: int, n: int) -> float:
    """Exact two-sided binomial p for k positives out of n at p=0.5."""
    tail = sum(comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def find_long_arrays(obj, limit: int, path="") -> list[dict]:
    """Recursively report any list of numbers at least `limit` long."""
    found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            found += find_long_arrays(v, limit, path + "/" + str(k))
    elif isinstance(obj, list):
        if len(obj) >= limit and any(isinstance(x, (int, float)) for x in obj[:5]):
            found.append({"path": path, "len": len(obj)})
        else:
            for i, v in enumerate(obj):
                found += find_long_arrays(v, limit, path + "[%d]" % i)
    return found


def main() -> int:
    a = json.load(open(RUNS["791"], encoding="utf-8"))
    g = a["gain"]
    n, k = g["blocks"], g["blocks_positive"]
    p_sign = binom_two_sided(k, n)

    c1_ok = abs(p_sign - g["sign_p"]) <= 5e-4
    lo, hi = g["ci95"]
    mid_ok = abs(g["mean"] - (lo + hi) / 2) <= 1e-6
    mde_ok = abs(g["mde"] - (hi - lo) / 2) <= 1e-6
    c2_ok = mid_ok and mde_ok

    long_arrays = {name: find_long_arrays(json.load(open(p, encoding="utf-8")), n)
                   for name, p in RUNS.items()}
    vector_present = any(long_arrays.values())

    total = g["mean"] * n
    pos_mean_lower = total / k if k else None
    frac_pos = k / n

    if c1_ok and c2_ok:
        verdict = "risk_profile_complete" if vector_present else "risk_profile_recomputes"
    else:
        verdict = "risk_profile_broken"

    res = {
        "registry": "docs/818",
        "sources": {k2: os.path.relpath(v, ROOT).replace("\\", "/") for k2, v in RUNS.items()},
        "aggregates": {"mean": g["mean"], "ci95": g["ci95"], "mde": g["mde"],
                       "blocks_positive": k, "blocks": n, "sign_p_stored": g["sign_p"],
                       "perm_p": a["perm"]["p"], "switch_rate": a["switch_rate"],
                       "accuracy_test": a["accuracy_test"]},
        "sign_p_recomputed": round(p_sign, 6),
        "c1_sign_p_matches": bool(c1_ok),
        "c2_aggregates_consistent": bool(c2_ok),
        "c2_detail": {"mean_vs_ci_mid": mid_ok, "mde_vs_halfwidth": mde_ok},
        "c3_long_arrays": long_arrays,
        "vector_present": bool(vector_present),
        "derived": {
            "fraction_blocks_positive": round(frac_pos, 4),
            "sum_of_block_diffs": round(total, 4),
            "positive_block_mean_lower_bound": round(pos_mean_lower, 5),
            "note": "下界 = mean*n/k，前提是所有负块 ≤ 0；这是推导，不是测量",
            "median_block": "unavailable: 块向量未落盘，无法复算",
        },
        "verdict": verdict,
        "lives_used": 0,
    }
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("sign p stored %.4f | recomputed %.6f | match %s" % (g["sign_p"], p_sign, c1_ok))
    print("mean %.6f ci mid %.6f | mde %.6f half %.6f | %s"
          % (g["mean"], (lo + hi) / 2, g["mde"], (hi - lo) / 2, c2_ok))
    print("long arrays >= %d blocks: %s" % (n, long_arrays))
    print("fraction positive %.4f | sum %.4f | positive-block mean >= %.5f"
          % (frac_pos, total, pos_mean_lower))
    print("verdict", verdict, "| vector_present", vector_present)
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
