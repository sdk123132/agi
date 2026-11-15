"""docs/138 sensitivity: is the lomark gain an artefact of the 1.5 floor?"""
from __future__ import annotations

import json
import os
import sys
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent          # noqa: E402
from viability_agi.environment import ViabilityEnv                   # noqa: E402
from viability_agi.perturbations import transfer_world               # noqa: E402

HORIZON = 300
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
BANDS = {"A": 960_000, "B": 965_000}
N = 400
FLOORS = (1.0, 1.5, 2.0)


def run_episode(task):
    floor, seed = task
    cfg = transfer_world("sense_short", seed)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", mark_floor=floor)
    agent.reset()
    obs = env.reset()
    steps = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return steps


def paired(a, b):
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    rng = np.random.default_rng(20261105)
    idx = rng.integers(0, len(d), size=(20000, len(d)))
    means = d[idx].mean(axis=1)
    return {"delta_alive": float((np.asarray(a) >= HORIZON).mean()
                                 - (np.asarray(b) >= HORIZON).mean()),
            "mean": float(d.mean()),
            "ci": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]}


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "16"))
    ref = json.load(open("results/l2real_sense_lomark_b.json", encoding="utf-8"))
    out = {"bands": BANDS, "n": N, "floors": FLOORS, "families": {}}
    tasks, index = [], []
    for band, base in BANDS.items():
        for floor in FLOORS:
            start = len(tasks)
            tasks += [(floor, base + i) for i in range(N)]
            index.append((band, floor, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    for band, floor, start in index:
        steps = res[start:start + N]
        b = ref["families"]["sense_short"][band]
        blk = out["families"].setdefault("sense_short", {}).setdefault(band, {}).setdefault(str(floor), {})
        blk.update({"alive": float(np.mean([s >= HORIZON for s in steps])),
                    "mean_steps": float(np.mean(steps)),
                    "vs_dflt": paired(steps, b["dflt"]["steps"]),
                    "vs_oracle": paired(steps, b["oracle_cfg"]["steps"]),
                    "steps": steps})

    for band in BANDS:
        b = ref["families"]["sense_short"][band]
        print("[%s] dflt %.3f oracle %.3f" % (band, b["dflt"]["alive"], b["oracle_cfg"]["alive"]))
        for floor in FLOORS:
            a = out["families"]["sense_short"][band][str(floor)]
            print("   floor %.1f alive %.3f | vsD %+.3f %+.1f[%+.1f,%+.1f] | vsO %+.3f"
                  % (floor, a["alive"],
                     a["vs_dflt"]["delta_alive"], a["vs_dflt"]["mean"],
                     a["vs_dflt"]["ci"][0], a["vs_dflt"]["ci"][1],
                     a["vs_oracle"]["delta_alive"]))

    with open("results/l2real_sense_floor.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_sense_floor.json")


if __name__ == "__main__":
    main()
