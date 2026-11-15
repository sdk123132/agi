"""Test: if curiosity had oracle-level knowledge of resource positions,
could its planning survive p_body? This isolates planning vs knowledge
boundary."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world


class OmniscientAgent(CuriosityAgent):
    """Same as CuriosityAgent but pre-seeds entity memory with ALL resource
    positions at t=0. This is a TEST ONLY — violates docs/101's "legal
    observations only" rule. Used to separate planning quality from
    knowledge acquisition cost."""

    def reset(self):
        super().reset()
        # inject knowledge of every resource position
        for r in self.cfg.resources:
            self.ents[r.entity_id] = {
                "x": r.x, "y": r.y,
                "rem": r.amount if hasattr(r, "amount") else 25,
                "n": 3, "misses": 0, "cool": 0,
            }
            self.discovered = max(self.discovered, len(self.ents))


def eval_cond(agent_cls, cond, n_seeds=80):
    surv = 0
    avg_steps = 0.0
    band = range(900, 980) if cond == "p_body" else (
        range(0, 80) if cond == "clean" else range(600, 680)
    )
    for s in band:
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
        avg_steps += obs.step
    return surv / n_seeds, avg_steps / n_seeds


if __name__ == "__main__":
    _PLAN[0] = True

    for cond in ["p_body", "clean", "p_dynamics"]:
        print(f"\n=== {cond} ===")
        sr, avg = eval_cond(CuriosityAgent, cond)
        print(f"  v0.10 (knowledge from observation): surv={sr:.3f} avg_steps={avg:.1f}")
        sr, avg = eval_cond(OmniscientAgent, cond)
        print(f"  OmniscientAgent (knows all at t=0): surv={sr:.3f} avg_steps={avg:.1f}")
