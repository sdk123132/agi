"""docs/136 step 2 — does freezing the sensing estimate recover the gap?

The fit-mode arm (docs/136 step 1) is more accurate on average but does not
reach the oracle. Diagnostic (_diag_sense_jitter.py) shows the online estimate
is not white noise: it makes rare, large downward jumps (sense_long: 5.5 -> 2.05
inside one life). Those jumps come from contamination of the visibility sample
(a remembered resource that is close but no longer shown), not from sensor noise.

This run freezes the estimate after K visibility samples and never updates again,
so the planner uses ONE constant for the rest of the life while the estimator
itself is unchanged. If the loss is the movement of the estimate, freezing should
move the arm toward the oracle. If the loss is the level (bias at freeze time),
it will not.

Arms are paired world-by-world against the stored dflt / oracle / bounds steps
from results/l2real_sense.json and against the stored fit steps.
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
KS = [int(x) for x in os.environ.get("SENSE_KS", "40,120,240").split(",")]
OUT = os.environ.get("SENSE_OUT", "results/l2real_sense_freeze.json")


def run_episode(task):
    kind, seed, k = task
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           cal_sense=True, sense_mode="fit", sense_freeze=k)
    agent.reset()
    observation = env.reset()
    steps = 0
    for _ in range(HORIZON):
        if not observation.alive:
            break
        action = agent.act(observation)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        observation = result.observation
        steps += 1
    return steps, float(agent.sensor_r), int(len(agent.sense_samples))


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
    workers = int(os.environ.get("RADIUS_WORKERS", "12"))
    ref = json.load(open("results/l2real_sense.json", encoding="utf-8"))
    fit = json.load(open("results/l2real_sense_fit.json", encoding="utf-8"))
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "freeze_at": KS, "families": {}}
    tasks, index = [], []
    for band, base in BANDS.items():
        for kind, _ in FAMILIES:
            for k in KS:
                start = len(tasks)
                tasks += [(kind, base + i, k) for i in range(N)]
                index.append((band, kind, k, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    for band, kind, k, start in index:
        rows = res[start:start + N]
        steps = [r[0] for r in rows]
        rb = ref["families"][kind][band]
        fb = fit["families"][kind][band]["selfcal_fit"]
        blk = out["families"].setdefault(kind, {}).setdefault(band, {}).setdefault(str(k), {})
        blk.update({
            "alive": float(np.mean([s >= HORIZON for s in steps])),
            "mean_steps": float(np.mean(steps)),
            "sensor_mean": float(np.mean([r[1] for r in rows])),
            "sensor_sd": float(np.std([r[1] for r in rows])),
            "samples_mean": float(np.mean([r[2] for r in rows])),
            "vs_dflt": paired(steps, rb["dflt"]["steps"]),
            "vs_oracle": paired(steps, rb["oracle_cfg"]["steps"]),
            "vs_fit": paired(steps, fb["steps"]),
            "steps": steps,
        })

    for kind, truth in FAMILIES:
        print("==", kind, "truth", truth, flush=True)
        for band in BANDS:
            rb = ref["families"][kind][band]
            fb = fit["families"][kind][band]["selfcal_fit"]
            print("  [%s] dflt %.3f oracle %.3f fit %.3f (sensor %.2f)" % (
                band, rb["dflt"]["alive"], rb["oracle_cfg"]["alive"],
                fb["alive"], fb["sensor_mean"]), flush=True)
            for k in KS:
                b = out["families"][kind][band][str(k)]
                print("     K=%-4d alive %.3f steps %.1f sensor %.2f+-%.2f n=%4.0f | "
                      "f-o %+.3f %+.1f[%+.1f,%+.1f] | f-d %+.3f %+.1f[%+.1f,%+.1f] | f-fit %+.3f"
                      % (k, b["alive"], b["mean_steps"], b["sensor_mean"], b["sensor_sd"],
                         b["samples_mean"],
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
