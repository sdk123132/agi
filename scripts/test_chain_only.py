"""Test hypothesis: in expensive-step worlds, frontier sweep is a luxury
you cannot afford. Run curiosity on p_body with frontier disabled —
does it match oracle survival?"""
import sys, math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world


class NoFrontierAgent(CuriosityAgent):
    """Identical to CuriosityAgent but frontier sweep is disabled.
    Used only for ablation — would never pass the zero-tuning rule
    because it requires looking up the condition (docs/101)."""

    def act(self, obs):
        a = super().act(obs)
        # But we don't have access to the internal logic from here...
        return a


# Instead, monkey-patch: make frontier scoring always return 0
orig_score = CuriosityAgent.act.__code__

# Actually let's just edit directly via subclass that overrides act()
# to force front_value = 0 by clearing self.frontier after perceive

class ChainOnlyAgent(CuriosityAgent):
    """Same as CuriosityAgent but frontier sweep is disabled after t=20.
    Hack: after perceive, clear frontier set. This removes sweep target."""

    def act(self, obs):
        # Call parent perceive first (we can't easily, parent calls _perceive inside act)
        # Let's instead just set frontier to empty dict before scoring
        self.frontier.clear()
        self.obs_cells.clear()  # also clear observed cells so frontier can't re-populate
        return super().act(obs)


def eval_condition(cond, agent_cls, n_seeds=80):
    surv = 0
    steps_list = []
    for s in range(900, 980) if cond == "p_body" else range(0, 80):
        cfg = perturbed_world(cond, s)
        env = ViabilityEnv(cfg)
        ag = agent_cls(cfg)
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


if __name__ == "__main__":
    _PLAN[0] = True  # v0.10 planning on

    print("=== Baseline (v0.10, full agent) ===")
    for cond in ["p_body", "clean", "p_dynamics"]:
        sr, avg = eval_condition(cond, CuriosityAgent, 80)
        print(f"  {cond:20s} surv={sr:.3f} avg_steps={avg:.1f}")

    print("\n=== Chain-Only (frontier disabled) ===")
    for cond in ["p_body", "clean", "p_dynamics"]:
        sr, avg = eval_condition(cond, ChainOnlyAgent, 80)
        print(f"  {cond:20s} surv={sr:.3f} avg_steps={avg:.1f}")
