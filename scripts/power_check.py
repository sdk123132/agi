"""Power check for block-level designs (docs/379).

Given the between-block SD and a target effect, report the minimum detectable effect
(MDE) at a given block count and the blocks needed to resolve a target effect. This is
the pre-data audit tool: run it BEFORE designing a grid, not after it returns null.

usage:
    python scripts/power_check.py --sd 0.0618 --target 0.05
    python scripts/power_check.py --sd 0.0618 --n 3 6 9
    python scripts/power_check.py --blocks 0.0156 0.1016 0.1406 0.0312   # from JSON deltas
"""
from __future__ import annotations

import argparse
import math
import statistics as st

# two-sided 95% t quantiles for small df (fallback: normal approximation)
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
        8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145,
        15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086}


def t975(df: int) -> float:
    if df in T975:
        return T975[df]
    if df < 40:
        return T975.get(df, 2.042)
    return 1.960 + 2.4 / df  # crude tail approximation


def mde(sd: float, n: int) -> float:
    return t975(n - 1) * sd / math.sqrt(n)


def blocks_for(sd: float, target: float, nmax: int = 200) -> int | None:
    for n in range(2, nmax + 1):
        if mde(sd, n) <= target:
            return n
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sd", type=float, help="between-block SD")
    ap.add_argument("--blocks", nargs="*", type=float, help="observed block deltas")
    ap.add_argument("--n", nargs="*", type=int, help="block counts to report")
    ap.add_argument("--target", nargs="*", type=float, help="target effects to resolve")
    args = ap.parse_args()

    sd = args.sd
    if args.blocks:
        sd = st.stdev(args.blocks)
        print(f"observed blocks n={len(args.blocks)} mean={st.mean(args.blocks):+.4f} sd={sd:.4f}")
    if sd is None:
        ap.error("need --sd or --blocks")

    if args.n:
        for n in args.n:
            print(f"n={n:2d} blocks -> MDE(95%) = {mde(sd, n):.4f}  ({t975(n-1):.3f} * {sd:.4f}/sqrt(n))")

    for target in args.target or []:
        n = blocks_for(sd, target)
        per_block = 512  # 2 arms x 32 seeds x 4 scales x 2 blocks/2... see docs
        print(f"target {target:.3f} -> need n={n} blocks"
              + (f" (~{n * per_block} lives at 512 lives per block-pair)" if n else " (not reachable <=200)"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
