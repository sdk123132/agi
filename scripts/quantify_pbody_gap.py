"""Quantify: on oracle-surviving seeds, how many steps does curiosity get?
Is it "way too early" or "just barely short of horizon"? This decides whether
the fix is major (world model) or minor (a few tuning knobs)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.floor_feasibility import oracle_episode
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world

_PLAN[0] = True

print("=== p_body oracle-surviving seeds: curiosity step counts ===")
oracle_surv_steps = []
curio_steps = []
gap_list = []

for s in range(900, 980):
    cfg = perturbed_world("p_body", s)
    env_o = ViabilityEnv(cfg)
    o = oracle_episode(env_o)
    if not o["survived"]:
        continue
    # oracle survives on this seed
    oracle_surv_steps.append(s)
    env_c = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, plan=True)
    ag.reset()
    obs = env_c.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env_c.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    curio_steps.append(obs.step)
    gap = HORIZON - obs.step
    gap_list.append(gap)
    if gap <= 30 or obs.alive:
        print(f"  seed {s}: curiosity steps={obs.step} gap={gap} alive={obs.alive}")

print(f"\nOracle survived on {len(oracle_surv_steps)} seeds")
print(f"Curiosity avg steps on these: {sum(curio_steps)/len(curio_steps):.1f}")
print(f"Gap to horizon: avg={sum(gap_list)/len(gap_list):.1f} "
      f"min={min(gap_list)} max={max(gap_list)}")

# Count: how many curiosity survive within X steps of horizon?
for threshold in [0, 10, 30, 50]:
    count = sum(1 for g in gap_list if g <= threshold)
    print(f"  curiosity within {threshold} steps of horizon: {count}/{len(gap_list)}")

# Compare to oracle step counts
print(f"\nOracle avg steps on oracle-surviving seeds: {sum(o['steps'])/len(oracle_surv_steps):.1f}")
