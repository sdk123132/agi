"""Minimal test: does multi-chain search actually pick a worse chain?

Create a simple scenario: agent at (2,2) with energy=50, two clusters:
  cluster A (near): (5,3) (6,3) (7,3)  -- 3 resources, each cost 3 steps
  cluster B (far):  (15,15) (16,15)     -- 2 resources, each cost 18 steps
Net gain A = 25 - 3*3.5 = 14.5 each, 3 hops = 43.5 net, 12 steps + 3 forage = 15 steps
Net gain B = 25 - 18*3.5 = -38 each (negative!) -- oracle would never go

But what if there are resources BETWEEN clusters that look attractive one-step
but are a trap? This is exactly what's happening in p_body.
"""
import sys, math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, _PLAN
from viability_agi.environment import Action, ViabilityEnv, EnvironmentConfig
from viability_agi.perturbations import perturbed_world

# Use seed 915 — v0.10's one survivor
cfg = perturbed_world("p_body", 915)
env = ViabilityEnv(cfg)
obs = env.reset()

# Build an agent and inject omniscient knowledge so we can focus
# purely on chain selection
_PLAN[0] = True
ag = CuriosityAgent(cfg, plan=True)
ag.reset()
for r in cfg.resources:
    ag.ents[r.entity_id] = {"x": r.x, "y": r.y, "rem": 25,
                            "n": 3, "misses": 0, "cool": 0}
ag.discovered = len(cfg.resources)

print(f"Seed 915 start: pos=({obs.position[0]:.1f},{obs.position[1]:.1f}) E={obs.energy:.1f}")
print(f"Body cost: {cfg.passive_energy_cost + cfg.move_energy_cost:.1f}/step")

# Compare single greedy vs multi-chain at t=0
single = ag._harvest_chain(obs.position, obs.energy)
multi = ag._search_best_chain(obs.position, obs.energy)

print(f"\nSingle greedy chain:")
print(f"  total_net={single[0]:.1f} first={single[1]} steps={single[2]} energy_end={single[3]:.1f}")
print(f"Multi-chain search:")
print(f"  total_net={multi[0]:.1f} first={multi[1]} steps={multi[2]} energy_end={multi[3]:.1f}")

passive = max(cfg.passive_energy_cost, 1e-9)
horizon_left = 300
single_life = single[2] + max(0.0, single[3]) / passive
multi_life = multi[2] + max(0.0, multi[3]) / passive
print(f"\nProjected life (capped at horizon):")
print(f"  single:  {min(single_life, horizon_left):.1f} steps")
print(f"  multi:   {min(multi_life, horizon_left):.1f} steps")

# Now let's see all candidate chains being compared
print(f"\nAll multi-chain candidates:")
pos = obs.position
energy = obs.energy
cands = []
for eid, m in ag.ents.items():
    d = math.hypot(pos[0] - m["x"], pos[1] - m["y"])
    steps = math.ceil(d / ag.stride)
    travel = steps * ag.step_cost
    gain = min(m["rem"], ag.meal, cfg.max_energy - energy)
    net = gain - travel  # no trust discount (n=3, misses=0)
    if net > 0 and energy - travel > 0.5:
        cands.append((net, eid, m["x"], m["y"]))
cands.sort(key=lambda c: -c[0])
for net, eid, x, y in cands[:5]:
    ch = ag._harvest_chain(pos, energy, forced_first=eid)
    life = ch[2] + max(0.0, ch[3]) / passive
    print(f"  first=({x:.1f},{y:.1f}) net={net:.1f} -> chain {ch[2]} steps, end E={ch[3]:.1f}, life={life:.1f}")
