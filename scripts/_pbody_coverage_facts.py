"""Facts for the p_body coverage question: world constants + energy budget.

No mental arithmetic (compute-dont-guess). Prints the registered constants and
the exact move-step budget a 300-step life can afford under p_body pricing.
"""
import sys, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.perturbations import perturbed_world, SEED_BANDS

HORIZON = 300
out = {}
for cond in ("clean", "p_body", "p_vision", "p_dynamics"):
    cfg = perturbed_world(cond, SEED_BANDS[cond][0])
    supply = sum(r.energy for r in cfg.resources)
    d = dict(
        width=cfg.width, height=cfg.height,
        n_resources=len(cfg.resources), supply=supply,
        initial_energy=cfg.initial_energy, max_energy=cfg.max_energy,
        passive=cfg.passive_energy_cost, move=cfg.move_energy_cost,
        rest_gain=getattr(cfg, "rest_energy_gain", None),
        forage_gain=getattr(cfg, "forage_energy_gain", None),
        sensor_radius=getattr(cfg, "sensor_radius", None),
        interaction_radius=getattr(cfg, "interaction_radius", None),
        n_hazards=len(cfg.hazards),
        initial_position=tuple(cfg.initial_position),
    )
    total = cfg.initial_energy + supply
    passive_300 = HORIZON * cfg.passive_energy_cost
    # a life that survives 300 steps pays passive every step; moves add move cost
    d["total_energy_if_all_eaten"] = total
    d["passive_cost_300"] = passive_300
    d["move_budget_300_if_all_eaten"] = (total - passive_300) / cfg.move_energy_cost
    d["idle_floor_steps_all_eaten"] = total / cfg.passive_energy_cost
    d["cells"] = cfg.width * cfg.height
    d["resource_density"] = len(cfg.resources) / (cfg.width * cfg.height)
    out[cond] = d

print(json.dumps(out, indent=2))
(ROOT / "results" / "pbody_coverage_facts.json").write_text(json.dumps(out, indent=2))