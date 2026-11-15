"""docs/139 pilot: pick a low-density family where the free bound goes loose."""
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
FAMILIES = ("sparse_short", "sparse_mid")
BAND = 890_100
N = 40
ARMS = ("dflt", "planmin", "oracle_cfg")


def run(arm, kind, seed):
    cfg = transfer_world(kind, seed)
    truth = float(cfg.sensor_radius)
    env = ViabilityEnv(cfg)
    if arm == "dflt":
        agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    elif arm == "planmin":
        agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                               mark_mode="lo", plan_min_lo=True)
    else:
        agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=truth)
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
    return steps, float(agent.sense_lo), int(len(cfg.resources))


for kind in FAMILIES:
    print("==", kind)
    for arm in ARMS:
        rows = [run(arm, kind, BAND + i) for i in range(N)]
        steps = [r[0] for r in rows]
        lo = [r[1] for r in rows]
        print("  %-10s alive %.3f steps %.1f sense_lo %.2f (sd %.2f) n_res %d" % (
            arm, np.mean([s >= HORIZON for s in steps]), np.mean(steps),
            np.mean(lo), np.std(lo), rows[0][2]))
