"""Verify: default (cutoff=1.0) == v0.10 baseline, cutoff=0.95 gives +0.012."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from scripts.floor_feasibility import oracle_episode
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world, SEED_BANDS

_PLAN[0] = True
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")

def run(cond, sweep_cutoff):
    band = list(SEED_BANDS[cond])
    surv = 0
    for s in band:
        cfg = perturbed_world(cond, s)
        env = ViabilityEnv(cfg)
        ag = CuriosityAgent(cfg, plan=True, sweep_cutoff=sweep_cutoff)
        ag.reset()
        obs = env.reset()
        for _ in range(HORIZON):
            if not obs.alive: break
            a = ag.act(obs)
            r = env.step(a)
            ag.learn_step(a, r.info, r.observation)
            obs = r.observation
        if obs.alive: surv += 1
    return surv / len(band)

print("Sweep cutoff embedded in CuriosityAgent.act()")
print()
print(f"{'Cond':20s} {'cutoff=1.0':>10s} {'cutoff=0.95':>12s} {'Oracle':>9s}")
print("-" * 55)
total_b, total_c, total_o = 0.0, 0.0, 0.0
for cond in CONDS:
    bl = run(cond, 1.0)
    cf = run(cond, 0.95)
    band = list(SEED_BANDS[cond])
    oc = sum(1 for s in band if oracle_episode(ViabilityEnv(perturbed_world(cond, s)))["survived"]) / len(band)
    total_b += bl; total_c += cf; total_o += oc
    print(f"{cond:20s} {bl:>10.3f} {cf:>12.3f} {oc:>9.3f}")
print("-" * 55)
print(f"{'TOTAL':20s} {total_b:>10.3f} {total_c:>12.3f} {total_o:>9.3f}")
print()
print("Expected: cutoff=1.0 sum=3.000, cutoff=0.95 sum=3.012")
print(f"Actual:   cutoff=1.0 sum={total_b:.3f}, cutoff=0.95 sum={total_c:.3f}")
