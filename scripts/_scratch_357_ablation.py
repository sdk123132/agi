"""docs/357 remote: single-rule ablation of the axis-B v0 table.

Arms: rules_v0 / rules_no_r2 / rules_no_r1 / empty(plan_hook=None).
2 blocks x 16 seeds x 4 scales x 4 arms = 512 lives.

output: results/axisB_ablation_20261109.json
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
RULESET = json.loads(open(os.path.join(ROOT, "configs", "rules_axisB_v0.json"), encoding="utf-8").read())
VARIANTS = {
    "rules_v0": set(),
    "rules_no_r2": {"r2_sparse_world_hold_chain"},
    "rules_no_r1": {"r1_low_energy_go_frontier"},
    "empty": None,
}


def features(agent, energy):
    n_res = max(1, getattr(agent, "n_resources", 1))
    return {
        "energy_frac": energy / max(1e-9, agent.cfg.max_energy),
        "rho_hat_x100": agent.rho_hat() * 100.0,
        "log1p_frontier": math.log1p(len(agent.frontier)),
        "time_frac": agent.t / HORIZON,
        "discovered_frac": agent.discovered / n_res,
    }


def decide(f, disabled, hits):
    for r in RULESET["rules"]:
        if r["id"] in disabled:
            continue
        w = r["when"]
        v = f.get(w["feature"])
        if v is None:
            continue
        ok = (v < w["value"]) if w["op"] == "lt" else (v > w["value"])
        if ok:
            hits[r["id"]] = hits.get(r["id"], 0) + 1
            return 1.0 if r["then"]["prefer"] == "frontier" else -1.0
    hits["default"] = hits.get("default", 0) + 1
    return 1.0 if RULESET["default"]["prefer"] == "frontier" else -1.0


def life(args):
    arm, seed, scale = args
    disabled = VARIANTS[arm]
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    hits = {}
    state = {"energy": cfg.initial_energy}

    def plan_hook(chain_value, front_value, agent):
        return decide(features(agent, state["energy"]), disabled or set(), hits)

    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True,
                           plan_hook=None if disabled is None else plan_hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        state["energy"] = obs.energy
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"arm": arm, "seed": seed, "scale": scale,
            "alive": int(steps >= HORIZON), "hits": hits}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisB_ablation_20261109.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(arm, base + i, sc) for base in BLOCKS.values()
             for i in range(N) for sc in SCALES for arm in VARIANTS]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    idx = {(r["arm"], r["seed"], r["scale"]): r["alive"] for r in rows}
    out = {"registry": "docs/357", "variants": {}, "lives": len(tasks)}
    rng = np.random.default_rng(20261109)
    for arm in ("rules_v0", "rules_no_r2", "rules_no_r1"):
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
        out["variants"][arm] = {"delta": float(a.mean()), "ci": ci,
                                "per_block": per_block, "hits": hits,
                                "better": bool(a.mean() > 0 and ci[0] > 0),
                                "worse": bool(a.mean() < 0 and ci[1] < 0)}
    base_hits = {}
    out["variants"]["empty"] = {"delta": 0.0, "ci": [0.0, 0.0], "hits": {}}
    out["seconds"] = round(time.time() - t0, 1)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    for arm in ("rules_v0", "rules_no_r2", "rules_no_r1"):
        v = out["variants"][arm]
        print(arm, "delta %.3f ci %s better=%s worse=%s" % (
            v["delta"], [round(x, 3) for x in v["ci"]], v["better"], v["worse"]),
            {k: v2 for k, v2 in v["hits"].items()})
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
