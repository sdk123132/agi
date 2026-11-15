"""docs/138 — record only what the body has shown (mark_mode="lo").

The audit of docs/135/136 found that the dominant damage of a wrong sensing
radius was not the planning belief but the MAP RECORDING channel: an agent that
believed 4.0 marked a 4.0 disc as observed while the body only showed 2.5, and
37% of its deep map cells were phantom coverage that never healed.

This arm needs no estimate of the radius at all. It marks the disc whose radius
is the farthest resource CURRENTLY visible — a lower bound the body itself
supplies at every step. It can never over-claim coverage; it can only under-claim
until the body happens to show something farther.

Arms (coupled, no body_sensor: marking is whatever the rule says):
  dflt          belief 4.0, mark belief (legacy baseline, 0.242 / 0.207)
  oracle_cfg    belief truth, mark belief (0.502 / 0.407)
  lomark        belief 4.0, mark = max visible distance so far
  lomark_truth  belief truth, mark = max visible distance so far
"""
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
FAMILIES = [("sense_short", 2.5), ("same_density", 4.0), ("sense_long", 6.0)]
BANDS = {"A": 920_000, "B": 925_000}
if os.environ.get("SENSE_BANDS"):
    _a, _b = [int(x) for x in os.environ["SENSE_BANDS"].split(",")]
    BANDS = {"A": _a, "B": _b}
N = 400
ARMS = ("dflt", "oracle_cfg", "lomark", "lomark_truth")
OUT = os.environ.get("SENSE_OUT", "results/l2real_sense_lomark.json")


def build(cfg, arm):
    truth = float(cfg.sensor_radius)
    prior = truth if arm in ("oracle_cfg", "lomark_truth") else 4.0
    mark = "lo" if arm.startswith("lomark") else "belief"
    return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=prior,
                          mark_mode=mark)


def run_episode(task):
    arm, kind, seed = task
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = build(cfg, arm)
    agent.reset()
    obs = env.reset()
    steps = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        action = agent.act(obs)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        obs = result.observation
        steps += 1
    return steps, float(agent.sensor_r), float(agent.sense_lo)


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
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "families": {}}
    tasks, index = [], []
    for band, base in BANDS.items():
        for kind, _ in FAMILIES:
            for arm in ARMS:
                start = len(tasks)
                tasks += [(arm, kind, base + i) for i in range(N)]
                index.append((band, kind, arm, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    for band, kind, arm, start in index:
        rows = res[start:start + N]
        steps = [r[0] for r in rows]
        blk = out["families"].setdefault(kind, {}).setdefault(band, {}).setdefault(arm, {})
        blk.update({
            "alive": float(np.mean([s >= HORIZON for s in steps])),
            "mean_steps": float(np.mean(steps)),
            "sensor_mean": float(np.mean([r[1] for r in rows])),
            "mark_r_mean": float(np.mean([r[2] for r in rows])),
            "steps": steps,
        })

    for kind, truth in FAMILIES:
        print("==", kind, "truth", truth, flush=True)
        for band in BANDS:
            b = out["families"][kind][band]
            ref_o = b["oracle_cfg"]["steps"]
            ref_d = b["dflt"]["steps"]
            for arm in ARMS:
                a = b[arm]
                a["vs_oracle"] = paired(a["steps"], ref_o)
                a["vs_dflt"] = paired(a["steps"], ref_d)
                print("  [%s] %-12s alive %.3f steps %.1f mark_r %.2f | o %+.3f %+.1f[%+.1f,%+.1f] | d %+.3f %+.1f[%+.1f,%+.1f]"
                      % (band, arm, a["alive"], a["mean_steps"], a["mark_r_mean"],
                         a["vs_oracle"]["delta_alive"], a["vs_oracle"]["mean"],
                         a["vs_oracle"]["ci"][0], a["vs_oracle"]["ci"][1],
                         a["vs_dflt"]["delta_alive"], a["vs_dflt"]["mean"],
                         a["vs_dflt"]["ci"][0], a["vs_dflt"]["ci"][1]), flush=True)

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
