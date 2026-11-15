"""Debug _search_best_chain at t=6 on seed 915."""
import sys, math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world


cfg = perturbed_world("p_body", 915)
_PLAN[0] = True
ag = CuriosityAgent(cfg, plan=True)
ag.reset()
env = ViabilityEnv(cfg)
obs = env.reset()

for _ in range(HORIZON):
    if not obs.alive:
        break
    if obs.step == 6:
        pos = obs.position
        energy = obs.energy
        passive = max(cfg.passive_energy_cost, 1e-9)
        horizon_left = max(0, HORIZON - ag.t)

        print(f"=== t={obs.step} E={energy:.1f} pos=({pos[0]:.1f},{pos[1]:.1f}) known={len(ag.ents)} ===")
        print(f"  passive={passive}, horizon_left={horizon_left}")
        print(f"  ents: {list(ag.ents.keys())}")

        # Single greedy
        single = ag._harvest_chain(pos, energy)
        single_life = single[2] + max(0.0, single[3]) / passive
        print(f"\n  SINGLE: steps={single[2]} end_E={single[3]:.1f} life={min(single_life, horizon_left):.1f}")

        # Enumerate all chains
        cands = []
        for eid, m in ag.ents.items():
            d = math.hypot(pos[0] - m["x"], pos[1] - m["y"])
            steps = math.ceil(d / ag.stride)
            travel = steps * ag.step_cost
            gain = min(m["rem"], ag.meal, cfg.max_energy - energy)
            net = gain * ag._trust(eid) - travel
            if net > 0 and energy - travel > 0.5:
                cands.append((net, eid, m["x"], m["y"], m["rem"]))
        cands.sort(key=lambda c: -c[0])

        print(f"\n  Multi-chain candidates (top 5):")
        for net, eid, x, y, rem in cands[:5]:
            ch = ag._harvest_chain(pos, energy, forced_first=eid)
            ch_life = ch[2] + max(0.0, ch[3]) / passive
            print(f"    first={eid} @({x:.1f},{y:.1f}) rem={rem} net={net:.1f} -> chain steps={ch[2]} end_E={ch[3]:.1f} life={min(ch_life, horizon_left):.1f}")

        # Now print what _search_best_chain actually returns
        multi = ag._search_best_chain(pos, energy)
        multi_life = multi[2] + max(0.0, multi[3]) / passive
        print(f"\n  SEARCH RESULT: first={multi[1][2] if multi[1] else None} steps={multi[2]} life={min(multi_life, horizon_left):.1f}")

        break

    a = ag.act(obs)
    r = env.step(a)
    ag.learn_step(a, r.info, r.observation)
    obs = r.observation
