"""docs/250 judgment: combo_mp vs combo (N gate) and vs v011 (M), two bands.

Arms: v011, v011_combo, v011_combo_mp, plus v011_R as the safety positive control
(p_dynamics only, 40 seeds/band). Total score per (band, arm, seed) = sum of survival
over the 7 conditions; paired bootstrap over shared seeds, RandomState(20261107).

Bands: 973200-973279 (registered) and 973280-973359 (independent), per docs/250.

output: results/combo_mp_judgment_20261107.json
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "scripts"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

CONDITIONS = ("clean", "p_resource_layout", "p_dynamics", "p_vision", "p_hazard",
              "p_body", "p_scarcity")
BANDS = {"registered": 973_200, "independent": 973_280}
N = 80
N_SAFETY = 40
WORKERS = 6


def run_arm(arm: str, cond: str, seed: int) -> dict:
    from viability_agi.environment import ViabilityEnv
    from viability_agi.perturbations import perturbed_world
    from scripts.curiosity_exploration import CuriosityAgent
    from viability_agi.v011.arms import V011Combo

    cfg = perturbed_world(cond, seed)
    if arm == "v011":
        agent = CuriosityAgent(cfg, plan=True)
    elif arm == "v011_combo":
        agent = V011Combo(cfg, marginal_pricing=False)
    elif arm == "v011_combo_mp":
        agent = V011Combo(cfg, marginal_pricing=True, price_scale=1.0)
    elif arm == "v011_R":
        agent = CuriosityAgent(cfg, plan=True, rest_floor=True)
    else:
        raise SystemExit(f"unknown arm {arm}")
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    for _ in range(300):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"arm": arm, "condition": cond, "seed": seed,
            "survived": int(bool(obs.alive)), "steps": steps,
            "energy": float(obs.energy), "integrity": float(obs.integrity),
            "discovered": getattr(agent, "discovered", None)}


def task(t):
    band, arm, cond, seed = t
    r = run_arm(arm, cond, seed)
    r["band"] = band
    return r


def paired(a, b, seed=20261107, n_boot=20000):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    d = a - b
    rng = np.random.RandomState(seed)
    idx = rng.randint(0, len(d), size=(n_boot, len(d)))
    m = d[idx].mean(axis=1)
    return {"delta": float(d.mean()),
            "ci": [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))],
            "n": int(len(d))}


def main() -> int:
    t0 = time.time()
    tasks = []
    for band, base in BANDS.items():
        for arm in ("v011", "v011_combo", "v011_combo_mp"):
            for cond in CONDITIONS:
                for i in range(N):
                    tasks.append((band, arm, cond, base + i))
        for i in range(N_SAFETY):
            tasks.append((band, "v011_R", "p_dynamics", base + i))
    with Pool(WORKERS) as pool:
        rows = pool.map(task, tasks, chunksize=4)

    # aggregate per (band, arm, seed) = sum over conditions
    agg = {}
    for r in rows:
        if r["arm"] == "v011_R":
            continue
        key = (r["band"], r["arm"], r["seed"])
        agg.setdefault(key, []).append(r["survived"])
    totals = {k: sum(v) for k, v in agg.items()}

    results = {}
    for band in BANDS:
        seeds = sorted({k[2] for k in totals if k[0] == band})
        arms = {}
        for arm in ("v011", "v011_combo", "v011_combo_mp"):
            vals = [totals[(band, arm, s)] for s in seeds]
            arms[arm] = {"total_mean": float(np.mean(vals)),
                         "survived_frac": float(np.mean([totals[(band, arm, s)] / 7
                                                         for s in seeds]))}
        per_cond = {}
        for cond in CONDITIONS:
            cell = {}
            for arm in ("v011", "v011_combo", "v011_combo_mp"):
                cell[arm] = float(np.mean([r["survived"] for r in rows
                                           if r["band"] == band and r["arm"] == arm
                                           and r["condition"] == cond]))
            per_cond[cond] = cell
        n_gate = paired([totals[(band, "v011_combo_mp", s)] for s in seeds],
                        [totals[(band, "v011_combo", s)] for s in seeds])
        m_gate = paired([totals[(band, "v011_combo_mp", s)] for s in seeds],
                        [totals[(band, "v011", s)] for s in seeds])
        safety = [r for r in rows if r["band"] == band and r["arm"] == "v011_R"]
        results[band] = {
            "arms": arms, "per_condition": per_cond,
            "N_gate": {**n_gate, "pass": n_gate["ci"][0] >= -0.05},
            "M_gate": {**m_gate, "pass": m_gate["ci"][0] > 0},
            "safety": {"n": len(safety),
                       "survived_frac": float(np.mean([r["survived"] for r in safety])),
                       "mean_steps": float(np.mean([r["steps"] for r in safety])),
                       "reproduced": bool(np.mean([r["survived"] for r in safety]) == 0.0
                                          and abs(np.mean([r["steps"] for r in safety]) - 50.0) < 1e-9)},
        }

    bands = list(BANDS)
    verdict = {
        "N_gate_both_bands": all(results[b]["N_gate"]["pass"] for b in bands),
        "M_gate_both_bands": all(results[b]["M_gate"]["pass"] for b in bands),
        "safety_reproduced": all(results[b]["safety"]["reproduced"] for b in bands),
    }
    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "registry": "docs/250",
        "design": {"bands": BANDS, "conditions": list(CONDITIONS), "seeds": N,
                   "safety_seeds": N_SAFETY, "arms": ["v011", "v011_combo",
                                                      "v011_combo_mp", "v011_R"],
                   "lives": len(tasks), "workers": WORKERS,
                   "stat": "paired bootstrap 20000, RandomState(20261107)"},
        "results": results,
        "verdict": verdict,
        "seconds": round(time.time() - t0, 1),
    }
    out = ROOT / "results" / "combo_mp_judgment_20261107.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    for band in bands:
        r = results[band]
        print(f"{band}: totals v011={r['arms']['v011']['total_mean']:.4f} "
              f"combo={r['arms']['v011_combo']['total_mean']:.4f} "
              f"mp={r['arms']['v011_combo_mp']['total_mean']:.4f}")
        print(f"   N {r['N_gate']['delta']:+.4f} CI{r['N_gate']['ci']} pass={r['N_gate']['pass']}")
        print(f"   M {r['M_gate']['delta']:+.4f} CI{r['M_gate']['ci']} pass={r['M_gate']['pass']}")
        print(f"   safety {r['safety']}")
    print("verdict", verdict, "seconds", payload["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
