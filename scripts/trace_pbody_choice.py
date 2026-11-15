"""Trace why p_body curiosity stops short: per-step energy, chain first hop,
its remembered charge, and the chosen branch. Debug aid only.

Usage: .venv\\Scripts\\python.exe scripts\\trace_pbody_choice.py <seed>
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

_PLAN[0] = True


def main() -> None:
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 906
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, plan=True)
    ag.reset()
    obs = env.reset()

    for _ in range(HORIZON):
        if not obs.alive:
            break
        before = dict(ag.census)
        pos = obs.position
        chain_value, chain_first, chain_steps, chain_end = ag._harvest_chain(pos, obs.energy)
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        new_obs = r.observation
        changed = {k for k in ag.census if ag.census[k] != before.get(k, 0)}
        branch = ("chain" if "target_chain" in changed else
                  "front" if "target_frontier" in changed else
                  "flee" if "flee" in changed else
                  "forage" if "forage" in changed else
                  "rest_hold" if "rest_hold" in changed else
                  "rest" if "rest" in changed else
                  "gamble" if "gamble_entity" in changed else "?")
        eid = chain_first[2] if chain_first else None
        m = ag.ents.get(eid) if eid else None
        rem = m["rem"] if m else -1.0
        n_rem = sum(1 for mm in ag.ents.values() if mm["rem"] > 0.1
                    and eid not in ag.depleted)
        # how much charge is still remembered as available
        left = sum(mm["rem"] for mm in ag.ents.values())
        if new_obs.step <= 30 or new_obs.step % 15 == 0 or branch in ("rest_hold", "rest"):
            print(f"t={new_obs.step:3d} E={obs.energy:5.1f}->{new_obs.energy:5.1f} "
                  f"{branch:9s} chain={eid or '-':>7s} rem={rem:4.1f} "
                  f"cval={chain_value:6.1f} csteps={chain_steps:3d} "
                  f"left_mem={left:6.1f} known={len(ag.ents)} "
                  f"disc={ag.discovered}/24 cells={len(ag.obs_cells)}")
        obs = new_obs

    # how much real charge remains on the map
    left_real = sum(env.resource_remaining(r.entity_id) for r in cfg.resources)
    print(f"FINAL steps={obs.step} alive={obs.alive} gained_total="
          f"{650 - obs.energy - (600 - left_real):.1f} left_real={left_real:.1f}")


if __name__ == "__main__":
    main()
