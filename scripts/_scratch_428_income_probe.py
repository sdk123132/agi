"""docs/428 probe: where does a surviving life's energy come from?

docs/427 showed the feasible set is empty in 92.8% of steps, so route two has no
room. This probe asks the income question instead: over a whole life, how much
energy came in, how many steps went to moving vs resting, and how do survivors
differ from the dead?

Descriptive only - income, survival and step count are mutually causal, so no
verdict and no arm.

output: results/income_probe_20261111.json
"""
from __future__ import annotations

import dataclasses
import json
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

FAMILY = os.environ.get("ES_FAMILY", "sparse_short6")
BLOCKS = {"N1": 949_220, "N2": 949_300, "N3": 949_400}
N, SCALES = 32, [0.6, 0.8, 1.0, 1.2]


def life(args):
    tag, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    start = obs.energy
    steps = gained = 0
    n_forage = n_move = n_rest = 0
    e100 = None
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        gained += float(r.info.get("energy_gained", 0.0))
        kind = a.kind.value
        if kind == "forage":
            n_forage += 1
        elif kind == "move":
            n_move += 1
        elif kind == "rest":
            n_rest += 1
        obs = r.observation
        steps += 1
        if steps == 100:
            e100 = obs.energy
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "start": start, "final": obs.energy,
            "gained": gained, "forage": n_forage, "move": n_move, "rest": n_rest,
            "e100": e100 if e100 is not None else obs.energy}


def med(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else None


def main() -> int:
    out_path = os.path.join(ROOT, "results", "income_probe_20261111.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    surv = [r for r in rows if r["alive"]]
    dead = [r for r in rows if not r["alive"]]

    def profile(g):
        if not g:
            return None
        return {"n": len(g),
                "median_steps": med([r["steps"] for r in g]),
                "median_gained": med([r["gained"] for r in g]),
                "median_forage": med([r["forage"] for r in g]),
                "median_move": med([r["move"] for r in g]),
                "median_rest": med([r["rest"] for r in g]),
                "median_e100": med([r["e100"] for r in g]),
                "move_share": sum(r["move"] for r in g) / max(1, sum(r["steps"] for r in g)),
                "gain_per_step": sum(r["gained"] for r in g) / max(1, sum(r["steps"] for r in g))}

    out = {"registry": "docs/428", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1),
           "alive_rate": len(surv) / len(rows),
           "survivors": profile(surv), "deaths": profile(dead),
           "mean_gain_per_step_all": sum(r["gained"] for r in rows) / max(1, sum(r["steps"] for r in rows)),
           "rows": rows,
           "note": "income, survival and steps are mutually causal; this is a description, not an effect"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("lives %d | alive %.3f" % (len(rows), out["alive_rate"]))
    for name in ("survivors", "deaths"):
        p = out[name]
        print("  %-9s n=%3d steps %s | gained %s | forage %s | move %s | rest %s | e100 %s"
              % (name, p["n"], p["median_steps"], p["median_gained"], p["median_forage"],
                 p["median_move"], p["median_rest"], p["median_e100"]))
        print("            move_share %.3f | gain/step %.3f" % (p["move_share"], p["gain_per_step"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
