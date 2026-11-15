"""Diagnose why v0.10 curiosity fails so catastrophically on p_body
where oracle survives 25/80 seeds. Run: python scripts/diagnose_pbody.py [seed]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.floor_feasibility import oracle_episode  # noqa: E402
from scripts.curiosity_exploration import CuriosityAgent, HORIZON  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402


def trace_oracle(env: ViabilityEnv):
    result = oracle_episode(env)
    print(f"  oracle survived={result['survived']} steps={result['steps']}")
    trace = result.get("trace", [])
    if not trace:
        return
    print("  oracle trace (every 10 steps to 60):")
    for t in range(0, min(len(trace), 61), 10):
        e, pos, act = trace[t]
        print(f"    t={t:3d} E={e:5.1f} pos=({pos[0]:4.1f},{pos[1]:4.1f}) act={act}")


def trace_curiosity(env: ViabilityEnv, cfg):
    ag = CuriosityAgent(cfg)
    ag.reset()
    obs = env.reset()
    print(f"  curiosity start: E={obs.energy:.1f} pos=({obs.position[0]:.1f},{obs.position[1]:.1f})")
    for step_num in range(HORIZON):
        if not obs.alive:
            print(f"  curiosity DEAD at t={obs.step}")
            return
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        if obs.step <= 30 or obs.step % 30 == 0 or not obs.alive:
            print(f"    t={obs.step:3d} kind={a.kind.value:6s} E={obs.energy:5.1f} "
                  f"pos=({obs.position[0]:4.1f},{obs.position[1]:4.1f}) "
                  f"known={len(ag.ents)} rho={ag.rho_hat():.3f}")
    print(f"  curiosity survived to horizon")


def main():
    # Phase 1: find oracle-surviving, curiosity-failing seeds
    print("=== Phase 1: identify failing seeds ===")
    failed_seeds = []
    for s in range(900, 980):
        cfg = perturbed_world("p_body", s)
        env_o = ViabilityEnv(cfg)
        oracle = oracle_episode(env_o)
        if not oracle["survived"]:
            continue
        env_c = ViabilityEnv(cfg)
        ag = CuriosityAgent(cfg)
        ag.reset()
        obs = env_c.reset()
        for _ in range(HORIZON):
            if not obs.alive:
                break
            a = ag.act(obs)
            r = env_c.step(a)
            ag.learn_step(a, r.info, r.observation)
            obs = r.observation
        if not obs.alive:
            failed_seeds.append(s)
    print(f"Oracle-surviving but curiosity-failing: {len(failed_seeds)} / 25")
    print(f"Example seeds: {failed_seeds[:5]}")

    # Phase 2: detailed trace on seed 901 (typical failure)
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else (failed_seeds[0] if failed_seeds else 901)
    print(f"\n=== Phase 2: detailed trace seed {seed} ===")
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    print(f"World: max_E={cfg.max_energy}, passive={cfg.passive_energy_cost}, "
          f"move={cfg.move_energy_cost}, step_cost={cfg.passive_energy_cost + cfg.move_energy_cost}")
    print(f"Start: pos=({obs.position[0]:.1f},{obs.position[1]:.1f}) E={obs.energy:.1f}")
    print(f"Resources ({len(cfg.resources)}):")
    for r in cfg.resources:
        print(f"  ({r.x:5.1f}, {r.y:5.1f})")

    # oracle
    env_o = ViabilityEnv(cfg)
    trace_oracle(env_o)

    # curiosity
    env_c = ViabilityEnv(cfg)
    trace_curiosity(env_c, cfg)


if __name__ == "__main__":
    main()
