"""docs/421 / AL130-F197: paired comparison between two CELLS of the same blocks.

A grid reports cells side by side; that is a juxtaposition, not a comparison.
This tool does the comparison the same rows already allow, for free:

    for each block b:  x_b = alive(T) - alive(M)   in cell A
                       y_b = alive(T) - alive(M)   in cell B
                       d_b = x_b - y_b
    report mean(d), SD, SE, t, df, p, and how many blocks are non-zero.

usage:
    python scripts/cell_compare.py A_rows.json B_rows.json [--arm T --base M]
"""
from __future__ import annotations

import argparse
import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
T_CRIT = {5: 2.571, 8: 2.306, 10: 2.228, 12: 2.179, 13: 2.160, 14: 2.145, 17: 2.110}


def cell_series(rows, arm: str, base: str) -> dict:
    out = {}
    for blk in sorted({r["block"] for r in rows}):
        a = [r["alive"] for r in rows if r["block"] == blk and r["arm"] == arm]
        b = [r["alive"] for r in rows if r["block"] == blk and r["arm"] == base]
        if not a or not b:
            continue
        out[blk] = sum(a) / len(a) - sum(b) / len(b)
    return out


def t_p(t: float, df: int) -> float | None:
    try:
        from scipy import stats  # noqa: F401
        return float(2.0 * stats.t.sf(abs(t), df))
    except Exception:
        return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cell_a")
    ap.add_argument("cell_b")
    ap.add_argument("--arm", default="T")
    ap.add_argument("--base", default="M")
    args = ap.parse_args()

    a = json.loads((R / args.cell_a).read_text(encoding="utf-8"))
    b = json.loads((R / args.cell_b).read_text(encoding="utf-8"))
    sa = cell_series(a["rows"], args.arm, args.base)
    sb = cell_series(b["rows"], args.arm, args.base)
    blocks = sorted(set(sa) & set(sb))
    ds = [sa[k] - sb[k] for k in blocks]
    n = len(ds)
    mean = sum(ds) / n
    sd = st.stdev(ds)
    se = sd / math.sqrt(n)
    t = mean / se if se else 0.0
    df = n - 1
    crit = T_CRIT.get(df)
    p = t_p(t, df)
    nonzero = sum(1 for x in ds if abs(x) > 1e-12)
    kp = sum(1 for x in ds if x > 0)

    out = {"cell_a": args.cell_a, "cell_b": args.cell_b,
           "arm": args.arm, "base": args.base, "n_blocks": n,
           "mean": mean, "sd": sd, "se": se, "t": t, "df": df,
           "t_crit": crit, "p_two_sided": p, "nonzero_blocks": nonzero,
           "k_positive": kp, "k_negative": sum(1 for x in ds if x < 0),
           "passes_005": (abs(t) > crit) if crit else None,
           "note": "delta per block = (T-M in A) - (T-M in B); juxtaposition is not comparison"}
    stamp = "_".join([Path(args.cell_a).stem, "vs", Path(args.cell_b).stem])
    path = R / f"cellcmp_{stamp}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"{args.cell_a} - {args.cell_b}  ({args.arm}-{args.base})")
    print(f"  mean {mean:+0.4f}  sd {sd:.4f}  se {se:.4f}  t {t:+.2f} (df {df}, "
          f"crit {crit})  p {p if p is not None else 'n/a'}")
    print(f"  blocks non-zero {nonzero}/{n}, positive {kp}")
    print(f"  {'PASS' if out['passes_005'] else 'below gate'} at 0.05")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
