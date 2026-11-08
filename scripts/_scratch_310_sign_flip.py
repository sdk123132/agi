"""docs/310: is the band-to-band sign flip world heterogeneity or sampling noise?

Bands are contiguous seed blocks (A 949100-949299, B 949600-949799). Permute the 400
seeds' band labels 2000 times and compare |E1_A - E1_B| against the null, per
(wiring, family). Also report pooled 400-seed E1/E2/E3.

Frozen: 2 wirings x 2 families x 2 bands x 200 seeds x 3 arms = 4800 lives;
exchangeable iff permutation p >= 0.05.

output: results/sign_flip_exchangeability_20261108.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA, W, features, train_source
from scripts.neural_carrier import NeuralCarrier, _unpack
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

WIRINGS = ["W2", "W3"]
FAMILIES = ["sense_long", "sparse_short6"]
BANDS = {"A": (949_100, 949_300), "B": (949_600, 949_800)}
N = 200
PERM = 2000


def raw_output(theta, x):
    w1, b1, w2, b2, w3, b3 = _unpack(theta)
    h1 = np.tanh(w1 @ x + b1)
    h2 = np.tanh(w2 @ h1 + b2)
    return float(w3 @ h2 + b3[0])


def make_hook(wiring, carrier, neutral, box):
    def hook(new_cells, steps, dist, agent, energy):
        x = features(new_cells, steps, dist, agent, energy)
        box["x"] = x
        box["hit"] = True
        z = 0.0 if neutral else raw_output(carrier.theta, x)
        h = float(new_cells) * float(agent.rho_hat())
        return h * (1.0 + math.tanh(z)) if wiring == "W2" else h * math.exp(z)

    return hook


def run_life(wiring, carrier, cfg, neutral=False, learn=True):
    box = {}
    hook = make_hook(wiring, carrier, neutral, box)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps, pending, meals50 = 0, None, None
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        meals = agent.census.get("forage", 0)
        if box.pop("hit", False) and pending is None:
            pending = (box["x"], steps, meals)
        if pending is not None and steps - pending[1] >= W:
            if learn:
                carrier.train_step(pending[0], meals - pending[2], W)
            pending = None
        if steps == 50:
            meals50 = meals
    return {"alive": 1 if steps >= HORIZON else 0,
            "meals50": float(meals50 if meals50 is not None else agent.census.get("forage", 0))}


def task(args):
    wiring, family, seed, arm, snapshot = args
    cfg = transfer_world(family, seed)
    if arm == "transfer":
        return run_life(wiring, NeuralCarrier.from_snapshot(snapshot, lr=0.01), cfg, False, True)
    if arm == "scratch":
        return run_life(wiring, NeuralCarrier(seed=7, lr=0.01), cfg, False, True)
    return run_life(wiring, NeuralCarrier.from_snapshot(snapshot, lr=0.0), cfg, True, False)


def boot_ci(a, b, seed=20261108):
    d = np.asarray(a, float) - np.asarray(b, float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(20000, len(d)))
    means = d[idx].mean(axis=1)
    return {"delta": float(d.mean()),
            "ci": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]}


def main() -> int:
    out_path = "results/sign_flip_exchangeability_20261108.json"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    snapshot = train_source().snapshot()
    print("source trained", flush=True)

    tasks, idx = [], []
    for wiring in WIRINGS:
        for family in FAMILIES:
            for band, (lo, hi) in BANDS.items():
                for arm in ("transfer", "scratch", "neutral"):
                    s = len(tasks)
                    tasks += [(wiring, family, sd, arm, snapshot) for sd in range(lo, hi)]
                    idx.append((wiring, family, band, arm, s))
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("FLIP_WORKERS", "6"))) as pool:
        res = pool.map(task, tasks, chunksize=64)

    cells = {}
    for wiring, family, band, arm, s in idx:
        cells.setdefault((wiring, family, band), {})[arm] = res[s:s + N]

    out_cells, tests = {}, {}
    rng = np.random.default_rng(20261108)
    for wiring in WIRINGS:
        for family in FAMILIES:
            tr_a = np.array([r["alive"] for r in cells[(wiring, family, "A")]["transfer"]])
            sc_a = np.array([r["alive"] for r in cells[(wiring, family, "A")]["scratch"]])
            tr_b = np.array([r["alive"] for r in cells[(wiring, family, "B")]["transfer"]])
            sc_b = np.array([r["alive"] for r in cells[(wiring, family, "B")]["scratch"]])
            e1_a = (tr_a.mean() - sc_a.mean()) * 100
            e1_b = (tr_b.mean() - sc_b.mean()) * 100
            obs = abs(e1_a - e1_b)

            pooled_tr = np.concatenate([tr_a, tr_b])
            pooled_sc = np.concatenate([sc_a, sc_b])
            null = np.empty(PERM)
            for k in range(PERM):
                perm = rng.permutation(2 * N)
                i1, i2 = perm[:N], perm[N:]
                na = (pooled_tr[i1].mean() - pooled_sc[i1].mean()) * 100
                nb = (pooled_tr[i2].mean() - pooled_sc[i2].mean()) * 100
                null[k] = abs(na - nb)
            p = float((null >= obs).mean())

            m50_tr = [r["meals50"] for r in cells[(wiring, family, "A")]["transfer"]] + \
                     [r["meals50"] for r in cells[(wiring, family, "B")]["transfer"]]
            m50_sc = [r["meals50"] for r in cells[(wiring, family, "A")]["scratch"]] + \
                     [r["meals50"] for r in cells[(wiring, family, "B")]["scratch"]]
            ne_all = [r["alive"] for r in cells[(wiring, family, "A")]["neutral"]] + \
                     [r["alive"] for r in cells[(wiring, family, "B")]["neutral"]]
            key = f"{wiring}|{family}"
            tests[key] = {"E1_A_pp": float(e1_a), "E1_B_pp": float(e1_b),
                          "observed_gap_pp": float(obs), "perm_p": p,
                          "exchangeable": p >= 0.05,
                          "E1_pooled_pp": float((pooled_tr.mean() - pooled_sc.mean()) * 100),
                          "E2_pooled": boot_ci(m50_tr, m50_sc),
                          "E3_pooled_pp": float((pooled_tr.mean() - np.mean(ne_all)) * 100)}

    out = {"registry": "docs/310",
           "design": {"wirings": WIRINGS, "families": FAMILIES,
                      "bands": {k: list(v) for k, v in BANDS.items()},
                      "n_per_band": N, "lives": len(tasks), "permutations": PERM},
           "tests": tests,
           "seconds": round(time.time() - t0, 1)}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)

    for k, t in tests.items():
        print(k, "E1 A/B", round(t["E1_A_pp"], 2), round(t["E1_B_pp"], 2),
              "gap", round(t["observed_gap_pp"], 2), "p", round(t["perm_p"], 3),
              "pooled E1", round(t["E1_pooled_pp"], 2),
              "E2", round(t["E2_pooled"]["delta"], 3),
              [round(x, 2) for x in t["E2_pooled"]["ci"]],
              "E3", round(t["E3_pooled_pp"], 2))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
