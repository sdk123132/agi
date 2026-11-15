"""docs/138 diagnostic: does the censored-interval estimator converge early and stay?"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

HORIZON = 300
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
FAMILIES = [("sense_short", 2.5), ("same_density", 4.0), ("sense_long", 6.0)]
BAND = 920_000
N = 8
CHECK = (5, 10, 20, 50, 100, 200, 299)

for kind, truth in FAMILIES:
    rows = []
    for i in range(N):
        cfg = transfer_world(kind, BAND + i)
        env = ViabilityEnv(cfg)
        agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                               cal_sense=True, sense_mode="interval")
        agent.reset()
        obs = env.reset()
        traj = {}
        for t in range(HORIZON):
            if not obs.alive:
                break
            a = agent.act(obs)
            r = env.step(a)
            agent.learn_step(a, r.info, r.observation)
            obs = r.observation
            traj[obs.step] = float(agent.sensor_r)
        rows.append(traj)
    print("==", kind, "truth", truth)
    for t in CHECK:
        vals = [tr[t] for tr in rows if t in tr]
        if vals:
            print("   t=%-3d mean %.2f sd %.2f min %.2f max %.2f (n=%d)" % (
                t, np.mean(vals), np.std(vals), min(vals), max(vals), len(vals)))
