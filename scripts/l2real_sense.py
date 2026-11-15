"""docs/135 — THIRD body constant: the sensing radius.

Headroom probe said: sense_short (2.5) is worth +13pp over the hand-written
prior 4.0; sense_long (6.0) is worth ~0. So the mechanism is tested on the
family where knowledge pays, and on the one where it does not.

Arms: dflt (believes 4.0), oracle_cfg (believes the truth), selfcal (believes
4.0, then bounds it from what the body shows / withholds).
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
BANDS = {"A": 900_000, "B": 910_000}
if os.environ.get("SENSE_BANDS"):
    _a, _b = [int(x) for x in os.environ["SENSE_BANDS"].split(",")]
    BANDS = {"A": _a, "B": _b}
OUT = os.environ.get("SENSE_OUT", "results/l2real_sense.json")
N = 400
ARMS = ("dflt", "oracle_cfg", "selfcal")


def run_episode(task):
    arm, kind, seed = task
    cfg = transfer_world(kind, seed)
    prior = 4.0 if arm == "selfcal" else (None if arm == "oracle_cfg" else 4.0)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=prior,
                           cal_sense=(arm == "selfcal"))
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
    return steps, float(agent.sensor_r)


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
    workers = int(os.environ.get("RADIUS_WORKERS", "8"))
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "families": {}, "P": {}}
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
        blk = out["families"].setdefault(kind, {}).setdefault(band, {})
        blk[arm] = {"alive": float(np.mean([s >= HORIZON for s in steps])),
                    "mean_steps": float(np.mean(steps)),
                    "sensor_mean": float(np.mean([r[1] for r in rows])),
                    "steps": steps}

    judgments = {}
    for kind, truth in FAMILIES:
        per = {}
        for band in BANDS:
            b = out["families"][kind][band]
            b["oracle_minus_dflt"] = paired(b["oracle_cfg"]["steps"], b["dflt"]["steps"])
            b["selfcal_minus_dflt"] = paired(b["selfcal"]["steps"], b["dflt"]["steps"])
            b["selfcal_minus_oracle"] = paired(b["selfcal"]["steps"], b["oracle_cfg"]["steps"])
            per[band] = {
                "headroom": (b["oracle_minus_dflt"]["delta_alive"] >= 0.05
                             and b["oracle_minus_dflt"]["ci"][0] > 0),
                "noninferior": b["selfcal_minus_oracle"]["ci"][0] > -15.0,
                "beats_prior": b["selfcal_minus_dflt"]["ci"][0] > 0.0,
                "sense_err": abs(b["selfcal"]["sensor_mean"] - truth),
            }
        judgments[kind] = {
            "has_headroom_both_bands": all(v["headroom"] for v in per.values()),
            "noninferior": all(v["noninferior"] for v in per.values()),
            "beats_prior": all(v["beats_prior"] for v in per.values()),
            "sense_err_le_0.5": all(v["sense_err"] <= 0.5 for v in per.values()),
            "per_band": per,
        }
    out["P"] = judgments

    for kind, truth in FAMILIES:
        print("==", kind, "truth", truth, flush=True)
        for band in BANDS:
            b = out["families"][kind][band]
            print("  [%s] dflt %.3f oracle %.3f selfcal %.3f (sensor %.2f) | o-d %+.3f %+.1f[%+.1f,%+.1f] | "
                  "s-o %+.3f %+.1f[%+.1f,%+.1f] | s-d %+.3f %+.1f[%+.1f,%+.1f]" % (
                      band, b["dflt"]["alive"], b["oracle_cfg"]["alive"], b["selfcal"]["alive"],
                      b["selfcal"]["sensor_mean"],
                      b["oracle_minus_dflt"]["delta_alive"], b["oracle_minus_dflt"]["mean"],
                      b["oracle_minus_dflt"]["ci"][0], b["oracle_minus_dflt"]["ci"][1],
                      b["selfcal_minus_oracle"]["delta_alive"], b["selfcal_minus_oracle"]["mean"],
                      b["selfcal_minus_oracle"]["ci"][0], b["selfcal_minus_oracle"]["ci"][1],
                      b["selfcal_minus_dflt"]["delta_alive"], b["selfcal_minus_dflt"]["mean"],
                      b["selfcal_minus_dflt"]["ci"][0], b["selfcal_minus_dflt"]["ci"][1]), flush=True)
        print("   ->", {k: v for k, v in judgments[kind].items() if k != "per_band"}, flush=True)

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
