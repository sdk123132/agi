"""docs/698: does the nearest-in-a-value-band pick win at the death edge, or on meal efficiency?

Reads the selection code (L1540-1600 of curiosity_exploration) and turns its two candidate
mechanisms into measurements: the cost-blind picker commits to trips it can just afford, so
its deaths should happen far from food with little energy left; the band picker should die
nearer to food with more left, or else save walking per meal.

output: results/axisA_death_side_20261119.json  (refuses to overwrite)
"""
from __future__ import annotations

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

FAMILY, BAND, BLOCKS, SEEDS = "sparse_8", 1595000, 48, 8
ARMS = {"base": dict(frontier_pick="cells"),
        "cand": dict(frontier_pick="nearest", pick_margin=0.20, frontier_horizon_mult=1.5)}
T23 = 2.011


def play(seed, kw_extra):
    cfg = transfer_world(FAMILY, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    kw.update(kw_extra)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    pos, steps, meals, dist = obs.position, 0, 0, 0.0
    e_min, first_meal = obs.energy, None
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        npos = r.observation.position
        dist += math.hypot(npos[0] - pos[0], npos[1] - pos[1])
        pos = npos
        obs = r.observation
        steps += 1
        e_min = min(e_min, obs.energy)
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
            if first_meal is None:
                first_meal = steps
    alive = int(steps >= HORIZON and obs.alive)
    live = [res for res in cfg.resources if env.resource_remaining(res.entity_id) > 0]
    d_food = (min(math.hypot(res.x - pos[0], res.y - pos[1]) for res in live)
              if live else float("nan"))
    return {"alive": alive, "steps": steps, "meals": meals,
            "dist": round(dist, 2), "min_energy": round(e_min, 2),
            "energy_at_death": None if alive else round(obs.energy, 2),
            "dist_to_food_at_death": None if alive else round(d_food, 2),
            "first_meal_step": first_meal}


def cell(args):
    b, s = args
    return {"block": b, "seed": s,
            "arms": {k: play(BAND + 100 * b + s, v) for k, v in ARMS.items()}}


def stat(d):
    d = list(d)
    n = len(d)
    if n < 2:
        return {"n": n, "mean": None, "ci95": [None, None], "mde": None}
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - T23 * se, 4), round(m + T23 * se, 4)],
            "mde": round(T23 * se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_death_side_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(b, s) for b in range(BLOCKS) for s in range(SEEDS)],
                        chunksize=4)
    blocks = sorted({r["block"] for r in rows})

    def flat(arm, key):
        return [r["arms"][arm][key] for r in rows]

    def block_mean(arm, key, where=None):
        per = {}
        for r in rows:
            v = r["arms"][arm]
            if where is not None and not where(v):
                continue
            if v[key] is None:
                continue
            per.setdefault(r["block"], []).append(float(v[key]))
        return {b: sum(v) / len(v) for b, v in per.items()}

    out = {"registry": "docs/698", "family": FAMILY, "band": BAND, "blocks": BLOCKS,
           "seeds": SEEDS, "arms": {}}
    for arm in ARMS:
        A = flat(arm, "alive")
        rs = [r["arms"][arm] for r in rows]
        n = len(A)
        out["arms"][arm] = {
            "survival": round(sum(A) / n, 4),
            "deaths": sum(1 for v in rs if not v["alive"]),
            "dist_per_meal": round(sum(v["dist"] for v in rs)
                                   / max(1, sum(v["meals"] for v in rs)), 4),
            "meals_total": sum(v["meals"] for v in rs),
            "dist_total": round(sum(v["dist"] for v in rs), 1),
        }

    died_far = lambda v: (not v["alive"]) and v["dist_to_food_at_death"] > 3.0
    per_block = {}
    for arm in ARMS:
        dsum = block_mean(arm, "dist_to_food_at_death", where=lambda v: not v["alive"])
        esum = block_mean(arm, "energy_at_death", where=lambda v: not v["alive"])
        fsum = block_mean(arm, "first_meal_step", where=lambda v: v["first_meal_step"])
        per_block[arm] = {"died_far": {}, "energy_at_death": esum,
                          "dist_to_food": dsum, "first_meal": fsum}
        for b in blocks:
            ds = [r["arms"][arm] for r in rows
                  if r["block"] == b and not r["arms"][arm]["alive"]]
            if ds:
                per_block[arm]["died_far"][b] = sum(1 for v in ds if died_far(v)) / len(ds)

    def paired(key):
        a, b = per_block["cand"][key], per_block["base"][key]
        shared = sorted(set(a) & set(b))
        return stat([a[k] - b[k] for k in shared]), len(shared)

    s_far, n_far = paired("died_far")
    s_e, n_e = paired("energy_at_death")
    s_d, n_d = paired("dist_to_food")
    s_fm, n_fm = paired("first_meal")
    a_cand = sum(per_block["cand"]["died_far"].values()) / max(1, len(per_block["cand"]["died_far"]))
    a_base = sum(per_block["base"]["died_far"].values()) / max(1, len(per_block["base"]["died_far"]))
    dpm = {}
    for arm in ARMS:
        rs = [r["arms"][arm] for r in rows]
        dpm[arm] = sum(v["dist"] for v in rs) / max(1, sum(v["meals"] for v in rs))
    s_dpm = stat([r["arms"]["cand"]["dist"] / max(1, r["arms"]["cand"]["meals"])
                  - r["arms"]["base"]["dist"] / max(1, r["arms"]["base"]["meals"])
                  for r in rows if r["block"] in set(blocks)])

    h1a = bool(s_far["ci95"][1] is not None and s_far["ci95"][1] < 0)
    h1b = bool(s_e["ci95"][0] is not None and s_e["ci95"][0] > 0)
    h2 = bool(s_dpm["ci95"][1] is not None and s_dpm["ci95"][1] < 0)
    verdict = ("h1_affordability" if h1a and h1b else
               "h1_half" if h1a or h1b else
               "h2_efficiency" if h2 else "neither")
    out.update({"died_far_share": {"base": round(a_base, 4), "cand": round(a_cand, 4),
                                   "delta": s_far, "blocks_paired": n_far},
                "energy_at_death": {"delta": s_e, "blocks_paired": n_e},
                "dist_to_food_at_death": {"delta": s_d, "blocks_paired": n_d},
                "first_meal_step": {"delta": s_fm, "blocks_paired": n_fm},
                "dist_per_meal": {"base": round(dpm["base"], 4),
                                  "cand": round(dpm["cand"], 4), "delta": s_dpm},
                "h1_affordability": [h1a, h1b], "h2_efficiency": h2,
                "verdict": verdict, "seconds": round(time.time() - t0, 1)})
    out["seed_rows"] = [{"block": r["block"], "seed": r["seed"],
                         **{k + "_" + a: r["arms"][a][k] for a in ARMS
                            for k in ("alive", "meals", "dist", "min_energy",
                                      "energy_at_death", "dist_to_food_at_death",
                                      "first_meal_step")}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1,
              default=str)

    for arm in ARMS:
        e = out["arms"][arm]
        print("%-5s survival %.3f deaths %3d meals %4d dist %7.1f dist/meal %.3f"
              % (arm, e["survival"], e["deaths"], e["meals_total"], e["dist_total"],
                 dpm[arm]))
    print("died far share: base %.3f cand %.3f | d %+.3f [%+.3f,%+.3f] over %d blocks"
          % (a_base, a_cand, s_far["mean"], s_far["ci95"][0], s_far["ci95"][1], n_far))
    print("energy at death   d %+.3f [%+.3f,%+.3f] over %d blocks"
          % (s_e["mean"], s_e["ci95"][0], s_e["ci95"][1], n_e))
    print("dist to food      d %+.3f [%+.3f,%+.3f] over %d blocks"
          % (s_d["mean"], s_d["ci95"][0], s_d["ci95"][1], n_d))
    print("first meal step   d %+.3f [%+.3f,%+.3f] over %d blocks"
          % (s_fm["mean"], s_fm["ci95"][0], s_fm["ci95"][1], n_fm))
    print("dist per meal     base %.3f cand %.3f d %+.4f [%+.4f,%+.4f]"
          % (dpm["base"], dpm["cand"], s_dpm["mean"], s_dpm["ci95"][0], s_dpm["ci95"][1]))
    print("verdict", verdict, "| h1", (h1a, h1b), "h2", h2, "|", out["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
