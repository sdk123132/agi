"""docs/144 pre-registered test of r_mark = min(prior, max(sense_lo, 1.5))."""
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
FAMILIES = [("sparse_mid6", 6.0), ("sparse_short6", 6.0),
            ("sparse_short", 2.5), ("sense_long", 6.0)]
BANDS = {"A": 894_100, "B": 894_600}
N = 400
ARMS = ("dflt", "planmin", "cap", "oracle_cfg")


def build(cfg, arm):
    truth = float(cfg.sensor_radius)
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    if arm == "planmin":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True)
    if arm == "cap":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, mark_cap_prior=True)
    return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=truth)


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
                    "sense_lo_sd": float(np.std([r[1] for r in rows])),
                    "steps": steps})

    for kind, truth in FAMILIES:
        print("==", kind, "truth", truth, flush=True)
        for band in BANDS:
            b = out["families"][kind][band]
            d, p, c, o = (b[a]["steps"] for a in ARMS)
            b["cap"]["vs_dflt"] = paired(c, d)
            b["cap"]["vs_planmin"] = paired(c, p)
            b["cap"]["vs_oracle"] = paired(c, o)
            print("  [%s] dflt %.3f planmin %.3f cap %.3f oracle %.3f | C-D %+.3f %+.1f[%+.1f,%+.1f] | C-P %+.3f %+.1f[%+.1f,%+.1f] | C-O %+.3f"
                  % (band, b["dflt"]["alive"], b["planmin"]["alive"], b["cap"]["alive"],
                     b["oracle_cfg"]["alive"],
                     b["cap"]["vs_dflt"]["delta_alive"], b["cap"]["vs_dflt"]["mean"],
                     b["cap"]["vs_dflt"]["ci"][0], b["cap"]["vs_dflt"]["ci"][1],
                     b["cap"]["vs_planmin"]["delta_alive"], b["cap"]["vs_planmin"]["mean"],
                     b["cap"]["vs_planmin"]["ci"][0], b["cap"]["vs_planmin"]["ci"][1],
                     b["cap"]["vs_oracle"]["delta_alive"]), flush=True)

    with open("results/l2real_markcap.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_markcap.json")


if __name__ == "__main__":
    main()
