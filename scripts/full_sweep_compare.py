"""Full 7-condition × 80-seed sweep: baseline vs cutoff=0.95."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.test_cutoff_fixed import FixedSweepCutoff
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from scripts.floor_feasibility import oracle_episode
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world

_PLAN[0] = True

CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
BANDS = {
    "clean": range(0, 80),
    "p_resource_layout": range(100, 180),
    "p_dynamics": range(600, 680),
    "p_vision": range(700, 780),
    "p_hazard": range(800, 880),
    "p_body": range(900, 980),
    "p_scarcity": range(50_000, 50_080),
}

def run(agent_cls, cond, cutoff=None):
    band = BANDS[cond]
    surv = 0
    steps_sum = 0
    for s in band:
        cfg = perturbed_world(cond, s)
        env = ViabilityEnv(cfg)
        if cutoff is None:
            ag = agent_cls(cfg, plan=True)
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
        steps_sum += obs.step
    return surv / len(band), steps_sum / len(band)

# oracle for reference
def run_oracle(cond):
    band = BANDS[cond]
    surv = 0
    steps_sum = 0
    for s in band:
        cfg = perturbed_world(cond, s)
        env = ViabilityEnv(cfg)
        o = oracle_episode(env)
        if o["survived"]: surv += 1
        steps_sum += o["steps"]
    return surv / len(band), steps_sum / len(band)

print(f"{'Cond':20s} {'Baseline':>9s} {'Cutoff0.95':>10s} {'Delta':>7s} {'Oracle':>9s}")
print("-" * 60)
bl_total, cf_total, oc_total = 0.0, 0.0, 0.0
for cond in CONDS:
    bl_sr, _ = run(CuriosityAgent, cond)
    cf_sr, _ = run(FixedSweepCutoff, cond, cutoff=0.95)
    oc_sr, _ = run_oracle(cond)
    bl_total += bl_sr; cf_total += cf_sr; oc_total += oc_sr
    delta = cf_sr - bl_sr
    print(f"{cond:20s} {bl_sr:>9.3f} {cf_sr:>10.3f} {delta:>+7.3f} {oc_sr:>9.3f}")

print("-" * 60)
print(f"{'TOTAL':20s} {bl_total:>9.3f} {cf_total:>10.3f} {cf_total-bl_total:>+7.3f} {oc_total:>9.3f}")
