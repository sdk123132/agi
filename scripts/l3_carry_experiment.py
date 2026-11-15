"""L3 experiment (docs/117): does carrying what one life learned about its own
body make the NEXT life better?

Two families of drifting worlds (docs/117 §1.1):
  p_drift : the body's cost drifts MONOTONICALLY (2.0 -> 4.0 over 8 gens)
  p_noise : the same range, unpredictable per generation

Two arms per family:
  carry : each generation starts from the previous generation's estimate
  fresh : each generation starts from a fixed neutral prior (1.0 / 1.5)

Main criterion  (p_drift) : paired per (world, generation) survival difference
  carry - fresh, 95% CI lower bound > 0
Necessary control (p_noise) : the same CI must CONTAIN 0.

The agent estimates its own body cost from the energy it actually pays and
plans with that estimate (no reading of the frozen constants).

Run locally: .venv\\Scripts\\python.exe scripts\\l3_carry_experiment.py --n-worlds 40
Run on ac922: python3 scripts/l3_carry_experiment.py --n-worlds 200 --workers 48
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
from viability_agi.perturbations import drifted_world  # noqa: E402

_PLAN[0] = True

GENERATIONS = 8
WORLD_BASE = 700_000          # fresh segment (nothing registered uses it)
BOOTSTRAP_ITERS = 20000
BOOTSTRAP_SEED = 20261105
FAMILIES = ("p_drift", "p_noise")


def life(family: str, seed: int, generation: int, carry=None):
    cfg = drifted_world(family, seed, generation)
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
    true_passive = cfg.passive_energy_cost
    true_move = cfg.move_energy_cost
    return {"alive": bool(observation.alive),
            "steps": observation.step,
            "carry": agent.export_carry(),
            "err": abs(agent.passive_est - true_passive)
                   + abs(agent.move_est - true_move)}


def run_world(task):
    """One world across all generations (the carry chain lives inside it)."""
    family, seed = task
    estimates = None
    rows = []
    for generation in range(GENERATIONS):
        fresh = life(family, seed, generation, carry=None)
        carried = life(family, seed, generation, carry=estimates)
        estimates = {"passive_est": carried["carry"]["passive_est"],
                     "move_est": carried["carry"]["move_est"]}
        rows.append({"carry": int(carried["alive"]),
                     "fresh": int(fresh["alive"]),
                     "carry_err": carried["err"],
                     "fresh_err": fresh["err"]})
    return family, seed, rows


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
    ap.add_argument("--n-worlds", type=int, default=40)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--tag", default="")
    args = ap.parse_args()

    tasks = [(family, WORLD_BASE + i) for family in FAMILIES
             for i in range(args.n_worlds)]
    t0 = time.time()
    results = []
    if args.workers > 1:
        from multiprocessing import Pool
        with Pool(args.workers) as pool:
            for k, res in enumerate(pool.imap_unordered(run_world, tasks), 1):
                results.append(res)
                if k % 50 == 0 or k == len(tasks):
                    print(f"  {k}/{len(tasks)} worlds "
                          f"{time.time()-t0:.0f}s", flush=True)
    else:
        for k, task in enumerate(tasks, 1):
            results.append(run_world(task))
            if k % 50 == 0 or k == len(tasks):
                print(f"  {k}/{len(tasks)} worlds {time.time()-t0:.0f}s",
                      flush=True)

    per_family = {}
    for family, seed, rows in results:
        per_family.setdefault(family, []).append(rows)

    out_rows = {}
    summary = {}
    for family in FAMILIES:
        rows = per_family[family]
        gen_rows = []
        pooled = []
        for generation in range(GENERATIONS):
            diffs = [r[generation]["carry"] - r[generation]["fresh"] for r in rows]
            pooled.extend(diffs)
            carry_alive = sum(r[generation]["carry"] for r in rows) / len(rows)
            fresh_alive = sum(r[generation]["fresh"] for r in rows) / len(rows)
            carry_err = sum(r[generation]["carry_err"] for r in rows) / len(rows)
            fresh_err = sum(r[generation]["fresh_err"] for r in rows) / len(rows)
            lo, hi = bootstrap_ci(diffs)
            gen_rows.append({
                "generation": generation,
                "carry_survival": round(carry_alive, 5),
                "fresh_survival": round(fresh_alive, 5),
                "delta": round(statistics.fmean(diffs), 6),
                "ci95": [round(lo, 6), round(hi, 6)],
                "carry_mean_cost_error": round(carry_err, 4),
                "fresh_mean_cost_error": round(fresh_err, 4),
            })
            print(f"{family} gen {generation}: carry={carry_alive:.4f} "
                  f"fresh={fresh_alive:.4f} delta={statistics.fmean(diffs):+.4f} "
                  f"CI[{lo:+.4f},{hi:+.4f}] "
                  f"cost_err carry={carry_err:.3f} fresh={fresh_err:.3f}",
                  flush=True)
        lo, hi = bootstrap_ci(pooled)
        mean_delta = statistics.fmean(pooled)
        summary[family] = {
            "pooled_mean_delta": round(mean_delta, 6),
            "pairs": len(pooled),
            "ci95": [round(lo, 6), round(hi, 6)],
            "pass": lo > 0.0,
            "contains_zero": lo <= 0.0 <= hi,
            "mean_carry_cost_error":
                round(statistics.fmean(r["carry_mean_cost_error"] for r in gen_rows), 4),
            "mean_fresh_cost_error":
                round(statistics.fmean(r["fresh_mean_cost_error"] for r in gen_rows), 4),
        }
        out_rows[family] = gen_rows
        print(f"\n{family}: pooled delta={mean_delta:+.5f} "
              f"CI[{lo:+.5f},{hi:+.5f}]  pass={summary[family]['pass']}  "
              f"contains0={summary[family]['contains_zero']}")
        print(f"    mean cost error: carry="
              f"{summary[family]['mean_carry_cost_error']:.3f} "
              f"fresh={summary[family]['mean_fresh_cost_error']:.3f}")

    main_ok = summary["p_drift"]["pass"]
    control_ok = summary["p_noise"]["contains_zero"]
    verdict = ("experience_compounds" if (main_ok and control_ok)
               else "main_failed" if not main_ok else "control_failed")
    print(f"\nMAIN (p_drift advantage)   : {main_ok}")
    print(f"CONTROL (p_noise has none) : {control_ok}")
    print(f"VERDICT: {verdict}")

    p = ROOT / "results" / f"l3_carry_experiment{args.tag}.json"
    p.write_text(json.dumps({
        "version": "L3-carry-docs117",
        "generations": GENERATIONS, "n_worlds": args.n_worlds,
        "world_base": WORLD_BASE, "rows": out_rows, "summary": summary,
        "verdict": verdict, "elapsed_s": round(time.time() - t0, 1),
    }, indent=2))
    print(f"saved -> {p}")


if __name__ == "__main__":
    main()
