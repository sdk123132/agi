"""Diagnostic for docs/136 step 2: how noisy is the online sensing estimate?

Runs a handful of lives with cal_sense + sense_mode="fit" and records, per step,
the estimate the planner would use, the number of visibility samples behind it,
and how many resources were actually visible. No new mechanism.
"""
import os
import sys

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
BAND = 920_000
N = 12

for kind, truth in FAMILIES:
    traces = []
    for i in range(N):
        cfg = transfer_world(kind, BAND + i)
        env = ViabilityEnv(cfg)
        agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                               cal_sense=True, sense_mode="fit")
        agent.reset()
        obs = env.reset()
        trace = []
        for _ in range(HORIZON):
            if not obs.alive:
                break
            before = agent.sensor_r
            action = agent.act(obs)
            res = env.step(action)
            agent.learn_step(action, res.info, res.observation)
            obs = res.observation
            if agent.sensor_r != before:
                trace.append((obs.step, len(agent.sense_samples), agent.sensor_r,
                              len(obs.visible_resources)))
        traces.append(trace)
    finals = [t[-1][2] for t in traces if t]
    # per-life SD of the online estimate once it has >= 60 samples
    sds = [float(np.std([r[2] for r in t if r[1] >= 60])) for t in traces if t]
    first60 = [next((r[0] for r in t if r[1] >= 60), None) for t in traces]
    print("==", kind, "truth", truth)
    print("   final est mean %.2f  per-life SD(>=60 samples) mean %.3f max %.3f"
          % (np.mean(finals), np.mean(sds), np.max(sds)))
    print("   step at 60 samples: median %s min %s max %s"
          % (np.median([s for s in first60 if s]), min(s for s in first60 if s),
             max(s for s in first60 if s)))
    print("   first 12 estimate changes of life 0:")
    print("  ", traces[0][:12])
