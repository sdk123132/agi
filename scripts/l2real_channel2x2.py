"""docs/145 — 2x2 channel decomposition at truth 6.0 (marking x planning)."""
from __future__ import annotations

import json
import os
import sys
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

HORIZON = 300
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
FAMILIES = [("sparse_mid6", 6.0), ("sparse_short6", 6.0), ("sense_long", 6.0)]
BANDS = {"A": 893_100, "B": 893_600}
N = 400
ARMS = ("dflt", "mark_hi", "plan_hi", "both_hi")


def build(cfg, arm):
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              body_sensor=4.0)
    if arm == "mark_hi":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo")
    if arm == "plan_hi":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=6.0,
                              body_sensor=4.0)
    return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=6.0,
                          body_sensor=6.0)


def run_episode(task):
    arm, kind, seed = task
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = build(cfg, arm)
    agent.reset()
    obs = env.reset()
    steps = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return steps, float(agent.sense_lo)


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
        blk = out["families"].setdefault(kind, {}).setdefault(band, {}).setdefault(arm, {})
        blk.update({"alive": float(np.mean([s >= HORIZON for s in steps])),
                    "mean_steps": float(np.mean(steps)),
                    "sense_lo_mean": float(np.mean([r[1] for r in rows])),
                    "steps": steps})

    for kind, truth in FAMILIES:
        print("==", kind, "truth", truth, flush=True)
        for band in BANDS:
            b = out["families"][kind][band]
            d = b["dflt"]["steps"]
            for arm in ARMS:
                a = b[arm]
                a["vs_dflt"] = paired(a["steps"], d)
                print("  [%s] %-8s alive %.3f steps %.1f sense_lo %.2f | vsD %+.3f %+.1f[%+.1f,%+.1f]"
                      % (band, arm, a["alive"], a["mean_steps"], a["sense_lo_mean"],
                         a["vs_dflt"]["delta_alive"], a["vs_dflt"]["mean"],
                         a["vs_dflt"]["ci"][0], a["vs_dflt"]["ci"][1]), flush=True)

    with open("results/l2real_channel2x2.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_channel2x2.json")


if __name__ == "__main__":
    main()
