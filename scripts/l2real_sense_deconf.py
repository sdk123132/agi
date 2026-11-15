"""docs/136 step 4 — de-confounded value of knowing the sensing radius.

`_mark_cells` used `self.sensor_r`, i.e. the BELIEF, to record which cells have
been observed. So an arm that believes 4.0 marks a 4.0 disc as "seen" while the
body only shows 2.5: its map over-claims coverage and its frontier shrinks.
That penalises the default arm for a bookkeeping error, not for its belief, and
inflates the measured headroom of "knowing the truth".

This run holds the recording channel at the body truth (`body_sensor=truth`)
for EVERY arm and varies only the planning belief:
  dflt / oracle_cfg / selfcal_bounds / selfcal_fit / freeze120
All five arms therefore share one map-recording rule; differences are the
decision value of the belief alone.

Reference numbers from docs/135 and docs/136 step 1-2 used the coupled version
and are not comparable cell-by-cell; they are printed only for orientation.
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
ARMS = ("dflt", "oracle_cfg", "selfcal_bounds", "selfcal_fit", "freeze120")
OUT = os.environ.get("SENSE_OUT", "results/l2real_sense_deconf.json")


def build(cfg, arm):
    truth = float(cfg.sensor_radius)
    common = dict(plan=True, theta=dict(THETA), body_sensor=truth)
    if arm == "dflt":
        return CuriosityAgent(cfg, sense_prior=4.0, **common)
    if arm == "oracle_cfg":
        return CuriosityAgent(cfg, sense_prior=truth, **common)
    if arm == "selfcal_bounds":
        return CuriosityAgent(cfg, sense_prior=4.0, cal_sense=True,
                              sense_mode="bounds", **common)
    if arm == "selfcal_fit":
        return CuriosityAgent(cfg, sense_prior=4.0, cal_sense=True,
                              sense_mode="fit", **common)
    return CuriosityAgent(cfg, sense_prior=4.0, cal_sense=True,
                          sense_mode="fit", sense_freeze=120, **common)


def run_episode(task):
    arm, kind, seed = task
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = build(cfg, arm)
    agent.reset()
    observation = env.reset()
    steps = 0
    for _ in range(HORIZON):
        if not observation.alive:
            break
        action = agent.act(observation)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        observation = result.observation
        steps += 1
    return steps, float(agent.sensor_r), int(len(agent.sense_samples))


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
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "body_sensor": "truth",
           "families": {}}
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
        out["families"].setdefault(kind, {}).setdefault(band, {}).setdefault(arm, {}).update({
            "alive": float(np.mean([s >= HORIZON for s in steps])),
            "mean_steps": float(np.mean(steps)),
            "sensor_mean": float(np.mean([r[1] for r in rows])),
            "sensor_sd": float(np.std([r[1] for r in rows])),
            "steps": steps,
            "sensors": [r[1] for r in rows],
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
                print("  [%s] %-14s alive %.3f steps %.1f sensor %.2f+-%.2f | o %+.3f %+.1f[%+.1f,%+.1f] | d %+.3f %+.1f[%+.1f,%+.1f]"
                      % (band, arm, a["alive"], a["mean_steps"], a["sensor_mean"], a["sensor_sd"],
                         a["vs_oracle"]["delta_alive"], a["vs_oracle"]["mean"],
                         a["vs_oracle"]["ci"][0], a["vs_oracle"]["ci"][1],
                         a["vs_dflt"]["delta_alive"], a["vs_dflt"]["mean"],
                         a["vs_dflt"]["ci"][0], a["vs_dflt"]["ci"][1]), flush=True)

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
