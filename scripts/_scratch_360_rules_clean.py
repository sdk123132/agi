"""docs/360 remote: drop the always-true rule (r2) and test what is left.

r2 fires ~4,838 times because rho_hat*100 is ~1.5 in this world, so its threshold 3.0
is always satisfied - the table degenerates to 'always chain'. Arms, all with
unmatched -> hand-written (docs/359 fix):

  empty          : plan_hook=None
  r1_only        : energy_frac < 0.25 -> frontier
  r1_r3          : + no-frontier -> chain

2 blocks x 16 seeds x 4 scales x 3 arms = 384 lives.

output: results/axisB_rules_clean_20261109.json
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILY = "sparse_short6"
BLOCKS = {"B40": 949_140, "B60": 949_160}
N = 16
SCALES = [0.6, 0.8, 1.0, 1.2]
ARMS = {
    "empty": (),
    "r1_only": ("r1_low_energy_go_frontier",),
    "r1_r3": ("r1_low_energy_go_frontier", "r3_no_frontier_hold_chain"),
}
RULES = {
    "r1_low_energy_go_frontier": ("energy_frac", "lt", 0.25, 1.0),
    "r3_no_frontier_hold_chain": ("log1p_frontier", "lt", 0.6931, -1.0),
}


def features(agent, energy):
    n_res = max(1, getattr(agent, "n_resources", 1))
    return {"energy_frac": energy / max(1e-9, agent.cfg.max_energy),
            "rho_hat_x100": agent.rho_hat() * 100.0,
            "log1p_frontier": math.log1p(len(agent.frontier)),
            "time_frac": agent.t / HORIZON,
            "discovered_frac": agent.discovered / n_res}


def life(args):
    arm, seed, scale = args
    active = ARMS[arm]
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    hits = {}
    st = {"e": cfg.initial_energy}

    def hook(chain_value, front_value, agent):
        f = features(agent, st["e"])
        for rid in active:
            feat, op, val, logit = RULES[rid]
            v = f[feat]
            if (v < val) if op == "lt" else (v > val):
                hits[rid] = hits.get(rid, 0) + 1
                return logit
        hits["no_opinion"] = hits.get("no_opinion", 0) + 1
        return None

    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True,
                           plan_hook=None if not active else hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        st["e"] = obs.energy
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"arm": arm, "seed": seed, "scale": scale,
            "alive": int(steps >= HORIZON), "hits": hits}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisB_rules_clean_20261109.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(arm, base + i, sc) for base in BLOCKS.values()
             for i in range(N) for sc in SCALES for arm in ARMS]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    idx = {(r["arm"], r["seed"], r["scale"]): r["alive"] for r in rows}
    out = {"registry": "docs/360", "arms": {}, "lives": len(tasks)}
    rng = np.random.default_rng(20261109)
    for arm in ("r1_only", "r1_r3"):
        pairs, per_block = [], {}
        for tag, base in BLOCKS.items():
            pb = [idx[(arm, base + i, sc)] - idx[("empty", base + i, sc)]
                  for i in range(N) for sc in SCALES]
            per_block[tag] = float(np.mean(pb))
            pairs += pb
        a = np.array(pairs)
        boots = a[rng.integers(0, len(a), size=(2000, len(a)))].mean(axis=1)
        ci = [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))]
        hits = {}
        for r in rows:
            if r["arm"] == arm:
                for k, v in r["hits"].items():
                    hits[k] = hits.get(k, 0) + v
        out["arms"][arm] = {"delta": float(a.mean()), "ci": ci, "per_block": per_block,
                            "hits": hits,
                            "better": bool(a.mean() > 0 and ci[0] > 0),
                            "worse": bool(a.mean() < 0 and ci[1] < 0)}
    sc = {"n": len(SCALES)}
    out["arms"]["empty"] = {"delta": 0.0, "ci": [0.0, 0.0], "scales": sc}
    out["seconds"] = round(time.time() - t0, 1)
    json.dump(out, open(out_path, "w", encoding="utf-8"))
    for arm in ("r1_only", "r1_r3"):
        v = out["arms"][arm]
        print(arm, "delta %.3f ci %s better=%s worse=%s" % (
            v["delta"], [round(x, 3) for x in v["ci"]], v["better"], v["worse"]), v["hits"])
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
