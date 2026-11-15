"""Energy audit on p_body seeds where the oracle survives but curiosity dies.

Separates the survival gap into:
  - extra move steps (each costs move_energy_cost=2.0 more than resting)
  - overflow loss (meal energy dropped because the tank was too full)
  - rest/forage step mix

Oracle is wrapped in a counting env so its decisions are untouched.
Run: .venv\\Scripts\\python.exe scripts\\audit_pbody_energy.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN  # noqa: E402
from scripts.floor_feasibility import oracle_episode  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import SEED_BANDS, perturbed_world  # noqa: E402

_PLAN[0] = True


class CountingEnv(ViabilityEnv):
    """Transparent counter: only observes which action kinds were stepped."""

    def __init__(self, cfg):
        super().__init__(cfg)
        self.counts = {"move": 0, "forage": 0, "rest": 0}

    def step(self, action):
        self.counts[action.kind.value] += 1
        return super().step(action)


def run_curiosity(cfg):
    env = CountingEnv(cfg)
    ag = CuriosityAgent(cfg, plan=True)
    ag.reset()
    obs = env.reset()
    gained = 0.0
    overflow = 0.0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        # meal energy that will be lost because the tank has no room
        if obs.energy + cfg.forage_energy_gain > cfg.max_energy:
            for e in obs.visible_resources:
                d = math.hypot(e.x - obs.position[0], e.y - obs.position[1])
                if d <= cfg.interaction_radius:
                    loose = min(e.remaining_energy, cfg.forage_energy_gain)
                    held = min(loose, cfg.max_energy - obs.energy)
                    overflow += max(0.0, loose - held)
                    break
        a = ag.act(obs)
        r = env.step(a)
        gained += max(0.0, float(r.info["energy_gained"]))
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return {"steps": obs.step, "alive": obs.alive, "moves": env.counts["move"],
            "forages": env.counts["forage"], "rests": env.counts["rest"],
            "gained": gained, "overflow": overflow}


def run_oracle(cfg):
    env = CountingEnv(cfg)
    out = oracle_episode(env)
    out.update({"moves": env.counts["move"], "forages": env.counts["forage"],
                "rests": env.counts["rest"]})
    return out


def main() -> None:
    cond = "p_body"
    band = list(SEED_BANDS[cond])
    rows = []
    for s in band:
        cfg = perturbed_world(cond, s)
        o = run_oracle(cfg)
        c = run_curiosity(cfg)
        if o["survived"]:
            rows.append({"seed": s, "oracle": o, "curio": c, "gap": HORIZON - c["steps"]})

    print(f"p_body oracle-surviving seeds: {len(rows)}")
    print(f"{'seed':>5} {'c_steps':>7} {'gap':>4} | {'c_move':>6} {'o_move':>6} "
          f"{'c_for':>5} {'o_for':>5} {'c_rest':>6} {'o_rest':>6} {'c_gain':>7} "
          f"{'overflow':>8}")
    for r in rows:
        c, o = r["curio"], r["oracle"]
        print(f"{r['seed']:>5} {c['steps']:>7} {r['gap']:>4} | {c['moves']:>6} "
              f"{o['moves']:>6} {c['forages']:>5} {o['forages']:>5} "
              f"{c['rests']:>6} {o['rests']:>6} {c['gained']:>7.0f} "
              f"{c['overflow']:>8.1f}")

    n = len(rows)
    print("\nmean over oracle-surviving seeds:")
    for k in ("steps", "moves", "forages", "rests", "gained", "overflow"):
        cm = sum(r["curio"].get(k, 0) for r in rows) / n
        om = sum(r["oracle"].get(k, 0) for r in rows) / n if k != "overflow" else 0
        print(f"  {k:9s} curiosity={cm:7.1f}  oracle={om:7.1f}")
    gap = sum(r["gap"] for r in rows) / n
    extra_moves = sum(r["curio"]["moves"] - r["oracle"]["moves"] for r in rows) / n
    print(f"  mean gap={gap:.1f} steps; extra move steps={extra_moves:.1f} "
          f"(= {extra_moves*2.0:.0f} energy at +2.0/move)")


if __name__ == "__main__":
    main()
