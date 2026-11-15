"""docs/141 pre-registered test: plan_gate=0.5 on a new low-density family."""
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
FAMILY = "sparse_8"
BANDS = {"A": 897_100, "B": 897_600}
N = 400
ARMS = ("dflt", "planmin", "gate", "oracle_cfg")


def build(cfg, arm):
    truth = float(cfg.sensor_radius)
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    if arm == "planmin":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True)
    if arm == "gate":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, plan_gate=0.5)
    return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=truth)


def run_episode(task):
    arm, seed = task
    cfg = transfer_world(FAMILY, seed)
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
    workers = int(os.environ.get("RADIUS_WORKERS", "16"))
    out = {"family": FAMILY, "bands": BANDS, "n": N, "families": {}}
    tasks, index = [], []
    for band, base in BANDS.items():
        for arm in ARMS:
            start = len(tasks)
            tasks += [(arm, base + i) for i in range(N)]
            index.append((band, arm, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    for band, arm, start in index:
        rows = res[start:start + N]
        steps = [r[0] for r in rows]
        lo = [r[1] for r in rows]
        blk = out["families"].setdefault(FAMILY, {}).setdefault(band, {}).setdefault(arm, {})
        blk.update({"alive": float(np.mean([s >= HORIZON for s in steps])),
                    "mean_steps": float(np.mean(steps)),
                    "sense_lo_mean": float(np.mean(lo)),
                    "sense_lo_sd": float(np.std(lo)),
                    "gate_pass": float(np.mean([x >= 2.0 for x in lo])),
                    "steps": steps})

    for band in BANDS:
        b = out["families"][FAMILY][band]
        d, p, g, o = (b[a]["steps"] for a in ARMS)
        b["gate"]["vs_dflt"] = paired(g, d)
        b["gate"]["vs_planmin"] = paired(g, p)
        b["gate"]["vs_oracle"] = paired(g, o)
        print("[%s]" % band, flush=True)
        for arm in ARMS:
            a = b[arm]
            print("  %-11s alive %.3f steps %.1f sense_lo %.2f+-%.2f" % (
                arm, a["alive"], a["mean_steps"], a["sense_lo_mean"], a["sense_lo_sd"]))
        g = b["gate"]
        print("  gate pass %.2f | vsD %+.3f %+.1f[%+.1f,%+.1f] | vsP %+.3f %+.1f[%+.1f,%+.1f] | vsO %+.3f %+.1f[%+.1f,%+.1f]"
              % (g["gate_pass"],
                 g["vs_dflt"]["delta_alive"], g["vs_dflt"]["mean"],
                 g["vs_dflt"]["ci"][0], g["vs_dflt"]["ci"][1],
                 g["vs_planmin"]["delta_alive"], g["vs_planmin"]["mean"],
                 g["vs_planmin"]["ci"][0], g["vs_planmin"]["ci"][1],
                 g["vs_oracle"]["delta_alive"], g["vs_oracle"]["mean"],
                 g["vs_oracle"]["ci"][0], g["vs_oracle"]["ci"][1]), flush=True)

    with open("results/l2real_gate_prereg.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_prereg.json")


if __name__ == "__main__":
    main()
