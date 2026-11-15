"""Throwaway probe: print the physical constants of the three short families."""
import sys, os, math, json
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))
from viability_agi.perturbations import transfer_world

out = {}
for fam in ["sparse_short5", "sparse_short6", "sparse_8"]:
    cfg = transfer_world(fam, 1850000)
    d = {
        "w": cfg.width, "h": cfg.height,
        "E0": cfg.initial_energy, "Emax": cfg.max_energy,
        "I0": cfg.initial_integrity,
        "passive": cfg.passive_energy_cost, "move": cfg.move_energy_cost,
        "rest": cfg.rest_energy_gain, "forage_cap": cfg.forage_energy_gain,
        "hazard_dmg": cfg.hazard_damage,
        "interact": cfg.interaction_radius, "sensor": cfg.sensor_radius,
        "noise": cfg.sensor_noise_std, "stride": cfg.max_move_distance,
        "n_res": len(cfg.resources),
        "res_energy": [r.energy for r in cfg.resources],
        "n_haz": len(cfg.hazards),
        "start": cfg.initial_position,
    }
    d["spawn_dist"] = min(math.hypot(r.x - d["start"][0], r.y - d["start"][1]) for r in cfg.resources)
    d["step_cost_move"] = d["passive"] + d["move"]
    out[fam] = d
print(json.dumps(out, indent=1))
