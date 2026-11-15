"""docs/136 step 5 — how much of the gap is the early-life transient?

De-confounded result (step 4): with the map-recording channel held at the body
truth, the headroom of "knowing" shrinks to +8.7pp in band A and 0.0pp in B, and
every self-calibrating arm is WORSE than the wrong prior (0.31 vs 0.42 / 0.28 vs
0.41), although its steady estimate (2.43) is close to the truth (2.50).

That is only possible if the cost is the PATH, not the endpoint. This run
switches a prior-4.0 agent to the truth at step 10 / 40 / 80, with the same
body-truth recording channel. It maps the price of being wrong early.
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
BANDS = {"A": 920_000, "B": 925_000}
N = 400
SWITCH = (10, 40, 80)
OUT = os.environ.get("SENSE_OUT", "results/l2real_sense_transient.json")


def run_episode(task):
    switch, seed = task
    cfg = transfer_world("sense_short", seed)
    truth = float(cfg.sensor_radius)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           body_sensor=truth)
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
        if steps >= switch:
            agent.sensor_r = truth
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
    deconf = json.load(open("results/l2real_sense_deconf.json", encoding="utf-8"))
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "switches": SWITCH, "families": {}}
    tasks, index = [], []
    for band, base in BANDS.items():
        for switch in SWITCH:
            start = len(tasks)
            tasks += [(switch, base + i) for i in range(N)]
            index.append((band, switch, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    for band, switch, start in index:
        steps = res[start:start + N]
        b = deconf["families"]["sense_short"][band]
        blk = out["families"].setdefault("sense_short", {}).setdefault(band, {}).setdefault(str(switch), {})
        blk.update({
            "alive": float(np.mean([s >= HORIZON for s in steps])),
            "mean_steps": float(np.mean(steps)),
            "vs_oracle": paired(steps, b["oracle_cfg"]["steps"]),
            "vs_dflt": paired(steps, b["dflt"]["steps"]),
            "vs_freeze120": paired(steps, b["freeze120"]["steps"]),
            "steps": steps,
        })

    for band in BANDS:
        b = deconf["families"]["sense_short"][band]
        print("[%s] dflt %.3f oracle %.3f fit %.3f freeze120 %.3f" % (
            band, b["dflt"]["alive"], b["oracle_cfg"]["alive"],
            b["selfcal_fit"]["alive"], b["freeze120"]["alive"]), flush=True)
        for switch in SWITCH:
            a = out["families"]["sense_short"][band][str(switch)]
            print("   switch@%-3d alive %.3f steps %.1f | vsO %+.3f %+.1f[%+.1f,%+.1f] | vsD %+.3f | vsF %+.3f"
                  % (switch, a["alive"], a["mean_steps"],
                     a["vs_oracle"]["delta_alive"], a["vs_oracle"]["mean"],
                     a["vs_oracle"]["ci"][0], a["vs_oracle"]["ci"][1],
                     a["vs_dflt"]["delta_alive"], a["vs_freeze120"]["delta_alive"]), flush=True)

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
