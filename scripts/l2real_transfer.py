"""The registered L2-real experiment (docs/122).

Stage 1  learn theta* on the SOURCE family (3 clusters, baseline cost):
  (1+1) hill climb with random restarts, budget = 400 life-evaluations,
  each evaluation = mean survival over 40 source worlds (seeds 740000+).
Stage 2  FREEZE theta* and carry it into the TARGET family same_density
  (5 clusters, same resource count and cost): paired survival, default theta
  vs frozen theta*, over 400 fresh target worlds (720000+).

Registered criteria (docs/122 §1):
  MAIN  mean(survival_transferred - survival_default), 95% CI lower > 0
  Min meaningful effect: 5 pp.  Bootstrap 20000, RNG 20261105.
Stopping (docs/122 §4): main fails -> close the parameterised-rule-family
  route; theta* not better than default on the SOURCE family -> report
  separately and close as well; no re-tuning after results.

Run on ac922:
  python3 scripts/l2real_transfer.py --workers 48 --tag _registered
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

# --- registered (docs/122 §1) ----------------------------------------------
SOURCE_BASE = 740_000
SOURCE_N = 40
TARGET_BASE = 720_000
TARGET_N = 400
BUDGET = 400            # life-evaluations for the hill climb
RESTART_AFTER = 25      # consecutive failures -> random restart
BOOTSTRAP_ITERS = 20000
BOOTSTRAP_SEED = 20261105

DOMAINS = {
    "sweep_cutoff": [round(0.5 + 0.1 * i, 1) for i in range(11)],   # 0.5..1.5
    "top_k_frontier": [4, 8, 12, 16, 24],
    "field_ratio_cap": [1.5, 3.0, 5.0, 8.0],
    "cal_prior_w": [5.0, 15.0, 30.0, 60.0],
    "forage_est": [0.3, 0.6, 0.9],
}
DEFAULT_THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
                 "field_ratio_cap": 5.0, "cal_prior_w": 30.0,
                 "forage_est": 0.6}


def survival(theta, kind, seed):
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, theta=theta)
    agent.reset()
    observation = env.reset()
    for _ in range(HORIZON):
        if not observation.alive:
            return 0
        action = agent.act(observation)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        observation = result.observation
    return 1


def eval_theta(theta, kind, seed_base, n, pool):
    futures = [pool.apply_async(survival, (theta, kind, seed_base + i))
               for i in range(n)]
    return sum(f.get() for f in futures) / n


def neighbour(theta, rng):
    new = dict(theta)
    key = rng.choice(list(DOMAINS))
    values = DOMAINS[key]
    new[key] = rng.choice(values)
    return new


def hill_climb(eval_fn, rng, budget=BUDGET, restart_after=RESTART_AFTER):
    current = dict(DEFAULT_THETA)
    current_score = eval_fn(current)
    best, best_score = dict(current), current_score
    trace = [{"step": 0, "theta": dict(current), "score": round(current_score, 5),
              "event": "start"}]
    failures = 0
    used = 1
    while used < budget:
        cand = neighbour(current, rng)
        score = eval_fn(cand)
        used += 1
        event = "reject"
        if score > current_score:
            current, current_score = cand, score
            event = "accept"
            if score > best_score:
                best, best_score = dict(cand), score
                event = "new_best"
        else:
            failures += 1
            if failures >= restart_after:
                current = {k: rng.choice(v) for k, v in DOMAINS.items()}
                current_score = eval_fn(current)
                used += 1
                failures = 0
                event = "restart"
        trace.append({"step": used, "theta": dict(current),
                      "score": round(current_score, 5), "event": event})
        if event == "accept":
            trace[-1]["score"] = round(current_score, 5)
        print(f"  eval {used:3d}/{budget}  {event:9s} "
              f"score={current_score:.4f} best={best_score:.4f}", flush=True)
    return best, best_score, trace


def bootstrap_ci(values, iters=BOOTSTRAP_ITERS, seed=BOOTSTRAP_SEED):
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
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--n-target", type=int, default=TARGET_N)
    ap.add_argument("--source-base", type=int, default=SOURCE_BASE,
                    help="registered run uses 740000; an independent-band "
                         "replication MUST use a fresh band (e.g. 750000)")
    ap.add_argument("--target-base", type=int, default=TARGET_BASE,
                    help="registered run uses 720000; replication: 760000")
    ap.add_argument("--budget", type=int, default=BUDGET,
                    help="registered value is 400; smaller values are "
                         "smoke tests only and must not enter the verdict")
    ap.add_argument("--restart-after", type=int, default=RESTART_AFTER)
    ap.add_argument("--tag", default="")
    args = ap.parse_args()

    from multiprocessing import Pool
    rng = random.Random(20261105)
    t0 = time.time()

    with Pool(args.workers) as pool:
        theta_star, source_score, trace = hill_climb(
            lambda th: eval_theta(th, "source", args.source_base, SOURCE_N, pool),
            rng, budget=args.budget, restart_after=args.restart_after)
        print(f"\ntheta* = {theta_star}  source survival = {source_score:.4f}",
              flush=True)

        target_seeds = [args.target_base + i for i in range(args.n_target)]
        futures_def = [pool.apply_async(survival, (DEFAULT_THETA, "same_density", s))
                       for s in target_seeds]
        futures_tr = [pool.apply_async(survival, (theta_star, "same_density", s))
                      for s in target_seeds]
        default_surv = [f.get() for f in futures_def]
        trans_surv = [f.get() for f in futures_tr]

    diffs = [t - d for t, d in zip(trans_surv, default_surv)]
    lo, hi = bootstrap_ci(diffs)
    mean_default = statistics.fmean(default_surv)
    mean_trans = statistics.fmean(trans_surv)
    mean_delta = statistics.fmean(diffs)
    print(f"\nMAIN  pairs={len(diffs)}  default={mean_default:.4f}  "
          f"transferred={mean_trans:.4f}  delta={mean_delta:+.5f}  "
          f"95% CI [{lo:+.5f},{hi:+.5f}]")
    main_pass = lo > 0.0
    min_effect = 0.05
    print(f"    CI lower > 0 : {main_pass}   >= {min_effect} pp effect: "
          f"{lo >= min_effect}")
    verdict = ("transfer_works" if main_pass else "no_transfer")
    print(f"VERDICT: {verdict}   elapsed {time.time()-t0:.0f}s")

    p = ROOT / "results" / f"l2real_transfer{args.tag}.json"
    p.write_text(json.dumps({
        "version": "L2-real-docs122",
        "theta_star": theta_star, "source_score": round(source_score, 5),
        "trace": trace,
        "target": {"kind": "same_density", "n": args.n_target,
                   "base_seed": args.target_base,
                 "source_base": args.source_base},
        "main": {"mean_default": round(mean_default, 5),
                 "mean_transferred": round(mean_trans, 5),
                 "delta": round(mean_delta, 6),
                 "ci95": [round(lo, 6), round(hi, 6)],
                 "pass": main_pass, "min_effect_pp": min_effect},
        "verdict": verdict,
        "elapsed_s": round(time.time() - t0, 1),
    }, indent=2))
    print(f"saved -> {p}")


if __name__ == "__main__":
    main()
