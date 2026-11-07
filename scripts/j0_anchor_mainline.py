"""docs/273: J0 anchor trio under the main-tree code.

J0-a/b: v011 and v011_combo on band1 (seeds 700-779) x 7 conditions -> totals
        expected 3.0125 / 3.0500.
J0-c  : v011_combo on band3 (seeds 560000-560079), p_vision -> survival 0.900.

output: results/j0_anchor_mainline_v2_20261108.json
"""
from __future__ import annotations

import json
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "scripts"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

CONDITIONS = ("clean", "p_resource_layout", "p_dynamics", "p_vision", "p_hazard",
              "p_body", "p_scarcity")
BAND1 = 700
BAND3 = 560_000
N = 80


def run(task):
    band, cond, seed, arm = task
    from viability_agi.environment import ViabilityEnv
    from viability_agi.perturbations import perturbed_world
    from scripts.curiosity_exploration import CuriosityAgent
    from viability_agi.v011.arms import V011Combo

    cfg = perturbed_world(cond, seed)
    agent = (CuriosityAgent(cfg, plan=True) if arm == "v011"
             else V011Combo(cfg, marginal_pricing=False))
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    for _ in range(300):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
    return {"band": band, "cond": cond, "seed": seed, "arm": arm,
            "survived": int(bool(obs.alive))}


def main() -> int:
    from viability_agi.perturbations import SEED_BANDS
    tasks = []
    for arm in ("v011", "v011_combo"):
        for cond in CONDITIONS:
            for seed in list(SEED_BANDS[cond])[:N]:
                tasks.append(("band1", cond, seed, arm))
    for i in range(N):
        tasks.append(("band3", "p_vision", BAND3 + i, "v011_combo"))

    with Pool(6) as pool:
        rows = pool.map(run, tasks, chunksize=4)

    def total(band, arm):
        vals = [r["survived"] for r in rows if r["band"] == band and r["arm"] == arm]
        return sum(vals) / 80

    b1_v = total("band1", "v011")
    b1_c = total("band1", "v011_combo")
    b3 = [r["survived"] for r in rows if r["band"] == "band3"]
    b3_rate = sum(b3) / len(b3)

    payload = {
        "registry": "docs/273",
        "design": {"band1": [BAND1, BAND1 + 79], "band3": [BAND3, BAND3 + 79],
                   "conditions": list(CONDITIONS), "lives": len(tasks)},
        "J0a_v011_band1": {"value": b1_v, "expected": 3.0125,
                           "pass": abs(b1_v - 3.0125) <= 1e-4},
        "J0b_combo_band1": {"value": b1_c, "expected": 3.05,
                            "pass": abs(b1_c - 3.05) <= 1e-4},
        "J0c_combo_band3_pvision": {"value": b3_rate, "n": len(b3),
                                    "survived": sum(b3), "expected": 0.9,
                                    "pass": abs(b3_rate - 0.9) <= 1e-9},
    }
    payload["all_pass"] = all(payload[k]["pass"] for k in
                              ("J0a_v011_band1", "J0b_combo_band1",
                               "J0c_combo_band3_pvision"))
    out = ROOT / "results" / "j0_anchor_mainline_v3_20261108.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for k in ("J0a_v011_band1", "J0b_combo_band1", "J0c_combo_band3_pvision"):
        print(k, payload[k])
    print("all_pass", payload["all_pass"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

