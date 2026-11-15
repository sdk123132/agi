"""docs/128 — step-fit estimator for the body's reach.

docs/127 closed with one concrete defect: the measured reach stops below the
truth (0.90-0.92 vs 1.00) and costs 1.5-2.2pp. docs/128's first attempt (finer
probe step, midpoint estimate) made it worse or kept it the same, because the
real limit is not arithmetic: the observed distance is noisy (+-0.2), so
"widest confirmed success" is a biased statistic.

This script tests the estimator that matches the noise model: fit a step
function r * 1[d <= r] to all attributable attempts by minimising
misclassifications, ties to the larger threshold (over-reach costs 0.4,
under-reach costs a life).

  fit35   step-fit, narrow probe band (same band as docs/126)
  fitall  step-fit, probe any distance not yet ruled out

Reference arms (dflt / oracle_cfg / lo35) come from results/l2real_radius.json,
so every comparison is paired world-by-world.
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
DEFAULT_THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
                 "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
FAMILIES = ["reach_tight", "same_density", "reach_wide"]
BANDS = {"reg": 720_000, "ind": 760_000}
N = 400
VARIANTS = {"fit35": (False,), "fitall": (True,)}


def run_episode(task):
    arm, kind, seed = task
    (probe_all,) = VARIANTS[arm]
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(DEFAULT_THETA),
                           self_calibrate=True, reach_mode="fit",
                           probe_all=probe_all)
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
    return steps, float(agent.reach_value()), len(agent.attempts)


def paired(a, b):
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    rng = np.random.default_rng(20261105)
    idx = rng.integers(0, len(d), size=(20000, len(d)))
    means = d[idx].mean(axis=1)
    alive = (np.asarray(a) >= HORIZON).mean() - (np.asarray(b) >= HORIZON).mean()
    return {"delta_alive": float(alive), "mean": float(d.mean()),
            "ci": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))],
            "wins": int((d > 0).sum()), "losses": int((d < 0).sum())}


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "8"))
    ref = json.load(open("results/l2real_radius.json", encoding="utf-8"))
    out = {"horizon": HORIZON, "variants": {k: list(v) for k, v in VARIANTS.items()}, "families": {}}

    # V0 regression guard: flag off must still reproduce docs/125's baseline row
    z = np.load("results/l2real_exhaustive_reg_same_density.npz")["mat"]
    mine = []
    for i in range(60):
        cfg = transfer_world("same_density", 720_000 + i)
        env = ViabilityEnv(cfg)
        ag = CuriosityAgent(cfg, plan=True, theta=dict(DEFAULT_THETA))
        ag.reset()
        ob = env.reset()
        n = 0
        for _ in range(HORIZON):
            if not ob.alive:
                break
            act = ag.act(ob)
            r = env.step(act)
            ag.learn_step(act, r.info, r.observation)
            ob = r.observation
            n += 1
        mine.append(n)
    print("V0 default bit-identical (60 worlds):", z[2640][:60].tolist() == mine, flush=True)

    tasks, index = [], []
    for band, base in BANDS.items():
        for kind in FAMILIES:
            for arm in VARIANTS:
                start = len(tasks)
                tasks += [(arm, kind, base + i) for i in range(N)]
                index.append((band, kind, arm, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    for band, kind, arm, start in index:
        rows = res[start:start + N]
        steps = [r[0] for r in rows]
        blk = out["families"].setdefault(kind, {}).setdefault(band, {})
        rb = ref["families"][kind][band]
        blk[arm] = {
            "alive": float(np.mean([s >= HORIZON for s in steps])),
            "mean_steps": float(np.mean(steps)),
            "reach_mean": float(np.mean([r[1] for r in rows])),
            "attempts_mean": float(np.mean([r[2] for r in rows])),
            "vs_dflt": paired(steps, rb["dflt"]["steps"]),
            "vs_oracle": paired(steps, rb["oracle_cfg"]["steps"]),
            "steps": steps,
        }

    for kind in FAMILIES:
        print("==", kind, flush=True)
        for band in BANDS:
            blk = out["families"][kind][band]
            rb = ref["families"][kind][band]
            line = "  [%s] dflt %.3f oracle %.3f | " % (band, rb["dflt"]["alive"],
                                                        rb["oracle_cfg"]["alive"])
            for arm in VARIANTS:
                v = blk[arm]
                line += "%s %.3f (vO %+.3f %+.1f[%+.1f,%+.1f] reach %.2f att %d) " % (
                    arm, v["alive"], v["vs_oracle"]["delta_alive"], v["vs_oracle"]["mean"],
                    v["vs_oracle"]["ci"][0], v["vs_oracle"]["ci"][1],
                    v["reach_mean"], v["attempts_mean"])
            print(line, flush=True)

    with open("results/l2real_radius3.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_radius3.json")


if __name__ == "__main__":
    main()
