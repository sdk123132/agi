"""Trace v0.8 (--no-plan) vs v0.10 (plan) vs oracle on one p_body seed."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.floor_feasibility import oracle_episode
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv, Action
from viability_agi.perturbations import perturbed_world


def run_one(seed: int, plan_on: bool):
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    _PLAN[0] = plan_on
    ag = CuriosityAgent(cfg, plan=plan_on)
    ag.reset()
    obs = env.reset()
    first_food_step = None
    for step_num in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        if first_food_step is None and float(r.info.get("energy_gained", 0)) > 0.1:
            first_food_step = obs.step
    energy_spent_exploring = 50.0 - obs.energy  # approximate
    print(f"  plan={plan_on}: survived={obs.alive} steps={obs.step} "
          f"first_food_t={first_food_step} known={len(ag.ents)} "
          f"census={dict(ag.census)}")


for seed in [901, 906, 911, 915, 919]:
    print(f"\n=== Seed {seed} (p_body) ===")
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    o = oracle_episode(env)
    print(f"  oracle: survived={o['survived']} steps={o['steps']}")
    run_one(seed, plan_on=False)  # v0.8
    run_one(seed, plan_on=True)   # v0.10
