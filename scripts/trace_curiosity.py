"""Diagnostic trace for the curiosity agent on one seed: per-step branch and
energy, plus a summary of what the model knew. Debug aid, not a registered run.

Usage: python scripts/trace_curiosity.py <condition> <seed>
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402


def main() -> None:
    cond = sys.argv[1] if len(sys.argv) > 1 else "p_resource_layout"
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 500
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg)
    ag.reset()
    obs = env.reset()
    prev_step = 0
    for _ in range(HORIZON):
        n_before = dict(ag.census)
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        # which branch fired this step
        branch = [k for k in ag.census if ag.census[k] != n_before.get(k, 0)]
        br = branch[0] if branch else "?"
        if obs.step <= 40 or obs.step % 20 == 0 or r.done:
            print(f"t={obs.step:3d} {a.kind.value:6s} {br:16s} "
                  f"E={obs.energy:5.1f} I={obs.integrity:4.1f} "
                  f"gain={float(r.info['energy_gained']):4.1f} "
                  f"pos=({obs.position[0]:4.1f},{obs.position[1]:4.1f}) "
                  f"visR={len(obs.visible_resources)} known={len(ag.ents)} "
                  f"rho={ag.rho_hat():.3f} cells={len(ag.obs_cells)}")
        if r.done:
            break
    print(f"FINAL steps={obs.step} alive={obs.alive} census={dict(ag.census)}")
    print(f"  discovered={ag.discovered}/{len(cfg.resources)} "
          f"cells_seen={ag.new_cells_seen} rho={ag.rho_hat():.4f} "
          f"sigma={ag.sigma:.2f}")
    # where are the resources, really?
    print("  true resources:", [(round(r.x, 1), round(r.y, 1)) for r in cfg.resources][:8])


if __name__ == "__main__":
    main()
