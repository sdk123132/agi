"""docs/433 probe: what fills the interval between two meals?

If route one is going to raise meals per step, the interval has to be decomposed
first: is it waiting (rest_hold), walking (move), or plain resting (rest)?

For every life we cut the step sequence at each forage and record, inside each
inter-meal interval, how many steps were rest_hold / rest / move. Descriptive
only - no arm, no verdict.

output: results/interval_probe_20261112.json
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
    steps = 0
    hold = rest = move = 0
    intervals = []
    for _ in range(HORIZON):
        if not obs.alive:
            break
        before = (agent.census.get("rest_hold", 0), agent.census.get("rest", 0))
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        after = (agent.census.get("rest_hold", 0), agent.census.get("rest", 0))
        d_hold, d_rest = after[0] - before[0], after[1] - before[1]
        if a.kind.value == "forage":
            intervals.append((hold, rest, move))
            hold = rest = move = 0
            continue
        hold += d_hold
        rest += d_rest
        if a.kind.value == "move":
            move += 1
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "meals": len(intervals),
            "intervals": intervals[-200:],
            "hold_total": sum(i[0] for i in intervals),
            "rest_total": sum(i[1] for i in intervals),
            "move_total": sum(i[2] for i in intervals)}


def med(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else None


def main() -> int:
    out_path = os.path.join(ROOT, "results", "interval_probe_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    def flat(g):
        return [iv for r in g for iv in r["intervals"]]

    surv = [r for r in rows if r["alive"]]
    dead = [r for r in rows if not r["alive"]]

    def profile(g):
        ivs = flat(g)
        if not ivs:
            return None
        lens = [sum(iv) for iv in ivs]
        return {"n_lives": len(g), "n_intervals": len(ivs),
                "median_interval": med(lens),
                "mean_hold": sum(iv[0] for iv in ivs) / len(ivs),
                "mean_rest": sum(iv[1] for iv in ivs) / len(ivs),
                "mean_move": sum(iv[2] for iv in ivs) / len(ivs)}

    out = {"registry": "docs/433", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1),
           "survivors": profile(surv), "deaths": profile(dead),
           "rows": rows,
           "note": "interval = steps between two consecutive forages, split into hold/rest/move"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for name in ("survivors", "deaths"):
        p = out[name]
        if p:
            print("%-9s lives %d intervals %d | median len %s | hold %.2f rest %.2f move %.2f"
                  % (name, p["n_lives"], p["n_intervals"], p["median_interval"],
                     p["mean_hold"], p["mean_rest"], p["mean_move"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
