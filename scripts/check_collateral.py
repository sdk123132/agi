"""Check cutoff=0.7 collateral damage + trace survivor seeds."""
import sys, math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.test_cutoff_fixed import FixedSweepCutoff
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world

_PLAN[0] = True

def eval_agent(agent_cls, cond, n_seeds=80, cutoff=0.7):
    surv = 0
    band = range(900, 980) if cond == "p_body" else (
        range(0, 80) if cond == "clean" else range(600, 680)
    )
    for s in band:
        cfg = perturbed_world(cond, s)
        env = ViabilityEnv(cfg)
        if agent_cls == CuriosityAgent:
            ag = CuriosityAgent(cfg, plan=True)
        else:
            ag = FixedSweepCutoff(cfg, plan=True, sweep_cutoff=cutoff)
        ag.reset()
        obs = env.reset()
        for _ in range(HORIZON):
            if not obs.alive: break
            a = ag.act(obs)
            r = env.step(a)
            ag.learn_step(a, r.info, r.observation)
            obs = r.observation
        if obs.alive: surv += 1
    return surv / n_seeds

print("=== Baseline v0.10 ===")
for cond in ["p_body", "clean", "p_dynamics", "p_vision", "p_hazard", "p_resource_layout"]:
    sr = eval_agent(CuriosityAgent, cond)
    print(f"  {cond:20s} surv={sr:.3f}")

print("\n=== Cutoff=0.7 ===")
for cond in ["p_body", "clean", "p_dynamics", "p_vision", "p_hazard", "p_resource_layout"]:
    sr = eval_agent(FixedSweepCutoff, cond)
    print(f"  {cond:20s} surv={sr:.3f}")
