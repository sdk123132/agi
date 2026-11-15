"""docs/136 — fit-mode sensing estimate, paired against docs/135's stored arms.

Runs ONLY the new arm (cal_sense + sense_mode="fit") on the same families and
the same bands as docs/135, then pairs it world-by-world with the dflt / oracle
steps that are already saved in results/l2real_sense.json. No reference arm is
re-run, so the comparison is exactly the same 400 worlds per cell.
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


def run_episode(task):
    kind, seed = task
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           cal_sense=True, sense_mode="fit")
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
    return steps, float(agent.sensor_r)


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
    workers = int(os.environ.get("RADIUS_WORKERS", "8"))
    ref = json.load(open("results/l2real_sense.json", encoding="utf-8"))
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "families": {}}
    tasks, index = [], []
    for band, base in BANDS.items():
        for kind, _ in FAMILIES:
            start = len(tasks)
            tasks += [(kind, base + i) for i in range(N)]
            index.append((band, kind, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    for band, kind, start in index:
        rows = res[start:start + N]
        steps = [r[0] for r in rows]
        rb = ref["families"][kind][band]
        blk = out["families"].setdefault(kind, {}).setdefault(band, {})
        blk["selfcal_fit"] = {
            "alive": float(np.mean([s >= HORIZON for s in steps])),
            "mean_steps": float(np.mean(steps)),
            "sensor_mean": float(np.mean([r[1] for r in rows])),
            "vs_dflt": paired(steps, rb["dflt"]["steps"]),
            "vs_oracle": paired(steps, rb["oracle_cfg"]["steps"]),
            "vs_bounds": paired(steps, rb["selfcal"]["steps"]),
            "steps": steps,
        }

    for kind, truth in FAMILIES:
        print("==", kind, "truth", truth, flush=True)
        for band in BANDS:
            b = out["families"][kind][band]["selfcal_fit"]
            rb = ref["families"][kind][band]
            print("  [%s] dflt %.3f oracle %.3f selfcal_bounds %.3f selfcal_fit %.3f (sensor %.2f, err %+.2f)"
                  " | fit-o %+.3f %+.1f[%+.1f,%+.1f] | fit-d %+.3f %+.1f[%+.1f,%+.1f] | fit-bounds %+.3f"
                  % (band, rb["dflt"]["alive"], rb["oracle_cfg"]["alive"], rb["selfcal"]["alive"],
                     b["alive"], b["sensor_mean"], b["sensor_mean"] - truth,
                     b["vs_oracle"]["delta_alive"], b["vs_oracle"]["mean"],
                     b["vs_oracle"]["ci"][0], b["vs_oracle"]["ci"][1],
                     b["vs_dflt"]["delta_alive"], b["vs_dflt"]["mean"],
                     b["vs_dflt"]["ci"][0], b["vs_dflt"]["ci"][1],
                     b["vs_bounds"]["delta_alive"]), flush=True)

    with open("results/l2real_sense_fit.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_sense_fit.json")


if __name__ == "__main__":
    main()
