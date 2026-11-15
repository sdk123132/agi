"""smoke for docs/136: fit-mode sensing estimate vs bounds-mode."""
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

z = np.load("results/l2real_exhaustive_reg_same_density.npz")["mat"]
mine = []
for i in range(20):
    cfg = transfer_world("same_density", 720_000 + i)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, plan=True, theta=dict(THETA))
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
    mine.append(n)
print("V0 default bit-identical (20):", z[2640][:20].tolist() == mine)


def ep(kind, seed, prior, cal, mode):
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=prior,
                        cal_sense=cal, sense_mode=mode)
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
    return n, ag.sensor_r


for kind, truth in (("sense_short", 2.5), ("same_density", 4.0)):
    for label, prior, cal, mode in (("dflt", 4.0, False, "bounds"),
                                    ("oracle", None, False, "bounds"),
                                    ("selfcal-bounds", 4.0, True, "bounds"),
                                    ("selfcal-fit", 4.0, True, "fit")):
        rows = [ep(kind, 920_000 + i, prior, cal, mode) for i in range(20)]
        print("%-11s %-15s alive %.2f steps %.0f sensor_r %.2f" % (
            kind, label, np.mean([r[0] >= H for r in rows]),
            np.mean([r[0] for r in rows]), np.mean([r[1] for r in rows])))
