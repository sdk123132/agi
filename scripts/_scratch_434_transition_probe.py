"""docs/434 probe: are the transition steps wasted, or are they the necessary walk?

docs/433 found survivors spend 0.16 move-steps per inter-meal interval and deaths
0.33. Before anything can be built on that, we need to know whether those steps
point at food.

For every move taken between two forages we take the cosine between the step and
the direction to the nearest known resource that still has charge:
  aligned   cosine >= 0.707 (within 45 degrees)
  misaligned otherwise
  no_target no known resource with rem > 0 at all

Descriptive only.

output: results/transition_probe_20261112.json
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

FAMILY = os.environ.get("ES_FAMILY", "sparse_short6")
BLOCKS = {"N1": 949_220, "N2": 949_300, "N3": 949_400}
N, SCALES = 32, [0.6, 0.8, 1.0, 1.2]
COS45 = 0.7071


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
    aligned = misaligned = no_target = 0
    cos_sum = 0.0
    cos_n = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        pos = obs.position
        a = agent.act(obs)
        if a.kind.value == "move":
            best = None
            for eid, m in agent.ents.items():
                if eid in agent.depleted or m["rem"] <= 0:
                    continue
                d = math.hypot(m["x"] - pos[0], m["y"] - pos[1])
                if best is None or d < best[0]:
                    best = (d, m["x"] - pos[0], m["y"] - pos[1])
            if best is None:
                no_target += 1
            else:
                n = math.hypot(a.dx, a.dy)
                if n > 1e-9:
                    cos = (a.dx * best[1] + a.dy * best[2]) / (n * max(best[0], 1e-9))
                    cos_sum += cos
                    cos_n += 1
                    if cos >= COS45:
                        aligned += 1
                    else:
                        misaligned += 1
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"block": tag, "seed": seed, "scale": scale, "steps": steps,
            "alive": int(steps >= HORIZON), "aligned": aligned,
            "misaligned": misaligned, "no_target": no_target,
            "cos_sum": cos_sum, "cos_n": cos_n}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "transition_probe_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(tag, base + i, sc) for tag, base in BLOCKS.items()
             for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    def prof(g):
        mv = sum(r["aligned"] + r["misaligned"] + r["no_target"] for r in g)
        al = sum(r["aligned"] for r in g)
        mi = sum(r["misaligned"] for r in g)
        nt = sum(r["no_target"] for r in g)
        cn = sum(r["cos_n"] for r in g)
        cs = sum(r["cos_sum"] for r in g)
        return {"n_lives": len(g), "moves": mv, "aligned": al, "misaligned": mi,
                "no_target": nt,
                "aligned_share": al / mv if mv else None,
                "misaligned_share": mi / mv if mv else None,
                "no_target_share": nt / mv if mv else None,
                "mean_cosine": cs / cn if cn else None}

    surv = [r for r in rows if r["alive"]]
    dead = [r for r in rows if not r["alive"]]
    out = {"registry": "docs/434", "family": FAMILY, "lives": len(rows),
           "seconds": round(time.time() - t0, 1),
           "survivors": prof(surv), "deaths": prof(dead), "rows": rows,
           "note": "condition: every move step of 384 lives; aligned means cosine >= 0.707 "
                   "with the direction to the nearest charged known resource"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for name in ("survivors", "deaths"):
        p = out[name]
        print("%-9s lives %d moves %d | aligned %.3f | misaligned %.3f | no_target %.3f | mean cos %.3f"
              % (name, p["n_lives"], p["moves"], p["aligned_share"], p["misaligned_share"],
                 p["no_target_share"], p["mean_cosine"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
