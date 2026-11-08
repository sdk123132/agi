"""docs/355 remote: axis B v0 - a 3-rule table vs the empty table, block-paired.

The rules live in configs/rules_axisB_v0.json and are evaluated inside plan_hook
(docs/326 slot). Arms: rules vs empty (plan_hook=None). 2 blocks x 16 seeds x 4
scales x 2 arms = 256 lives.

output: results/axisB_rules_v0_20261109.json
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

from scripts.curiosity_exploration import CuriosityAgent, N_CELLS
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILY = "sparse_short6"
BLOCKS = {"B40": 949_140, "B60": 949_160}
N = 16
SCALES = [0.6, 0.8, 1.0, 1.2]
RULESET = json.loads(open(os.path.join(ROOT, "configs", "rules_axisB_v0.json"), encoding="utf-8").read())


def features(agent, energy):
    n_res = max(1, getattr(agent, "n_resources", 1))
    return {
        "energy_frac": energy / max(1e-9, agent.cfg.max_energy),
        "rho_hat_x100": agent.rho_hat() * 100.0,
        "log1p_frontier": math.log1p(len(agent.frontier)),
        "time_frac": agent.t / HORIZON,
        "discovered_frac": agent.discovered / n_res,
    }


def decide(f: dict, hits: dict):
    for r in RULESET["rules"]:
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
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    hits = {}
    state = {"energy": cfg.initial_energy}

    def plan_hook(chain_value, front_value, agent):
        return decide(features(agent, state["energy"]), hits)

    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True,
                           plan_hook=plan_hook if arm == "rules" else None)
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
    out_path = os.path.join(ROOT, "results", "axisB_rules_v0_20261109.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(arm, base + i, sc) for base in BLOCKS.values()
             for i in range(N) for sc in SCALES for arm in ("rules", "empty")]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)

    idx = {(r["arm"], r["seed"], r["scale"]): r["alive"] for r in rows}
    out = {"registry": "docs/355", "ruleset": "axisB_v0", "blocks": {}, "lives": len(tasks)}
    all_pairs = []
    hit_totals = {}
    for r in rows:
        if r["arm"] == "rules":
            for k, v in r["hits"].items():
                hit_totals[k] = hit_totals.get(k, 0) + v
    for tag, base in BLOCKS.items():
        pairs = [idx[("rules", base + i, sc)] - idx[("empty", base + i, sc)]
                 for i in range(N) for sc in SCALES]
        per_scale = {str(sc): float(np.mean([idx[("rules", base + i, sc)] - idx[("empty", base + i, sc)]
                                             for i in range(N)])) for sc in SCALES}
        out["blocks"][tag] = {"delta": float(np.mean(pairs)), "delta_scales": per_scale}
        all_pairs += pairs
    a = np.array(all_pairs)
    rng = np.random.default_rng(20261109)
    boots = a[rng.integers(0, len(a), size=(2000, len(a)))].mean(axis=1)
    ci = [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))]
    out["delta_all"] = float(a.mean())
    out["ci"] = ci
    out["hits"] = hit_totals
    out["verdict"] = {
        "B1_hits": bool(hit_totals and sum(v for k, v in hit_totals.items() if k != "default") > 0),
        "B2_same_direction": bool(out["blocks"]["B40"]["delta"] > 0 and out["blocks"]["B60"]["delta"] > 0),
        "B3_magnitude": bool(out["delta_all"] >= 0.05),
        "B4_ci": bool(ci[0] > 0 or ci[1] < 0),
        "B5_scale_majority": bool(all(sum(1 for v in b["delta_scales"].values() if v > 0) >= 3
                                      for b in out["blocks"].values())),
    }
    out["seconds"] = round(time.time() - t0, 1)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    for tag, b in out["blocks"].items():
        print(tag, "delta %.3f scales %s" % (b["delta"], {k: round(v, 3) for k, v in b["delta_scales"].items()}))
    print("all %.3f ci %s hits %s" % (out["delta_all"], [round(x, 3) for x in ci], hit_totals))
    print("verdict", out["verdict"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
