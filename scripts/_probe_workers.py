"""Timing probe only: how does this laptop scale across worker counts?

No results are written and no scientific claim is made.  Seeds are taken from a probe range
(1900000+) that is recorded in the state file as consumed-by-probe, never used for an
experiment.
"""
from __future__ import annotations

import os
import sys
import time
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

PROBE_BAND = 1900000
FAMILY = "sparse_8"
JOBS = 96


def one(seed):
    cfg = transfer_world(FAMILY, seed)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True,
                           frontier_pick="nearest", pick_margin=0.20,
                           frontier_horizon_mult=1.5)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return steps


def main() -> int:
    seeds = [PROBE_BAND + i for i in range(JOBS)]
    print("lives per config:", JOBS)
    for workers in (1, 6, 12, 24):
        t0 = time.time()
        if workers == 1:
            for s in seeds:
                one(s)
        else:
            with Pool(workers) as pool:
                pool.map(one, seeds, chunksize=2)
        dt = time.time() - t0
        print("workers %2d -> %6.2f s  (%.1f lives/s)" % (workers, dt, JOBS / dt))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
