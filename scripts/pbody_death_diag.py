"""p_body death-step distribution + energy budget for baseline vs marginal."""
from __future__ import annotations
import json, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world, SEED_BANDS  # noqa: E402

COND = "p_body"
band = list(SEED_BANDS[COND])

cfg = perturbed_world(COND, band[0])
supply = cfg.initial_energy + sum(r.energy for r in cfg.resources)
print("=== energy budget (p_body) ===")
print(f"initial={cfg.initial_energy} max={cfg.max_energy} "
      f"forage_gain={cfg.forage_energy_gain} rest_gain={cfg.rest_energy_gain}")
print(f"passive={cfg.passive_energy_cost} move={cfg.move_energy_cost} "
      f"n_res={len(cfg.resources)} supply={supply}")
print(f"idle_floor_steps=(initial+supply)/passive={supply/cfg.passive_energy_cost:.1f} "
      f"(horizon={HORIZON})")
print(f"move_steps_affordable_if_all_supply_used="
      f"{(supply - HORIZON*cfg.passive_energy_cost)/cfg.move_energy_cost:.1f}")

def run(kw):
    buckets = Counter()
    rows = []
    for s in band:
        env = ViabilityEnv(perturbed_world(COND, s))
        ag = CuriosityAgent(perturbed_world(COND, s), **kw)
        ag.reset(); obs = env.reset()
        for _ in range(HORIZON):
            if not obs.alive: break
            a = ag.act(obs); r = env.step(a)
            ag.learn_step(a, r.info, r.observation); obs = r.observation
        st = obs.step
        b = ("300_surv" if obs.alive else
             "250-299" if st >= 250 else
             "200-249" if st >= 200 else
             "100-199" if st >= 100 else "<100")
        buckets[b] += 1
        rows.append({"seed": s, "surv": obs.alive, "steps": st,
                     "final_energy": round(obs.energy, 1)})
    return buckets, rows

out = {}
for name, kw in [("baseline", dict(plan=True)),
                 ("marginal", dict(plan=True, marginal_pricing=True))]:
    b, rows = run(kw)
    out[name] = {"buckets": dict(b), "rows": rows}
    order = ["<100", "100-199", "200-249", "250-299", "300_surv"]
    print(f"\n=== {name} death-step histogram (n={len(band)}) ===")
    for k in order:
        print(f"  {k:10s} {b.get(k,0)}")

(ROOT / "results" / "pbody_death_diag.json").write_text(json.dumps(out, indent=2))
print("\nSaved -> results/pbody_death_diag.json")