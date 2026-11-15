"""docs/134 — BOTH body constants wrong at once: do the two loops interfere?

Separately registered: reach (docs/129, fit35) and stride (docs/133, cal_stride)
each recover the value that privileged knowledge provides. This runs them in the
same life for the first time, on a family where both priors are wrong in
opposite directions:

    interaction_radius 1.4  (prior 0.6 -> too small by 57%)
    max_move_distance  0.7  (prior 1.0 -> too large by 43%)

Arms: dflt (both priors fixed), oracle_cfg (both truths), selfcal (both loops).
Fresh bands 850000 / 860000, n=400 each.

Interference is the question: the stride probe asks for LONGER steps, which
changes where the body lands relative to resources - and the reach measurement
needs to be standing near a charged resource at a known distance. If the joint
arm loses survival relative to the sum of its parts, that is interference.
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
FAMILY = os.environ.get("JOINT_FAMILY", "both_wrong")
BANDS = {"A": 850_000, "B": 860_000}
if os.environ.get("JOINT_BANDS"):
    _a, _b = [int(x) for x in os.environ["JOINT_BANDS"].split(",")]
    BANDS = {"A": _a, "B": _b}
OUT = os.environ.get("JOINT_OUT", "results/l2real_joint.json")
N = 400
ARMS = ("dflt", "oracle_cfg", "selfcal", "reach_only", "stride_only")


def run_episode(task):
    arm, seed = task
    cfg = transfer_world(FAMILY, seed)
    theta = dict(THETA)
    if arm == "oracle_cfg":
        theta["forage_est"] = float(cfg.interaction_radius)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(
        cfg, plan=True, theta=theta,
        self_calibrate=arm in ("selfcal", "reach_only"),
        reach_mode="fit",
        cal_stride=arm in ("selfcal", "stride_only"),
        stride_prior=None if arm == "oracle_cfg" else 1.0,
    )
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
    return (steps, float(agent.reach_value()), float(agent.stride),
            len(agent.attempts), agent.stride_measured is not None)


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
    out = {"horizon": HORIZON, "bands": BANDS, "family": FAMILY, "n": N, "bands_data": {}}
    tasks, index = [], []
    for band, base in BANDS.items():
        for arm in ARMS:
            start = len(tasks)
            tasks += [(arm, base + i) for i in range(N)]
            index.append((band, arm, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    for band, arm, start in index:
        rows = res[start:start + N]
        steps = [r[0] for r in rows]
        blk = out["bands_data"].setdefault(band, {})
        blk[arm] = {"alive": float(np.mean([s >= HORIZON for s in steps])),
                    "mean_steps": float(np.mean(steps)),
                    "reach_mean": float(np.mean([r[1] for r in rows])),
                    "stride_mean": float(np.mean([r[2] for r in rows])),
                    "attempts_mean": float(np.mean([r[3] for r in rows])),
                    "stride_measured": float(np.mean([r[4] for r in rows])),
                    "steps": steps}

    for band in BANDS:
        b = out["bands_data"][band]
        for arm in ARMS:
            if arm == "dflt":
                continue
            b[arm + "_vs_dflt"] = paired(b[arm]["steps"], b["dflt"]["steps"])
            b[arm + "_vs_oracle"] = paired(b[arm]["steps"], b["oracle_cfg"]["steps"])
        print("==", band, flush=True)
        for arm in ARMS:
            v = b[arm]
            line = "  %-12s alive %.3f steps %.1f | reach %.2f stride %.2f att %.0f meas %.2f" % (
                arm, v["alive"], v["mean_steps"], v["reach_mean"], v["stride_mean"],
                v["attempts_mean"], v["stride_measured"])
            if arm != "dflt":
                d1 = b[arm + "_vs_dflt"]
                d2 = b[arm + "_vs_oracle"]
                line += "  | d-dflt %+.3f %+.1f[%+.1f,%+.1f] | d-oracle %+.3f %+.1f[%+.1f,%+.1f]" % (
                    d1["delta_alive"], d1["mean"], d1["ci"][0], d1["ci"][1],
                    d2["delta_alive"], d2["mean"], d2["ci"][0], d2["ci"][1])
            print(line, flush=True)

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
