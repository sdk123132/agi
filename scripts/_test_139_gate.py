"""docs/139: can a relative gate repair the sparse-world failure?

planmin applies min(prior, sense_lo). In sparse_short sense_lo ~1.55 vs prior
4.0 (39%), too loose; in sparse_mid ~2.1 (53%), still useful. Gate: only trust
the bound when sense_lo >= gate * prior (gate=0.5), else keep the prior.
"""
from __future__ import annotations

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
FAMILIES = ("sparse_mid", "sparse_short")
BANDS = {"A": 890_500, "B": 895_500}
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


def run(task):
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
    return steps


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "16"))
    tasks, index = [], []
    for band, base in BANDS.items():
        for kind in FAMILIES:
            for arm in ARMS:
                start = len(tasks)
                tasks += [(arm, kind, base + i) for i in range(N)]
                index.append((band, kind, arm, start))
    with Pool(workers) as pool:
        res = pool.map(run, tasks, chunksize=16)

    table = {}
    for band, kind, arm, start in index:
        steps = res[start:start + N]
        table.setdefault((kind, band), {})[arm] = steps
    for (kind, band), arms in table.items():
        print("==", kind, band)
        d = arms["dflt"]
        for arm in ARMS:
            s = arms[arm]
            print("  %-10s alive %.3f | vsD %+.3f" % (
                arm, np.mean([x >= HORIZON for x in s]),
                np.mean([x >= HORIZON for x in s]) - np.mean([x >= HORIZON for x in d])))


if __name__ == "__main__":
    main()
