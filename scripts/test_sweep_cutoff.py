"""Test: curiosity wastes ~29 frontier steps on p_body (target_frontier=29).
If we CUT OFF frontier sweep once 90%+ resources are discovered, do the
gap=16-26 seeds suddenly reach horizon?"""
import sys, math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world


class SweepCutoffAgent(CuriosityAgent):
    """Inherit everything from v0.10 but kill frontier sweep once
    discovered >= threshold of total resources. No other changes — this
    isolates whether the late-life sweep is the p_body gap cause."""

    def __init__(self, cfg, carry=None, plan=True, sweep_cutoff=0.9):
        super().__init__(cfg, carry=carry, plan=plan)
        self.sweep_cutoff = sweep_cutoff
        self.n_resources = len(cfg.resources)
        self.sweep_disabled = False

    def act(self, obs):
        # Disable sweep once we've found enough
        if not self.sweep_disabled and self.n_resources > 0:
            ratio = self.discovered / self.n_resources
            if ratio >= self.sweep_cutoff:
                self.sweep_disabled = True
        if self.sweep_disabled:
            # Empty frontier so it never scores — same as v0.8 rest_hold condition
            self.frontier.clear()
        return super().act(obs)


def eval_agent(agent_cls, cond, n_seeds=80, **kwargs):
    surv = 0
    steps_list = []
    band = range(900, 980) if cond == "p_body" else (
        range(0, 80) if cond == "clean" else range(600, 680)
    )
    for s in band:
        cfg = perturbed_world(cond, s)
        env = ViabilityEnv(cfg)
        ag = agent_cls(cfg, **kwargs)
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
        steps_list.append(obs.step)
    return surv / n_seeds, sum(steps_list) / n_seeds


_PLAN[0] = True

for cutoff in [0.7, 0.8, 0.9, 0.95, 1.0]:
    sr, avg = eval_agent(SweepCutoffAgent, "p_body", sweep_cutoff=cutoff)
    print(f"  cutoff={cutoff}: p_body surv={sr:.3f} avg={avg:.1f}")

# Also check if it hurts clean/p_dynamics
print("\n=== Check collateral damage ===")
for cutoff in [0.9, 0.95, 1.0]:
    for cond in ["clean", "p_dynamics", "p_vision", "p_resource_layout"]:
        sr, avg = eval_agent(SweepCutoffAgent, cond, sweep_cutoff=cutoff)
        print(f"  cutoff={cutoff} {cond:20s} surv={sr:.3f}")
