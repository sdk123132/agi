"""Find best cutoff that doesn't hurt overall sum."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.test_cutoff_fixed import FixedSweepCutoff
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world

_PLAN[0] = True

def eval_one(agent_cls, cond, cutoff=0.9):
    band = range(900, 980) if cond == "p_body" else (
        range(0, 80) if cond == "clean" else
        range(700, 780) if cond == "p_vision" else
        range(800, 880) if cond == "p_hazard" else
        range(500, 580) if cond == "p_resource_layout" else
        range(600, 680)  # p_dynamics
    )
    surv = 0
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
    return surv / 80

conds = ["clean", "p_resource_layout", "p_dynamics", "p_vision", "p_hazard", "p_body"]
baseline = {c: eval_one(CuriosityAgent, c) for c in conds}
print("Baseline:", baseline, f"sum={sum(baseline.values()):.3f}")

for cutoff in [0.85, 0.88, 0.9, 0.92, 0.95, 0.97]:
    res = {c: eval_one(FixedSweepCutoff, c, cutoff) for c in conds}
    deltas = {c: res[c] - baseline[c] for c in conds}
    total_delta = sum(deltas.values())
    print(f"cutoff={cutoff}: sum_delta={total_delta:+.3f}  "
          f"  body={deltas['p_body']:+.3f} clean={deltas['clean']:+.3f} "
          f"dyn={deltas['p_dynamics']:+.3f} layout={deltas['p_resource_layout']:+.3f}")
