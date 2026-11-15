"""v0.11 formal results — CuriosityAgent (default sweep_cutoff=0.95) vs oracle."""
import sys, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from scripts.floor_feasibility import oracle_episode
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world, SEED_BANDS

_PLAN[0] = True
CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")

rows = {}
print(f"{'Cond':20s} {'curiosity':>10s} {'oracle':>10s} {'Δvs_orcl':>9s}")
print("-" * 55)
cur_total = 0.0
orcl_total = 0.0
for cond in CONDS:
    band = list(SEED_BANDS[cond])
    cur_surv, orcl_surv = 0, 0
    for s in band:
        cfg = perturbed_world(cond, s)
        env = ViabilityEnv(cfg)
        if oracle_episode(env)["survived"]:
            orcl_surv += 1
        env2 = ViabilityEnv(cfg)
        ag = CuriosityAgent(cfg, plan=True)  # default sweep_cutoff=0.95
        ag.reset()
        obs = env2.reset()
        for _ in range(HORIZON):
            if not obs.alive: break
            a = ag.act(obs)
            r = env2.step(a)
            ag.learn_step(a, r.info, r.observation)
            obs = r.observation
        if obs.alive: cur_surv += 1
    cur_rate = cur_surv / len(band)
    orcl_rate = orcl_surv / len(band)
    cur_total += cur_rate; orcl_total += orcl_rate
    rows[cond] = {"curiosity": cur_rate, "oracle": orcl_rate,
                  "cur_surv": cur_surv, "orcl_surv": orcl_surv,
                  "n": len(band)}
    print(f"{cond:20s} {cur_rate:>10.3f} {orcl_rate:>10.3f} {cur_rate-orcl_rate:>+9.3f}")

print("-" * 55)
print(f"{'TOTAL':20s} {cur_total:>10.3f} {orcl_total:>10.3f} {cur_total-orcl_total:>+9.3f}")

# Save results as JSON for record
out = ROOT / "results" / "curiosity_v011_formal.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps({"version": "0.11", "sweep_cutoff": 0.95,
                            "conds": rows, "total_curiosity": cur_total,
                            "total_oracle": orcl_total}, indent=2))
print(f"\nSaved → {out}")
