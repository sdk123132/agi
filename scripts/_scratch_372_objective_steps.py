"""docs/372 remote: objective swap - survival FRACTION instead of binary survival.

Records steps/300 per life so the metric stops throwing away how long a life lasted.
3 families x 2 blocks x 32 seeds x 4 scales x 2 arms = 1536 lives.

output: results/objective_steps_20261109.json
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

FAMILIES = ["sparse_short6", "sense_long", "sparse_mid"]
BLOCKS = {"K1": 949_220, "K2": 949_400}
N = 32
SCALES = [0.6, 0.8, 1.0, 1.2]
ARMS = {"P0": False, "P3": True}


def life(args):
    fam, arm, seed, scale = args
    cfg = transfer_world(fam, seed)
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
    return {"family": fam, "arm": arm, "seed": seed, "scale": scale,
            "steps": steps, "frac": steps / float(HORIZON), "acts": acts}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "objective_steps_20261109.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(fam, arm, base + i, sc) for fam in FAMILIES for base in BLOCKS.values()
             for i in range(N) for sc in SCALES for arm in ARMS]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=32)

    out = {"registry": "docs/372", "families": {}, "lives": len(tasks)}
    for fam in FAMILIES:
        sub = [r for r in rows if r["family"] == fam]
        idx = {(r["arm"], r["seed"], r["scale"]): r for r in sub}
        blocks, allp = {}, []
        for tag, base in BLOCKS.items():
            p0 = [idx[("P0", base + i, sc)] for i in range(N) for sc in SCALES]
            p3 = [idx[("P3", base + i, sc)] for i in range(N) for sc in SCALES]
            m0 = float(np.mean([r["frac"] for r in p0]))
            diff = sum(1 for a, b in zip(p0, p3) if a["acts"] != b["acts"]) / len(p0)
            pairs = [b["frac"] - a["frac"] for a, b in zip(p0, p3)]
            blocks[tag] = {"p0_frac": m0, "p3_frac": float(np.mean([r["frac"] for r in p3])),
                           "delta": float(np.mean(pairs)), "action_diff_rate": diff,
                           "saturated": bool(m0 >= 0.95)}
            if m0 < 0.95:
                allp += pairs
        rec = {"blocks": blocks, "usable_pairs": len(allp)}
        if allp:
            a = np.array(allp)
            m, sd = float(a.mean()), float(a.std(ddof=1))
            rec.update({"delta": m, "sd": sd, "n_pairs": len(a),
                        "better": bool(m > 0.02 and all(b["delta"] > 0 for b in blocks.values())),
                        "worse": bool(m < -0.02 and all(b["delta"] < 0 for b in blocks.values())),
                        "device_ok": all(b["action_diff_rate"] >= 0.10 for b in blocks.values())})
        else:
            rec.update({"delta": None, "better": False, "worse": False, "device_ok": False})
        out["families"][fam] = rec

    better = [f for f, r in out["families"].items() if r["better"]]
    out["summary"] = {"better": better, "n_better": len(better),
                      "family_dependence_reduced": bool(len(better) >= 2)}
    out["seconds"] = round(time.time() - t0, 1)
    json.dump(out, open(out_path, "w", encoding="utf-8"))
    for fam, r in out["families"].items():
        print(fam, "delta", None if r["delta"] is None else round(r["delta"], 4),
              "better", r["better"], "worse", r["worse"],
              "blocks", {k: round(b["delta"], 4) for k, b in r["blocks"].items()},
              "p0", {k: round(b["p0_frac"], 3) for k, b in r["blocks"].items()})
    print("summary", out["summary"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
