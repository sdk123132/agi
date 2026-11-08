"""docs/362 remote: P3 on the second family (sense_long), with a saturation guard.

2 blocks x 32 seeds x 4 scales x 2 arms = 512 lives. Records action sequences so the
device guard (>=10% lives differ between arms) can be checked.

output: results/p3_senselong_20261109.json
"""
from __future__ import annotations

import dataclasses
import json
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

FAMILY = "sense_long"
BLOCKS = {"E1": 949_220, "E2": 949_260}
N = 32
SCALES = [0.6, 0.8, 1.0, 1.2]
ARMS = {"P0": False, "P3": True}


def life(args):
    arm, seed, scale = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, plan_full_lo=ARMS[arm])
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    acts = []
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        acts.append((a.kind.value, round(a.dx, 4), round(a.dy, 4)))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"arm": arm, "seed": seed, "scale": scale, "alive": int(steps >= HORIZON),
            "alive_flag": steps >= HORIZON, "acts": acts}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "p3_senselong_20261109.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(arm, base + i, sc) for base in BLOCKS.values()
             for i in range(N) for sc in SCALES for arm in ARMS]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=16)

    idx = {(r["arm"], r["seed"], r["scale"]): r for r in rows}
    out = {"registry": "docs/362", "family": FAMILY, "blocks": {}, "lives": len(tasks)}
    allp = []
    for tag, base in BLOCKS.items():
        p0 = [idx[("P0", base + i, sc)] for i in range(N) for sc in SCALES]
        p3 = [idx[("P3", base + i, sc)] for i in range(N) for sc in SCALES]
        sat = float(np.mean([r["alive"] for r in p0]))
        diff = sum(1 for a, b in zip(p0, p3) if a["acts"] != b["acts"]) / len(p0)
        pairs = [b["alive"] - a["alive"] for a, b in zip(p0, p3)]
        out["blocks"][tag] = {"p0": sat, "p3": float(np.mean([r["alive"] for r in p3])),
                              "delta": float(np.mean(pairs)), "pairs": len(pairs),
                              "action_diff_rate": diff,
                              "saturated": bool(sat >= 0.90)}
        if sat < 0.90:
            allp += pairs
    if allp:
        a = np.array(allp)
        rng = np.random.default_rng(20261109)
        boots = a[rng.integers(0, len(a), size=(4000, len(a)))].mean(axis=1)
        ci = [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))]
        out["delta"] = float(a.mean())
        out["ci"] = ci
        out["pairs_used"] = len(a)
    else:
        out["delta"] = None
        out["ci"] = None
        out["pairs_used"] = 0
    out["action_diff_ok"] = all(v["action_diff_rate"] >= 0.10 for v in out["blocks"].values())
    out["verdict"] = {
        "G0_all_saturated": bool(all(v["saturated"] for v in out["blocks"].values())),
        "G1_device": bool(out["action_diff_ok"]),
        "R1_same_direction": bool(allp and all(v["delta"] > 0 for v in out["blocks"].values()
                                               if not v["saturated"])),
        "R2_lower_above_zero": bool(allp and out["ci"] and out["ci"][0] > 0),
        "R3_magnitude_0.05": bool(allp and out["delta"] is not None and out["delta"] >= 0.05),
    }
    out["seconds"] = round(time.time() - t0, 1)
    json.dump(out, open(out_path, "w", encoding="utf-8"))
    for tag, v in out["blocks"].items():
        print(tag, "P0 %.3f P3 %.3f delta %.3f actdiff %.3f sat %s" % (
            v["p0"], v["p3"], v["delta"], v["action_diff_rate"], v["saturated"]))
    print("pooled", out["delta"], out["ci"], "verdict", out["verdict"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
