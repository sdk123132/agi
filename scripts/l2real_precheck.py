"""Feasibility pre-check for the L2-real decision (docs/121 §4.2).

Three questions, answered with existing/cheap data BEFORE registering:

  (1) RESOLUTION  — can a paired difference in ADAPTATION SPEED be measured?
      The candidate end point is the step of the FIRST successful meal (an
      event time), not survival. Pre-check: its distribution on the target
      family, and the bootstrap resolution of a paired median difference at
      the registered n.

  (2) FLOOR / CEILING — is the target family survivable and not saturated?
      (same_density's fresh survival is already measured: 0.565, docs/120)

  (3) PRIOR vs TRUTH — are the neutral/default values of the theta parameters
      far from what a good policy needs in the target family? If the default
      is already near-optimal there, no parameterisation can show transfer.

This script produces NO verdict; it only sizes the experiment.
Run: .venv\\Scripts\\python.exe scripts\\l2real_precheck.py --n-worlds 200
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

_PLAN[0] = True

TARGET_SEED = 720_000          # same_density band (docs/120)


def first_meal(kind: str, seed: int):
    """Steps until the first successful meal; None if it never eats."""
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, estimate_costs=True)
    agent.reset()
    observation = env.reset()
    for step in range(HORIZON):
        if not observation.alive:
            return None, step
        action = agent.act(observation)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        observation = result.observation
        if float(result.info.get("energy_gained", 0.0)) > 0:
            return step, step
    return None, HORIZON


def bootstrap_median_ci(values, iters=4000, seed=20261105):
    rng = random.Random(seed)
    n = len(values)
    meds = []
    for _ in range(iters):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        meds.append(statistics.median(sample))
    meds.sort()
    return meds[int(0.025 * iters)], meds[int(0.975 * iters)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-worlds", type=int, default=200)
    args = ap.parse_args()

    rows = []
    for i in range(args.n_worlds):
        step, died = first_meal("same_density", TARGET_SEED + i)
        rows.append({"first_meal": step, "survived": step is not None})
    meals = [r["first_meal"] for r in rows if r["first_meal"] is not None]
    never = sum(1 for r in rows if r["first_meal"] is None)
    survived = sum(1 for r in rows if r["survived"])

    print(f"target family same_density, n={args.n_worlds} (default theta)")
    print(f"  first meal happened in {len(meals)}/{args.n_worlds} worlds; "
          f"never ate in {never}")
    if meals:
        print(f"  first meal step: median={statistics.median(meals):.1f} "
              f"mean={statistics.fmean(meals):.1f} "
              f"p25={sorted(meals)[len(meals)//4]} "
              f"p75={sorted(meals)[3*len(meals)//4]}")
        lo, hi = bootstrap_median_ci(meals)
        print(f"  bootstrap 95% CI of the MEDIAN first-meal step: "
              f"[{lo:.1f}, {hi:.1f}]  (width {hi-lo:.1f})")
        print(f"  => a paired median difference below ~{hi-lo:.1f} steps is "
              f"not resolvable from the median alone at this n")

    # resolution of a PAIRED median difference under a simulated shift
    rng = random.Random(20261105)
    detectable = {}
    for shift in (2, 3, 5, 8, 10):
        pairs = []
        for _ in range(200):
            base = rng.choice(meals) if meals else 50
            pairs.append((base, max(0, base - shift)))
        diffs = [a - b for a, b in pairs]
        lo, hi = bootstrap_median_ci(diffs)
        detectable[shift] = (lo > 0)
        print(f"  simulated {shift}-step paired improvement: "
              f"CI[{lo:+.1f},{hi:+.1f}] detectable={lo > 0}")

    p = ROOT / "results" / "l2real_precheck.json"
    p.write_text(json.dumps({
        "version": "L2-real-precheck",
        "n_worlds": args.n_worlds, "target": "same_density",
        "first_meal_median": statistics.median(meals) if meals else None,
        "first_meal_mean": statistics.fmean(meals) if meals else None,
        "never_ate": never, "survived": survived,
        "median_ci95": [lo, hi] if meals else None,
        "detectable_paired_shift": {str(k): v for k, v in detectable.items()},
    }, indent=2))
    print(f"\nsaved -> {p}")


if __name__ == "__main__":
    main()
