"""Trace seed 901 baseline vs cutoff=1.0 — where does the saved energy go?"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world


_PLAN[0] = True

cfg = perturbed_world("p_body", 901)


def trace(ag_class, label):
    env = ViabilityEnv(cfg)
    if ag_class == CuriosityAgent:
        ag = CuriosityAgent(cfg, plan=True)
    else:
        ag = ag_class(cfg, plan=True, sweep_cutoff=1.0)
    ag.reset()
    obs = env.reset()
    energy_at_death = 0
    death_step = HORIZON
    for _ in range(HORIZON):
        if not obs.alive:
            energy_at_death = obs.energy
            death_step = obs.step
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation

    print(f"\n{label}: steps={death_step} final_E={energy_at_death}")
    print(f"  census: {dict(ag.census)}")
    # energy consumed
    total_cost = death_step * (cfg.passive_energy_cost + cfg.move_energy_cost)
    total_gained = ag.census.get("forage", 0) * cfg.forage_energy_gain
    # forage step doesn't have move cost, but let's not overthink
    print(f"  est total_cost={total_cost} total_gained={total_gained}")


class SweepCutoffAgent(CuriosityAgent):
    def __init__(self, cfg, carry=None, plan=True, sweep_cutoff=1.0):
        super().__init__(cfg, carry=carry, plan=plan)
        self.sweep_cutoff = sweep_cutoff
        self.n_resources = len(cfg.resources)
        self.sweep_disabled = False
    def act(self, obs):
        if not self.sweep_disabled and self.n_resources > 0:
            if self.discovered / self.n_resources >= self.sweep_cutoff:
                self.sweep_disabled = True
        if self.sweep_disabled:
            self.frontier.clear()
        return super().act(obs)


trace(CuriosityAgent, "BASELINE")
trace(SweepCutoffAgent, "SWEEP_CUTOFF_1.0")
