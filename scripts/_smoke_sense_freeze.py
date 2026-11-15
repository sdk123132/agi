"""Smoke test: freeze must (a) hold one constant after K samples, (b) leave
the default (sense_freeze=0) trajectory unchanged in value."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}

for kind in ("sense_short", "sense_long"):
    for k in (0, 40):
        cfg = transfer_world(kind, 920_000)
        env = ViabilityEnv(cfg)
        agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                               cal_sense=True, sense_mode="fit", sense_freeze=k)
        agent.reset()
        obs = env.reset()
        seen = []
        for _ in range(120):
            if not obs.alive:
                break
            a = agent.act(obs)
            r = env.step(a)
            agent.learn_step(a, r.info, r.observation)
            obs = r.observation
            seen.append((obs.step, len(agent.sense_samples), round(agent.sensor_r, 3),
                         agent._sense_frozen))
        frozen_at = next((s for s, n, v, f in seen if f), None)
        last_change = max((i for i in range(1, len(seen)) if seen[i][2] != seen[i - 1][2]),
                          default=1)
        print(kind, "K=", k, "final", seen[-1][2], "frozen_at", frozen_at,
              "last_change_step", seen[last_change][0], "n_samples", seen[-1][1])
