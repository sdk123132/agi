"""Test: oracle's simple per-step greedy (no sweep, no chain, no plan, no calibration)
vs curiosity full stack, on p_body. Both agents observe the SAME world dynamics
(no oracle cheating on resources — both rely on their own memory)."""
import sys, math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv, Action
from viability_agi.perturbations import perturbed_world


class OracleGreedyAgent:
    """Mirrors oracle_episode() logic (scripts/floor_feasibility.py §2)
    but reads ONLY from observations (like curiosity). No frontier sweep,
    no calibration, no chain — just "net-gain positive resource? go eat it"."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.step_cost = cfg.passive_energy_cost + cfg.move_energy_cost
        self.meal = cfg.forage_energy_gain
        self.ents = {}   # eid -> {x, y, rem}
        self.t = 0

    def reset(self):
        self.ents.clear()
        self.t = 0

    def act(self, obs):
        self.t += 1
        pos, energy = obs.position, obs.energy

        # 1) forage if on top of known resource with net gain
        for e in obs.visible_resources:
            if e.entity_id not in self.ents:
                self.ents[e.entity_id] = {
                    "x": e.x if hasattr(e, "x") else pos[0],
                    "y": e.y if hasattr(e, "y") else pos[1],
                    "rem": self.meal,
                }
            m = self.ents[e.entity_id]
            d = math.hypot(pos[0] - m["x"], pos[1] - m["y"])
            if d <= self.cfg.interaction_radius:
                cap = self.cfg.max_energy - energy
                g = min(m["rem"], self.meal, cap)
                if g > 0.1:
                    return Action.forage()

        # 2) go after best net-gain known resource
        best = None
        for eid, m in self.ents.items():
            d = math.hypot(pos[0] - m["x"], pos[1] - m["y"])
            if d <= self.cfg.interaction_radius:
                continue
            steps = math.ceil(d / self.cfg.max_move_distance)
            gain = min(m["rem"], self.meal, self.cfg.max_energy - energy)
            net = gain - steps * self.step_cost
            if net > 0 and energy - steps * self.step_cost > 0.5:
                if best is None or net > best[0]:
                    best = (net, m["x"], m["y"])
        if best is not None:
            dx, dy = best[1] - pos[0], best[2] - pos[1]
            return Action.move(dx, dy)

        # 3) nothing affordable — rest
        return Action.rest()

    def learn_step(self, action, info, obs):
        # update resource remaining from forage result
        gid = info.get("foraged_entity") or info.get("entity_id")
        if gid and gid in self.ents:
            self.ents[gid]["rem"] -= float(info.get("energy_gained", 0))
        # update resource positions from new observations
        for e in obs.visible_resources:
            if e.entity_id not in self.ents:
                self.ents[e.entity_id] = {
                    "x": e.x if hasattr(e, "x") else obs.position[0],
                    "y": e.y if hasattr(e, "y") else obs.position[1],
                    "rem": self.meal,
                }


def eval_agent(agent_cls, cond, n_seeds=80):
    surv = 0
    steps_list = []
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
            if hasattr(ag, 'learn_step'):
                ag.learn_step(a, r.info, r.observation)
            obs = r.observation
        if obs.alive:
            surv += 1
        steps_list.append(obs.step)
    return surv / n_seeds, sum(steps_list) / n_seeds


if __name__ == "__main__":
    _PLAN[0] = True  # v0.10

    print("=== OracleGreedy (single-step net-gain, no sweep) ===")
    for cond in ["p_body", "clean", "p_dynamics"]:
        sr, avg = eval_agent(OracleGreedyAgent, cond)
        print(f"  {cond:20s} surv={sr:.3f} avg_steps={avg:.1f}")

    print("\n=== CuriosityAgent v0.10 (full stack) ===")
    for cond in ["p_body", "clean", "p_dynamics"]:
        sr, avg = eval_agent(CuriosityAgent, cond)
        print(f"  {cond:20s} surv={sr:.3f} avg_steps={avg:.1f}")
