"""docs/138 — use the body's free lower bound to cap the planning belief too.

Arms (all mark_mode="lo", floor 1.5):
  lomark        belief fixed 4.0 (results already in l2real_sense_lomark_b.json)
  planmin       belief = min(4.0, max visible distance so far), updated each step
  truthmark     belief = truth (upper reference), mark = evidence
  oracle_cfg    belief = truth, mark = truth (reference)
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
BANDS = {"A": 960_000, "B": 965_000}
if os.environ.get("SENSE_BANDS"):
    _a, _b = [int(x) for x in os.environ["SENSE_BANDS"].split(",")]
    BANDS = {"A": _a, "B": _b}
N = 400
ARMS = ("lomark", "planmin", "truthmark", "oracle_cfg")


def build(cfg, arm):
    truth = float(cfg.sensor_radius)
    if arm == "lomark":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo")
    if arm == "planmin":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True)
    if arm == "truthmark":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=truth,
                              mark_mode="lo")
    return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=truth)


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
    out = {"bands": BANDS, "n": N, "families": {}}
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
        steps = res[start:start + N]
        out["families"].setdefault(kind, {}).setdefault(band, {}).setdefault(arm, {}).update({
            "alive": float(np.mean([s >= HORIZON for s in steps])),
            "mean_steps": float(np.mean(steps)),
            "steps": steps,
        })

    for kind, truth in FAMILIES:
        print("==", kind, "truth", truth, flush=True)
        for band in BANDS:
            b = out["families"][kind][band]
            o = b["oracle_cfg"]["steps"]
            d = b["lomark"]["steps"]
            for arm in ARMS:
                a = b[arm]
                a["vs_oracle"] = paired(a["steps"], o)
                a["vs_lomark"] = paired(a["steps"], d)
                print("  [%s] %-10s alive %.3f | vsO %+.3f %+.1f[%+.1f,%+.1f] | vsL %+.3f"
                      % (band, arm, a["alive"],
                         a["vs_oracle"]["delta_alive"], a["vs_oracle"]["mean"],
                         a["vs_oracle"]["ci"][0], a["vs_oracle"]["ci"][1],
                         a["vs_lomark"]["delta_alive"]), flush=True)

    with open("results/l2real_sense_planmin.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_sense_planmin.json")


if __name__ == "__main__":
    main()
