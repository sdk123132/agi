"""docs/836: one page that prices the three questions separately, plus the cheapest design.

Questions kept apart (docs/831 ruling A, docs/801):
  1. how many bands to resolve an EFFECT to delta        -> docs/815
  2. what doubling the BLOCKS per band buys              -> docs/823
  3. how many bands to estimate TAU to +/-0.001          -> docs/833
New here: the cheapest (k, m) for a target, i.e. minimal total blocks k*m.
"""
from __future__ import annotations

import json
import os
import sys
from math import ceil, sqrt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from causal_scm_power_per_window import Z, bands_for  # noqa: E402

ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "results", "causal_scm_power_pw_20261120.json")
T815 = os.path.join(ROOT, "results", "power_closeout_20261120.json")
T823 = os.path.join(ROOT, "results", "seed_exchange_20261120.json")
T833 = os.path.join(ROOT, "results", "tau_precision_cost_20261120.json")
OUT = os.path.join(ROOT, "results", "power_price_table_20261120_b.json")

DELTA = 0.004
KMAX = 500


def cheapest(sigma: float, tau: float, delta: float, z: float = Z, kmax: int = KMAX,
             m_min: int = 1) -> dict:
    """Minimal k*m. m_min=1 is the unconstrained answer; m=1 cannot estimate sigma from the
    data, so a second pass with m_min=24 is reported next to it."""
    v = (delta / z) ** 2
    best = None
    feasible = []
    for k in range(1, kmax + 1):
        denom = k * v - tau ** 2
        if denom <= 0:
            continue
        m = ceil(sigma ** 2 / denom)
        if m < m_min:
            # raising m only lowers the variance, so the m_min design is still feasible and
            # costs k*m_min; rejecting it outright would have hidden the cheaper k=2, m=24 case.
            m = m_min
        cost = k * m
        feasible.append((cost, k, m))
        if best is None or cost < best[0]:
            best = (cost, k, m)
    if best is None:
        return {"feasible": False, "note": "no k in range reaches the target"}
    ties = [k for cost, k, m in feasible if cost == best[0]]
    return {"feasible": True, "v": v, "best_blocks": best[0], "best_k": best[1], "best_m": best[2],
            "k_achieving_min": ties, "flat_in_k": len(ties) > 1}


def main() -> int:
    src = json.load(open(SRC, encoding="utf-8"))
    t815 = {r["window"]: r for r in json.load(open(T815, encoding="utf-8"))["rows"]}
    t823 = {r["window"]: r for r in json.load(open(T823, encoding="utf-8"))["rows"]}
    t833 = {r["window"]: r for r in json.load(open(T833, encoding="utf-8"))["rows"]}

    rows = []
    p1 = True
    for w in src["windows"]:
        name, sig, tau, m = w["window"], w["sigma"], w["tau"], w["blocks_per_band"]
        k815 = bands_for(DELTA, m, sig, tau)
        ref = t815[name]
        p1 &= (k815 == ref["k_for_0.004"])

        ch = cheapest(sig, tau, DELTA)
        ch24 = cheapest(sig, tau, DELTA, m_min=m)   # same rule, but sigma must be estimable
        blocks815 = (k815 * m) if isinstance(k815, int) else None
        rows.append({
            "window": name, "sigma": sig, "tau": tau, "delta": DELTA,
            "k_for_delta_at_m24": k815,
            "blocks_at_m24": blocks815,
            "cheapest": ch,
            "cheapest_with_m_at_least_%d" % m: ch24,
            "artifact_note": "m=1 wins only because the formula treats sigma as known; at m=1 the "
                             "within-band variance cannot be estimated from the data (docs/811 "
                             "measured it with 24 blocks per band)",
            "cheaper_than_815": bool(ch["feasible"] and blocks815 and ch["best_blocks"] <= blocks815),
            "new_band_guard": "z*tau = %.6f vs target %.3f -> %s"
                              % (Z * tau, DELTA, "unattainable" if Z * tau >= DELTA else "ok"),
            # docs/823 defines g as the variance ratio (tau=0 -> 2.0); docs/827 used an MDE
            # ratio instead, hence the explicit key name here (docs/834 symbol rule).
            "t823_g_variance_ratio": t823[name]["equivalent_bands_gain_g"],
            "t833_k_needed_tau": t833[name]["k_needed"],
        })

    p2 = all(r["cheaper_than_815"] for r in rows)
    p3 = all(r["cheapest"]["feasible"] and r["cheapest"]["best_blocks"] > 0 for r in rows)

    questions = [
        {"source": "docs/815", "question": "效应量精度", "level": "mean",
         "answer": "m=24 时的 k（W2=10、W4=2、W1=2、W3=3）"},
        {"source": "docs/823", "question": "块数边际价值", "level": "mean",
         "answer": "翻倍 m 的等价条带倍率 g（W1/W3=2.0；W2=1.49、W4=1.33）"},
        {"source": "docs/833", "question": "参数精度", "level": "mean",
         "answer": "把 τ 定到 ±0.001 的 k（W2=867、W4=91；W1/W3 不可定）"},
        {"source": "docs/836", "question": "最省设计", "level": "mean",
         "answer": "给定 δ 时总块数最小的 (k, m)"},
    ]

    res = {
        "registry": "docs/836", "delta": DELTA, "z": Z,
        "questions": questions, "rows": rows,
        "p1_matches_815": bool(p1), "p2_cheaper_than_815": bool(p2),
        "p3_exhaustive_feasible": bool(p3),
        "predicted": "W2 cheapest 160-200 blocks; W4 60-100; W1/W3 flat in k",
        "lives_used": 0,
        "verdict": ("power_price_table_final" if (p1 and p2 and p3)
                    else ("power_price_table_partial" if p1 else "power_price_table_broken")),
    }
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in rows:
        c = r["cheapest"]
        print("  %s tau=%.6f | k815=%s (%s blocks) | cheapest k=%s m=%s -> %s blocks | flat=%s | guard: %s"
              % (r["window"], r["tau"], r["k_for_delta_at_m24"], r["blocks_at_m24"],
                 c.get("best_k"), c.get("best_m"), c.get("best_blocks"), c.get("flat_in_k"),
                 r["new_band_guard"]))
    print("P1", p1, "| P2", p2, "| P3", p3)
    print("verdict", res["verdict"])
    print("json", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
