"""docs/138 diagnostic: why does mark_mode='lo' die at 50 steps in sense_short?"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}

for seed in (920_000, 920_001, 920_002):
    cfg = transfer_world("sense_short", seed)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo")
    agent.reset()
    obs = env.reset()
    print("seed", seed, "start", obs.position, "visible", len(obs.visible_resources))
    for t in range(60):
        if not obs.alive:
            print("  died at", t)
            break
        before = (round(agent.sense_lo, 2), len(agent.frontier), len(agent.obs_cells),
                  round(obs.energy, 1))
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        if t % 5 == 0 or t < 3:
            print("  t=%2d vis=%d sense_lo=%.2f frontier=%d cells=%d energy=%.1f action=%s"
                  % (t, len(obs.visible_resources), agent.sense_lo, len(agent.frontier),
                     len(agent.obs_cells), obs.energy, a.kind.value))
