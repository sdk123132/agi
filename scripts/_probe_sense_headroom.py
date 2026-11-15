"""docs/135 step 0: is there any headroom in the sensing-radius mismatch?

Before building a measurement loop for `sensor_radius`, check whether knowing
the true value is worth anything at all. Two families (2.5 / 6.0 against the
hand-written prior 4.0), two arms (prior vs truth), n=100, one band.
"""
import os
import sys

import numpy as np

sys.path.insert(0, ".")
sys.path.insert(0, "src")

from scripts.curiosity_exploration import CuriosityAgent
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

H = 300
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
BASE = int(os.environ.get("SENSE_BAND", "890000"))
N = int(os.environ.get("SENSE_N", "100"))


def ep(kind, seed, prior):
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=prior)
    ag.reset()
    ob = env.reset()
    n = 0
    for _ in range(H):
        if not ob.alive:
            break
        act = ag.act(ob)
        r = env.step(act)
        ag.learn_step(act, r.info, r.observation)
        ob = r.observation
        n += 1
    return n


for kind, truth in (("sense_short", 2.5), ("same_density", 4.0), ("sense_long", 6.0)):
    res = {}
    for arm, prior in (("dflt4.0", 4.0), ("oracle", None)):
        s = [ep(kind, BASE + i, prior) for i in range(N)]
        res[arm] = (np.mean([x >= H for x in s]), np.mean(s))
    d_alive = res["oracle"][0] - res["dflt4.0"][0]
    d_steps = res["oracle"][1] - res["dflt4.0"][1]
    print("%-12s truth %.1f | dflt alive %.3f steps %.1f | oracle alive %.3f steps %.1f | headroom %+.3f alive %+.1f steps"
          % (kind, truth, res["dflt4.0"][0], res["dflt4.0"][1],
             res["oracle"][0], res["oracle"][1], d_alive, d_steps))
