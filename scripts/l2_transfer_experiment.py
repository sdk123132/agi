"""L2 transfer test (docs/119): can an internal quantity learned in one world
family be carried into another?

Worlds (perturbations.transfer_world):
  source       : 3 clusters, baseline cost       (where the agent learns)
  same_density : 5 clusters, baseline cost       (density and cost stay valid)
  stale_cost   : 5 clusters, cost x1.4           (the carried cost is out of date)

Arms on the SAME target world (paired): fresh / density / full.
Every arm runs with estimate_costs=True, so the only difference is what was
carried over.

Run on ac922:
  python3 scripts/l2_transfer_experiment.py --n-worlds 200 --workers 48
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

_PLAN[0] = True

SOURCE_SEED = 710_000
TARGET_SEEDS = {"same_density": 720_000, "stale_cost": 730_000}
BOOTSTRAP_ITERS = 20000
BOOTSTRAP_SEED = 20261105
ARMS = ("fresh", "density", "full")


def life(kind: str, seed: int, carry=None):
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, estimate_costs=True, carry=carry)
    agent.reset()
    observation = env.reset()
    for _ in range(HORIZON):
        if not observation.alive:
            break
        action = agent.act(observation)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        observation = result.observation
    return {"alive": bool(observation.alive),
            "carry": agent.export_transfer()}


def pick(arm: str, carry: dict | None):
    if arm == "fresh" or carry is None:
        return None
    if arm == "density":
        return {"rho_prior_counts": carry["rho_prior_counts"]}
    return carry


def bootstrap_ci(values, iters=BOOTSTRAP_ITERS, seed=BOOTSTRAP_SEED):
    if not values:
        return (float("nan"), float("nan"))
    rng = random.Random(seed)
    n = len(values)
    means = []
    for _ in range(iters):
        total = 0.0
        for _ in range(n):
            total += values[rng.randrange(n)]
        means.append(total / n)
    means.sort()
    return means[int(0.025 * iters)], means[min(iters - 1, int(0.975 * iters))]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-worlds", type=int, default=200)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--tag", default="")
    args = ap.parse_args()

    t0 = time.time()
    # stage 1: learn in the source family
    sources = []
    for i in range(args.n_worlds):
        sources.append(life("source", SOURCE_SEED + i)["carry"])
    print(f"source lives done {time.time()-t0:.0f}s", flush=True)

    # stage 2: transfer
    results = {}
    for kind, seed_base in TARGET_SEEDS.items():
        rows = []
        for i in range(args.n_worlds):
            seed = seed_base + i
            base = life(kind, seed, carry=None)
            row = {"fresh": int(base["alive"])}
            for arm in ("density", "full"):
                row[arm] = int(life(kind, seed, carry=pick(arm, sources[i]))["alive"])
            rows.append(row)
        results[kind] = rows
        print(f"{kind} done {time.time()-t0:.0f}s", flush=True)

    summary = {}
    for kind, rows in results.items():
        summary[kind] = {}
        for arm in ("density", "full"):
            diffs = [r[arm] - r["fresh"] for r in rows]
            lo, hi = bootstrap_ci(diffs)
            summary[kind][arm] = {
                "mean_fresh": round(statistics.fmean(r["fresh"] for r in rows), 5),
                "mean_arm": round(statistics.fmean(r[arm] for r in rows), 5),
                "delta": round(statistics.fmean(diffs), 6),
                "ci95": [round(lo, 6), round(hi, 6)],
                "pass": lo > 0.0,
                "harmful": hi < 0.0,
                "contains_zero": lo <= 0.0 <= hi,
            }
            s = summary[kind][arm]
            print(f"{kind:14s} {arm:8s} fresh={s['mean_fresh']:.4f} "
                  f"arm={s['mean_arm']:.4f} delta={s['delta']:+.5f} "
                  f"CI[{lo:+.5f},{hi:+.5f}] pass={s['pass']} "
                  f"harmful={s['harmful']}")

    main_pass = (summary["same_density"]["density"]["pass"]
                 or summary["same_density"]["full"]["pass"])
    control_harmful = (summary["stale_cost"]["full"]["harmful"]
                        or summary["stale_cost"]["full"]["contains_zero"])
    verdict = ("scalar_transfer_works" if main_pass
               else "scalar_transfer_dilemma" if control_harmful
               else "inconclusive")
    print(f"\nMAIN (same_density carries help) : {main_pass}")
    print(f"CONTROL (stale cost does not help): {control_harmful}")
    print(f"VERDICT: {verdict}")

    p = ROOT / "results" / f"l2_transfer_experiment{args.tag}.json"
    p.write_text(json.dumps({
        "version": "L2-transfer-docs119",
        "n_worlds": args.n_worlds, "summary": summary, "verdict": verdict,
        "elapsed_s": round(time.time() - t0, 1),
    }, indent=2))
    print(f"saved -> {p}")


if __name__ == "__main__":
    main()
