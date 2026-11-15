"""docs/136 step 3 — decompose the residual gap after freezing failed.

Freezing at K = 40/120/240 left sense_short at 0.37-0.39 vs oracle 0.50/0.41.
So neither the mean bias of the fit nor its within-life movement explains the
gap. Three candidates remain, and each gets one arm on the same worlds:

  late40   prior 4.0, no estimator, switched to the TRUTH at step 40.
           -> cost of being wrong only during the first 40 steps.
  tfit     prior = TRUTH, estimator running from step 0.
           -> cost of the estimator moving away from a correct starting point.
  tfrz     prior = TRUTH, estimator running, frozen at 120 samples.
           -> cost of one settling pass from a correct start.

Reference arms (dflt / oracle_cfg / selfcal bounds / selfcal fit) are reused
from results/l2real_sense.json and results/l2real_sense_fit.json.
Per-world sensor values are stored so the estimate->survival curve can be
inspected instead of only its mean.
"""
from __future__ import annotations

import json
import os
import sys
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent          # noqa: E402
from viability_agi.environment import ViabilityEnv                   # noqa: E402
from viability_agi.perturbations import transfer_world               # noqa: E402

HORIZON = 300
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
FAMILIES = [("sense_short", 2.5), ("same_density", 4.0), ("sense_long", 6.0)]
BANDS = {"A": 920_000, "B": 925_000}
N = 400
ARMS = ("late40", "tfit", "tfrz")
OUT = os.environ.get("SENSE_OUT", "results/l2real_sense_decomp.json")


def run_episode(task):
    arm, kind, seed = task
    cfg = transfer_world(kind, seed)
    truth = float(cfg.sensor_radius)
    env = ViabilityEnv(cfg)
    if arm == "late40":
        agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    elif arm == "tfit":
        agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=truth,
                               cal_sense=True, sense_mode="fit")
    else:
        agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=truth,
                               cal_sense=True, sense_mode="fit", sense_freeze=120)
    agent.reset()
    observation = env.reset()
    steps = 0
    at40 = None
    lo, hi = float("inf"), -float("inf")
    for _ in range(HORIZON):
        if not observation.alive:
            break
        action = agent.act(observation)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        observation = result.observation
        steps += 1
        if arm == "late40" and steps >= 40:
            agent.sensor_r = truth
        if steps == 40:
            at40 = float(agent.sensor_r)
        lo = min(lo, float(agent.sensor_r))
        hi = max(hi, float(agent.sensor_r))
    return steps, float(agent.sensor_r), at40, lo, hi


def paired(a, b):
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    rng = np.random.default_rng(20261105)
    idx = rng.integers(0, len(d), size=(20000, len(d)))
    means = d[idx].mean(axis=1)
    return {"delta_alive": float((np.asarray(a) >= HORIZON).mean()
                                 - (np.asarray(b) >= HORIZON).mean()),
            "mean": float(d.mean()),
            "ci": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]}


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "16"))
    ref = json.load(open("results/l2real_sense.json", encoding="utf-8"))
    fit = json.load(open("results/l2real_sense_fit.json", encoding="utf-8"))
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "families": {}}
    tasks, index = [], []
    for band, base in BANDS.items():
        for kind, _ in FAMILIES:
            for arm in ARMS:
                start = len(tasks)
                tasks += [(arm, kind, base + i) for i in range(N)]
                index.append((band, kind, arm, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    for band, kind, arm, start in index:
        rows = res[start:start + N]
        steps = [r[0] for r in rows]
        rb = ref["families"][kind][band]
        fb = fit["families"][kind][band]["selfcal_fit"]
        out["families"].setdefault(kind, {}).setdefault(band, {}).setdefault(arm, {}).update({
            "alive": float(np.mean([s >= HORIZON for s in steps])),
            "mean_steps": float(np.mean(steps)),
            "sensor_mean": float(np.mean([r[1] for r in rows])),
            "sensor_sd": float(np.std([r[1] for r in rows])),
            "at40_mean": float(np.mean([r[2] for r in rows if r[2] is not None])),
            "lo_mean": float(np.mean([r[3] for r in rows])),
            "hi_mean": float(np.mean([r[4] for r in rows])),
            "vs_dflt": paired(steps, rb["dflt"]["steps"]),
            "vs_oracle": paired(steps, rb["oracle_cfg"]["steps"]),
            "vs_fit": paired(steps, fb["steps"]),
            "vs_bounds": paired(steps, rb["selfcal"]["steps"]),
            "steps": steps,
            "sensors": [r[1] for r in rows],
        })

    for kind, truth in FAMILIES:
        print("==", kind, "truth", truth, flush=True)
        for band in BANDS:
            rb = ref["families"][kind][band]
            print("  [%s] dflt %.3f oracle %.3f bounds %.3f fit %.3f" % (
                band, rb["dflt"]["alive"], rb["oracle_cfg"]["alive"],
                rb["selfcal"]["alive"], fit["families"][kind][band]["selfcal_fit"]["alive"]),
                flush=True)
            for arm in ARMS:
                b = out["families"][kind][band][arm]
                print("     %-7s alive %.3f sensor %.2f (at40 %.2f, lo %.2f hi %.2f) | "
                      "o %+.3f %+.1f[%+.1f,%+.1f] | d %+.3f %+.1f[%+.1f,%+.1f] | fit %+.3f"
                      % (arm, b["alive"], b["sensor_mean"], b["at40_mean"], b["lo_mean"], b["hi_mean"],
                         b["vs_oracle"]["delta_alive"], b["vs_oracle"]["mean"],
                         b["vs_oracle"]["ci"][0], b["vs_oracle"]["ci"][1],
                         b["vs_dflt"]["delta_alive"], b["vs_dflt"]["mean"],
                         b["vs_dflt"]["ci"][0], b["vs_dflt"]["ci"][1],
                         b["vs_fit"]["delta_alive"]), flush=True)

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
