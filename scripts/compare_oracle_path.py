"""Compare oracle path vs omniscient curiosity chain path on one p_body seed."""
import sys, math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.floor_feasibility import oracle_episode
from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world


def trace_oracle(env: ViabilityEnv):
    result = oracle_episode(env)
    trace = result.get("trace", [])
    steps = result["steps"]
    # extract the path (list of positions)
    path = []
    for t in range(0, len(trace)):
        e, pos, act = trace[t]
        if t == 0 or act.kind.value == "move":
            path.append((t, pos, round(e, 1), act.kind.value))
    return path[:15]  # first 15 moves


def run_omniscient(cfg, seed):
    _PLAN[0] = True
    env = ViabilityEnv(cfg)
    # build omniscient agent
    from test_omniscient import OmniscientAgent
    ag = OmniscientAgent(cfg)
    ag.reset()
    obs = env.reset()
    print(f"  Omniscient: first_food_t=? known_initial={len(ag.ents)}")
    path = [(obs.step, obs.position, round(obs.energy, 1), "start")]
    for _ in range(HORIZON):
        if not obs.alive:
            print(f"  Omniscient DEAD at t={obs.step}")
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
        path.append((obs.step, obs.position, round(obs.energy, 1), a.kind.value))
        if a.kind.value == "forage":
            print(f"    FORAGE at t={obs.step} pos=({obs.position[0]:.1f},{obs.position[1]:.1f})")
    return path


def run_oracle(cfg):
    env = ViabilityEnv(cfg)
    trace = oracle_episode(env)
    return trace


def main():
    seed = 901
    cfg = perturbed_world("p_body", seed)

    print(f"\n=== Seed {seed} p_body ===")
    print(f"Resources ({len(cfg.resources)}):")
    for i, r in enumerate(cfg.resources):
        print(f"  [{i}] ({r.x:5.1f}, {r.y:5.1f})")

    # oracle path
    trace = run_oracle(cfg)
    print(f"\nORACLE survived={trace['survived']}")
    ot = trace.get("trace", [])
    if ot:
        print("  Oracle trace (every 5 steps to 100):")
        for t in range(0, min(len(ot), 101), 5):
            e, pos, act = ot[t]
            print(f"    t={t:3d} E={e:5.1f} pos=({pos[0]:4.1f},{pos[1]:4.1f}) act={act.kind.value}")

    # omniscient agent
    print(f"\nOMNISCIENT AGENT:")
    run_omniscient(cfg, seed)


if __name__ == "__main__":
    main()
