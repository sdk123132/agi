"""Quick trace: v0.11 vs v0.10 on seed 901."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world


def run(seed, plan_on):
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    _PLAN[0] = plan_on
    ag = CuriosityAgent(cfg, plan=plan_on)
    ag.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return obs.step, obs.alive, ag.census


for seed in [901, 906, 915]:
    print(f"\n=== Seed {seed} ===")
    steps, alive, census = run(seed, True)  # v0.11 (plan=True + multichain)
    print(f"  v0.11 (plan+multichain): alive={alive} steps={steps} census={dict(census)}")
    steps, alive, census = run(seed, False)  # v0.8
    print(f"  v0.8  (no-plan): alive={alive} steps={steps} census={dict(census)}")

# Also: verify that --no-plan still matches v0.8 exactly (regression test)
print("\n=== Regression: v0.11 --no-plan == v0.8 ? ===")
v08_results = {"p_body": 0.000, "p_dynamics": 0.062, "clean": 0.950}
for cond in ["p_body", "clean"]:
    surv = 0
    band = range(900, 980) if cond == "p_body" else range(0, 80)
    for s in band:
        cfg = perturbed_world(cond, s)
        env = ViabilityEnv(cfg)
        _PLAN[0] = False
        ag = CuriosityAgent(cfg, plan=False)
        ag.reset()
        obs = env.reset()
        for _ in range(HORIZON):
            if not obs.alive:
                break
            a = ag.act(obs)
            r = env.step(a)
            ag.learn_step(a, r.info, r.observation)
            obs = r.observation
        if obs.alive:
            surv += 1
    print(f"  {cond}: no-plan surv={surv/80:.3f}  v0.8 baseline={v08_results.get(cond, '?')}")
