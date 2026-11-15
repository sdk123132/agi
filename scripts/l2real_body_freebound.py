"""docs/140 — free lower bounds for the other two body constants.

BODY=stride : planning stride capped at the largest realized full-stride
              displacement (min(prior, lb)); movement keeps using the prior.
BODY=reach  : planning reach raised to the largest PAID forage distance
              (max(prior, lb)); this is a lower bound, so it can only correct
              an under-estimate, never an over-estimate.

Arms per constant: dflt / free / oracle_cfg / cal (the registered mechanism).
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
MODE = os.environ.get("BODY", "stride")
if MODE == "stride":
    FAMILIES = [("stride_short", 0.70), ("same_density", 1.00), ("stride_long", 1.40)]
    BANDS = {"A": 890_500, "B": 895_500}
    OUT = "results/l2real_body_stride.json"
else:
    FAMILIES = [("reach_tight", 0.55), ("same_density", 1.00), ("reach_wide", 1.40)]
    BANDS = {"A": 890_900, "B": 895_900}
    OUT = "results/l2real_body_reach.json"
if os.environ.get("BODY_BANDS"):
    _a, _b = [int(x) for x in os.environ["BODY_BANDS"].split(",")]
    BANDS = {"A": _a, "B": _b}
if os.environ.get("BODY_OUT"):
    OUT = os.environ["BODY_OUT"]
N = 400
ARMS = ("dflt", "free", "oracle_cfg", "cal")


def build(cfg, arm):
    truth = float(cfg.sensor_radius)  # unused for these constants
    if MODE == "stride":
        truth_s = float(cfg.max_move_distance)
        if arm == "dflt":
            return CuriosityAgent(cfg, plan=True, theta=dict(THETA), stride_prior=1.0)
        if arm == "free":
            return CuriosityAgent(cfg, plan=True, theta=dict(THETA), stride_prior=1.0,
                                  stride_free_lo=True)
        if arm == "oracle_cfg":
            return CuriosityAgent(cfg, plan=True, theta=dict(THETA), stride_prior=truth_s)
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), stride_prior=1.0,
                              cal_stride=True)
    truth_r = float(cfg.interaction_radius)
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA))
    if arm == "free":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), reach_free_lo=True)
    if arm == "oracle_cfg":
        th = dict(THETA)
        th["forage_est"] = truth_r
        return CuriosityAgent(cfg, plan=True, theta=th)
    return CuriosityAgent(cfg, plan=True, theta=dict(THETA), self_calibrate=True,
                          reach_mode="fit", probe_step=0.35)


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
    learned = agent.stride_plan if MODE == "stride" else agent.forage_est
    return steps, float(learned)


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
    out = {"mode": MODE, "bands": BANDS, "n": N, "families": {}}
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
        blk.update({"alive": float(np.mean([s >= HORIZON for s in steps])),
                    "mean_steps": float(np.mean(steps)),
                    "learned": float(np.mean([r[1] for r in rows])),
                    "steps": steps})

    for kind, truth in FAMILIES:
        print("==", MODE, kind, "truth", truth, flush=True)
        for band in BANDS:
            b = out["families"][kind][band]
            o = b["oracle_cfg"]["steps"]
            d = b["dflt"]["steps"]
            for arm in ARMS:
                a = b[arm]
                a["vs_dflt"] = paired(a["steps"], d)
                a["vs_oracle"] = paired(a["steps"], o)
                print("  [%s] %-10s alive %.3f steps %.1f learned %.2f | vsD %+.3f %+.1f[%+.1f,%+.1f] | vsO %+.3f"
                      % (band, arm, a["alive"], a["mean_steps"], a["learned"],
                         a["vs_dflt"]["delta_alive"], a["vs_dflt"]["mean"],
                         a["vs_dflt"]["ci"][0], a["vs_dflt"]["ci"][1],
                         a["vs_oracle"]["delta_alive"]), flush=True)

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
