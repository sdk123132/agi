"""docs/461: paired A/B of `marginal_pricing` (docs/459 candidate (2)).

Arm `full` = default pricing (steps * step_cost, includes the passive 1.0/step).
Arm `marg` = marginal pricing (steps * move_cost only) - the "price the wait you
would have paid anyway into the trip" proposal. No engine edit: the flag already
exists at scripts/curiosity_exploration.py:1572 and defaults to False.

Paired: both arms run in the same process on the same (block, seed, scale), so the
action sequences can be compared step by step (device gate G1) and the survival
difference is within-world, not between-world.

Also measures the dose in-run (G2): on the `full` arm, at each step, is the
nearest stocked resource positive under marginal pricing but non-positive under
full pricing? That is the only population any such pricing change can flip.

output: results/opp_cost_rows_20261113.json  (refuses to overwrite)
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
import sys
import time
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILY = "sparse_short6"
# docs/461 搂3: first 48 bands in 984000..998700 with no literal hit in the repo
BLOCKS = [984000, 984100, 984200, 984300, 984500, 984600, 984700, 984800,
          984900, 985100, 985200, 985300, 985400, 985500, 985700, 985800,
          985900, 986100, 986200, 986300, 986400, 986500, 986600, 986700,
          986800, 986900, 987000, 987100, 987200, 987300, 987400, 987500,
          987600, 987700, 987800, 987900, 988100, 988200, 988300, 988400,
          988500, 988600, 988700, 988800, 988900, 989100, 989200, 989300]
N, SCALES = 32, [0.6, 0.8, 1.0, 1.2]


def signature(a):
    """stable action signature for step-by-step divergence."""
    kind = getattr(a, "kind", None)
    kv = getattr(kind, "value", str(kind))
    parts = [str(kv)]
    for f in ("target", "tx", "ty", "x", "y", "entity", "eid"):
        if hasattr(a, f):
            v = getattr(a, f)
            parts.append("%s=%s" % (f, round(v, 4) if isinstance(v, float) else v))
    return "|".join(parts)


def run_one(arm, seed, scale, dose=False):
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True,
                           marginal_pricing=(arm == "marg"))
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    sigs = []
    steps = 0
    d = {"steps_with_food": 0, "mispriced": 0}
    for _ in range(HORIZON):
        if not obs.alive:
            break
        if dose:
            pos, energy = obs.position, obs.energy
            near = None
            for eid in list(agent.ents):
                m = agent.ents[eid]
                try:
                    true_rem = env.resource_remaining(eid)
                except Exception:
                    true_rem = m["rem"]
                if true_rem <= 0:
                    continue
                dist = math.hypot(m["x"] - pos[0], m["y"] - pos[1])
                st = math.ceil(dist / agent.stride_plan)
                gain = min(true_rem, agent.meal, cfg.max_energy - energy)
                if near is None or st < near[0]:
                    near = (st, gain)
            if near is not None:
                st, gain = near
                d["steps_with_food"] += 1
                if gain - st * cfg.move_energy_cost > 0 >= gain - st * agent.step_cost:
                    d["mispriced"] += 1
        a = agent.act(obs)
        sigs.append(signature(a))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"steps": steps, "alive": int(steps >= HORIZON), "sigs": sigs,
            "gamble": agent.census.get("gamble_entity", 0), "dose": d}


def life(args):
    blk, seed, scale = args
    full = run_one("full", seed, scale, dose=True)
    marg = run_one("marg", seed, scale, dose=False)
    n = min(len(full["sigs"]), len(marg["sigs"]))
    diff = sum(1 for i in range(n) if full["sigs"][i] != marg["sigs"][i])
    return {"block": blk, "seed": seed, "scale": scale,
            "full_alive": full["alive"], "marg_alive": marg["alive"],
            "full_steps": full["steps"], "marg_steps": marg["steps"],
            "compared_steps": n, "diff_steps": diff,
            "gamble_full": full["gamble"], "gamble_marg": marg["gamble"],
            "dose_steps_with_food": full["dose"]["steps_with_food"],
            "dose_mispriced": full["dose"]["mispriced"]}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "opp_cost_rows_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(blk, blk + i, sc) for blk in BLOCKS for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    per_block = {}
    for r in rows:
        b = per_block.setdefault(r["block"], {"full": [], "marg": []})
        b["full"].append(r["full_alive"])
        b["marg"].append(r["marg_alive"])
    out = {"registry": "docs/461", "family": FAMILY, "blocks": BLOCKS,
           "lives": len(rows), "seconds": round(time.time() - t0, 1),
           "design": {"n_per_block": N * len(SCALES), "scales": SCALES, "horizon": HORIZON},
           "band_audit": "48 bands in 984000-998700 with no literal hit in docs/scripts/configs",
           "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    f = sum(r["full_alive"] for r in rows) / len(rows)
    m = sum(r["marg_alive"] for r in rows) / len(rows)
    cmp_steps = sum(r["compared_steps"] for r in rows)
    diff_steps = sum(r["diff_steps"] for r in rows)
    food = sum(r["dose_steps_with_food"] for r in rows)
    mis = sum(r["dose_mispriced"] for r in rows)
    print("lives %d blocks %d seconds %.1f" % (len(rows), len(per_block), out["seconds"]))
    print("survival full %.4f marg %.4f delta %+.4f" % (f, m, m - f))
    print("actions differ %d/%d = %.4f" % (diff_steps, cmp_steps, diff_steps / max(1, cmp_steps)))
    print("dose mispriced %d/%d = %.4f" % (mis, food, mis / max(1, food)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
