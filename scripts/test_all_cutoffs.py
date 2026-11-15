"""Test sweep_cutoff values on ALL 7 conditions with EMBEDDED CuriosityAgent."""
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

def run_all(cutoff):
    results = {}
    for cond in CONDS:
        band = list(SEED_BANDS[cond])
        surv = 0
        for s in band:
            cfg = perturbed_world(cond, s)
            env = ViabilityEnv(cfg)
            ag = CuriosityAgent(cfg, plan=True, sweep_cutoff=cutoff)
            ag.reset()
            obs = env.reset()
            for _ in range(HORIZON):
                if not obs.alive: break
                a = ag.act(obs)
                r = env.step(a)
                ag.learn_step(a, r.info, r.observation)
                obs = r.observation
            if obs.alive: surv += 1
        results[cond] = surv / len(band)
    results["TOTAL"] = sum(results.values())
    return results

print(f"{'Cutoff':>7s} {'clean':>8s} {'layout':>8s} {'dyn':>8s} {'vision':>8s} {'hazard':>8s} {'body':>8s} {'scarc':>8s} {'TOTAL':>8s}")
print("-" * 70)
for cutoff in [1.0, 0.95, 0.9, 0.85, 0.8, 0.7]:
    r = run_all(cutoff)
    print(f"{cutoff:>7.2f} {r['clean']:>8.3f} {r['p_resource_layout']:>8.3f} {r['p_dynamics']:>8.3f} "
          f"{r['p_vision']:>8.3f} {r['p_hazard']:>8.3f} {r['p_body']:>8.3f} {r['p_scarcity']:>8.3f} "
          f"{r['TOTAL']:>8.3f}")
