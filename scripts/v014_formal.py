"""v0.14 formal results — marginal_cells baseline vs oracle.

v0.14 = CuriosityAgent(plan=True, marginal_pricing=True, frontier_pick="cells").
Adopted as main-line recommended baseline per owner 2026-11-12 (docs/1009),
from the docs/1008 result (7-world sum 3.0125 -> 3.5625, independent band
+0.575 replicated). The marginal-pricing principle is prior art (docs/104,
v013_marginal); the novel piece is the max-new-cell frontier combination.

CuriosityAgent DEFAULTS are intentionally unchanged (still v0.11) so the J0
anchor (scripts/j0_anchor_mainline.py, docs/273) keeps reproducing 3.0125.
v0.14 is an explicit configuration, not a default change.

Run: .venv/Scripts/python.exe scripts/v014_formal.py
"""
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

# v0.14 explicit configuration (defaults left at v0.11; see docs/1009 §2).
V014_KWARGS = dict(plan=True, marginal_pricing=True, frontier_pick="cells")

rows = {}
print(f"{'Cond':20s} {'v0.14':>10s} {'oracle':>10s} {'Δvs_orcl':>9s}")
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
        ag = CuriosityAgent(cfg, **V014_KWARGS)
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
    rows[cond] = {"v014": cur_rate, "oracle": orcl_rate,
                  "cur_surv": cur_surv, "orcl_surv": orcl_surv,
                  "n": len(band)}
    print(f"{cond:20s} {cur_rate:>10.3f} {orcl_rate:>10.3f} {cur_rate-orcl_rate:>+9.3f}")

print("-" * 55)
print(f"{'TOTAL':20s} {cur_total:>10.4f} {orcl_total:>10.4f} {cur_total-orcl_total:>+9.4f}")

out = ROOT / "results" / "curiosity_v014_formal.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps({"version": "0.14", "config": V014_KWARGS,
                           "sweep_cutoff": 0.95,
                           "registry": "docs/1009",
                           "conds": rows, "total_v014": cur_total,
                           "total_oracle": orcl_total}, indent=2))
print(f"\nSaved -> {out}")