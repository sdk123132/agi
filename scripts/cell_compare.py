"""Compare two cells properly: paired (same blocks) or two-sample (different bands).

AL132/F202: "no pairing" does not mean "not comparable". A comparison across two
bands cannot be paired; its tool is a two-sample difference with a CI, and saying
which design was used.

AL132/F204: the first version looked its t critical up in a 7-entry table and,
when the df was missing, printed "below gate" - i.e. it reported "could not
compute" as "did not pass". p is now computed from the t distribution itself
(regularised incomplete beta, no SciPy needed), and an uncomputable p is printed
as UNDECIDED, never as a failure.

usage:
    paired      python scripts/cell_compare.py A_rows.json B_rows.json
    two-sample  python scripts/cell_compare.py A_rows.json B_rows.json --mode two-sample
options: --arm T --base M
"""
from __future__ import annotations

import argparse
import json
import math
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"


# --- t distribution without SciPy -------------------------------------------
def _betacf(a: float, b: float, x: float) -> float:
    MAXIT, EPS, FPMIN = 200, 3.0e-12, 1.0e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    if abs(d) < FPMIN:
        d = FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < EPS:
            break
    return h


def _betai(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    front = math.exp(lbeta + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1.0 - x) / b


def t_two_sided_p(t: float, df: float) -> float:
    if df <= 0:
        raise ValueError("df must be positive")
    return _betai(df / 2.0, 0.5, df / (df + t * t))


def t_crit(df: float, alpha: float = 0.05) -> float:
    """Bisection on p - alpha; no tables, so no missing entries."""
    lo, hi = 0.0, 100.0
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if t_two_sided_p(mid, df) > alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


# --- cell series ------------------------------------------------------------
def cell_series(rows, arm: str, base: str) -> dict:
    out = {}
    for blk in sorted({r["block"] for r in rows}):
        a = [r["alive"] for r in rows if r["block"] == blk and r["arm"] == arm]
        b = [r["alive"] for r in rows if r["block"] == blk and r["arm"] == base]
        if not a or not b:
            continue
        out[blk] = sum(a) / len(a) - sum(b) / len(b)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cell_a")
    ap.add_argument("cell_b")
    ap.add_argument("--arm", default="T")
    ap.add_argument("--base", default="M")
    ap.add_argument("--mode", choices=("paired", "two-sample"), default="paired")
    args = ap.parse_args()

    a = json.loads((R / args.cell_a).read_text(encoding="utf-8"))
    b = json.loads((R / args.cell_b).read_text(encoding="utf-8"))
    sa = cell_series(a["rows"], args.arm, args.base)
    sb = cell_series(b["rows"], args.arm, args.base)

    if args.mode == "paired":
        common = sorted(set(sa) & set(sb))
        if len(common) < 2:
            print("UNDECIDED: fewer than two shared blocks; paired test not available")
            return 2
        ds = [sa[k] - sb[k] for k in common]
        n = len(ds)
        mean = sum(ds) / n
        sd = st.stdev(ds)
        se = sd / math.sqrt(n)
        df = n - 1
        nonzero = sum(1 for x in ds if abs(x) > 1e-12)
    else:
        xa = [sa[k] for k in sorted(sa)]
        xb = [sb[k] for k in sorted(sb)]
        na, nb = len(xa), len(xb)
        if na < 2 or nb < 2:
            print("UNDECIDED: a cell has fewer than two blocks")
            return 2
        va, vb = st.variance(xa), st.variance(xb)
        mean = sum(xa) / na - sum(xb) / nb
        se = math.sqrt(va / na + vb / nb)
        df = (se ** 4) / ((va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1))
        nonzero = None
        common = None

    if se == 0.0:
        print("UNDECIDED: zero standard error (no spread), cannot form t")
        return 2
    t = mean / se
    p = t_two_sided_p(t, df)
    crit = t_crit(df)

    out = {"cell_a": args.cell_a, "cell_b": args.cell_b, "mode": args.mode,
           "arm": args.arm, "base": args.base,
           "n_a": len(sa), "n_b": len(sb), "n_paired": len(common) if common else None,
           "mean": mean, "se": se, "t": t, "df": df, "t_crit": crit,
           "p_two_sided": p, "nonzero_blocks": nonzero,
           "passes_005": bool(abs(t) > crit),
           "design": "paired (same blocks)" if args.mode == "paired" else "two-sample (Welch)",
           "note": "difference and its CI are the comparison; juxtaposed significances are not"}
    stamp = "_".join([Path(args.cell_a).stem, args.mode, "vs", Path(args.cell_b).stem])
    (R / f"cellcmp_{stamp}.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"{args.cell_a} - {args.cell_b}  ({args.arm}-{args.base}, {out['design']})")
    print(f"  mean {mean:+0.4f}  se {se:.4f}  t {t:+.3f} (df {df:.1f})  "
          f"crit {crit:.3f}  p {p:.4f}")
    if nonzero is not None:
        print(f"  blocks non-zero {nonzero}/{len(common)}")
    print(f"  {'PASS at 0.05' if out['passes_005'] else 'below 0.05'}"
          f"   [both numbers computed, not looked up]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
