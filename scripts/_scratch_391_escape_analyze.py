"""docs/391: device gates + block-level verdict for the stuck-escape arm.

reads  results/stuck_escape_rows_*.json
writes results/stuck_escape_<tag>.json  (refuses to overwrite)

G1 trigger   : treatment lives with >=1 escape, and total escape steps
G2 divergence: paired lives (block, seed, scale) differing in the action stream
verdict      : block-level Delta = alive(T) - alive(C), docs/391 section 4 table
"""
from __future__ import annotations

import json
import math
import os
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
T_CRIT = {2: 4.303, 3: 3.182, 5: 2.571, 8: 2.306}


def divergence(a: list, b: list) -> float:
    n = max(len(a), len(b))
    if n == 0:
        return 0.0
    diff = abs(len(a) - len(b)) + sum(1 for x, y in zip(a, b) if x != y)
    return diff / n


def binom_two_sided(k: int, n: int) -> float:
    if n == 0:
        return 1.0
    pmf = [math.comb(n, i) * 0.5 ** n for i in range(n + 1)]
    obs = pmf[k]
    return min(1.0, sum(p for p in pmf if p <= obs + 1e-12))


def tail_ge(k: int, n: int) -> float:
    """P(X >= k) for X ~ Bin(n, 1/2): the plain one-sided tail (docs/403).

    AL120/F175 caught this file reporting exactly 2x the correct p because the
    tail was fed through a helper that already doubles.
    """
    if n == 0:
        return 1.0
    return sum(math.comb(n, i) for i in range(max(0, k), n + 1)) / float(2 ** n)


def main() -> int:
    src = R / (sys.argv[1] if len(sys.argv) > 1 else "stuck_escape_rows_20261110.json")
    out_path = R / (sys.argv[2] if len(sys.argv) > 2 else "stuck_escape_20261110.json")
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    d = json.loads(src.read_text(encoding="utf-8"))
    rows = d["rows"]
    by = {(r["block"], r["seed"], r["scale"], r["arm"]): r for r in rows}
    blocks = sorted({r["block"] for r in rows})

    t_rows = [r for r in rows if r["arm"] == "T"]
    n_t = len(t_rows)
    # docs/395: count whichever mechanism this run enabled (escape 391 | sweep 394)
    mech = "deep_sweep" if any(r.get("deep_sweep", 0) for r in t_rows) else "escape"
    esc_steps = sum(r.get(mech, 0) for r in t_rows)
    n_hit = sum(1 for r in t_rows if r.get(mech, 0) > 0)
    g1 = (n_hit / n_t >= float(os.environ.get("G1_MIN", "0.5"))) and esc_steps >= 200

    pairs = []
    for (blk, seed, sc, arm), rc in by.items():
        if arm != "C":
            continue
        rt = by.get((blk, seed, sc, "T"))
        if rt is None:
            continue
        if "acts" in rc and "acts" in rt and rt.get(mech, 0) > 0:
            # docs/400: conditional on the treatment having fired at all
            pairs.append((blk, divergence(rc["acts"], rt["acts"])))
    g2 = None
    if pairs:
        divs = [x for _, x in pairs]
        g2 = {"n_pairs": len(divs), "mean_divergence": sum(divs) / len(divs),
              "pairs_any_divergence": sum(1 for x in divs if x > 0) / len(divs)}
        g2["threshold"] = float(os.environ.get("G2_MIN", "0.10"))
        g2["pass"] = g2["mean_divergence"] >= g2["threshold"]

    block_rows = []
    for blk in blocks:
        c = [r for r in rows if r["block"] == blk and r["arm"] == "C"]
        t = [r for r in rows if r["block"] == blk and r["arm"] == "T"]
        ac = sum(r["alive"] for r in c) / len(c)
        at = sum(r["alive"] for r in t) / len(t)
        block_rows.append({"block": blk, "n_per_arm": len(c), "alive_C": ac,
                           "alive_T": at, "delta": at - ac,
                           "steps_C": sum(r["steps"] for r in c) / len(c),
                           "steps_T": sum(r["steps"] for r in t) / len(t),
                           "escape_T": sum(r["escape"] for r in t)})

    ds = [b["delta"] for b in block_rows]
    n = len(ds)
    mean = sum(ds) / n
    sd = st.stdev(ds) if n > 1 else 0.0
    crit = T_CRIT.get(n - 1)
    half = crit * sd / math.sqrt(n) if crit else None
    k = sum(1 for x in ds if x > 0)
    k_neg = sum(1 for x in ds if x < 0)
    k_tie = sum(1 for x in ds if x == 0)
    n_eff = k + k_neg          # docs/400: ties are excluded from the sign test
    mde = crit * sd / math.sqrt(n) if crit else None
    mde_ref = 2.306 * 0.0618 / math.sqrt(9)

    if not g1 or (g2 is not None and not g2.get("pass")):
        verdict = "device_fail"
    elif n < 6 or half is None:
        verdict = "smoke_only_no_effect_verdict"
    elif k >= 6 and mean - half > 0:
        verdict = "significant_better"
    elif k_neg >= 6 and mean + half < 0:
        verdict = "significant_worse"
    elif 3 <= k <= 5 and mean - half > 0:
        verdict = "better"
    elif 3 <= k_neg <= 5 and mean + half < 0:
        verdict = "worse"
    elif abs(mean) < abs(mde or 0):
        verdict = "below_gate_undecidable"
    else:
        verdict = "direction_only"

    out = {"registry": "docs/391", "source": src.name, "n_lives": len(rows),
           "g1_device": {"mechanism": mech, "escape_steps": esc_steps, "lives_hit": n_hit,
                         "lives_T": n_t, "share_hit": n_hit / n_t, "pass": g1},
           "g2_divergence": g2, "blocks": block_rows,
           "delta_mean": mean, "delta_sd": sd, "ci95": [mean - half, mean + half] if half else None,
           "mde_observed": mde, "mde_registered": mde_ref,
           "blocks_positive": k, "blocks_negative": k_neg, "blocks_tie": k_tie,
           "blocks_n": n, "sign_n_eff": n_eff,
           "sign_p_one_sided": (tail_ge(k, n_eff) if n_eff else 1.0),
           "sign_p_two_sided": (min(1.0, 2.0 * min(tail_ge(k, n_eff),
                                                   tail_ge(n_eff - k, n_eff)))
                                if n_eff else 1.0),
           "verdict": verdict}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("G1 escape steps %d | hit %d/%d = %.3f -> %s"
          % (esc_steps, n_hit, n_t, n_hit / n_t, "PASS" if g1 else "FAIL"))
    if g2:
        print("G2 divergence mean %.3f (pairs %d, any>0 %.3f) -> %s"
              % (g2["mean_divergence"], g2["n_pairs"], g2["pairs_any_divergence"],
                 "PASS" if g2["pass"] else "FAIL"))
    for b in block_rows:
        print("  %s n=%d alive C %.3f T %.3f delta %+0.4f esc %d"
              % (b["block"], b["n_per_arm"], b["alive_C"], b["alive_T"], b["delta"], b["escape_T"]))
    print("delta mean %+0.4f sd %.4f ci %s mde %s k=%d+/%d-/%d0 p2=%.4f p1=%.4f"
          % (mean, sd, out["ci95"], mde, k, k_neg, k_tie,
             out["sign_p_two_sided"], out["sign_p_one_sided"]))
    print("verdict", verdict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
