"""docs/368 remote: is plan_min_lo family-independent?

5 families x 2 blocks x 32 seeds x 4 scales x 2 arms = 2560 lives.
Arms: P0 (plan_min_lo=True) vs P1 (plan_min_lo=False).

output: results/plan_minlo_families_20261109.json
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

FAMILIES = ["sparse_short6", "sparse_short", "sparse_mid", "sparse_8", "sense_long"]
BLOCKS = {"H1": 949_220, "H2": 949_300}
N = 32
SCALES = [0.6, 0.8, 1.0, 1.2]
ARMS = {"P0": True, "P1": False}


def life(args):
    fam, arm, seed, scale = args
    cfg = transfer_world(fam, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=ARMS[arm])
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
            "alive": int(steps >= HORIZON), "acts": acts}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "plan_minlo_families_20261109.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(fam, arm, base + i, sc) for fam in FAMILIES for base in BLOCKS.values()
             for i in range(N) for sc in SCALES for arm in ARMS]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=32)

    out = {"registry": "docs/368", "families": {}, "lives": len(tasks)}
    rng = np.random.default_rng(20261109)
    for fam in FAMILIES:
        sub = [r for r in rows if r["family"] == fam]
        idx = {(r["arm"], r["seed"], r["scale"]): r for r in sub}
        blocks, allp = {}, []
        for tag, base in BLOCKS.items():
            p0 = [idx[("P0", base + i, sc)] for i in range(N) for sc in SCALES]
            p1 = [idx[("P1", base + i, sc)] for i in range(N) for sc in SCALES]
            sat = float(np.mean([r["alive"] for r in p0]))
            diff = sum(1 for a, b in zip(p0, p1) if a["acts"] != b["acts"]) / len(p0)
            pairs = [b["alive"] - a["alive"] for a, b in zip(p0, p1)]
            blocks[tag] = {"p0": sat, "p1": float(np.mean([r["alive"] for r in p1])),
                           "delta": float(np.mean(pairs)), "action_diff_rate": diff,
                           "saturated": bool(sat >= 0.90)}
            if sat < 0.90:
                allp += pairs
        rec = {"blocks": blocks, "usable_pairs": len(allp)}
        if allp:
            a = np.array(allp)
            boots = a[rng.integers(0, len(a), size=(4000, len(a)))].mean(axis=1)
            ci = [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))]
            rec.update({"delta": float(a.mean()), "ci": ci,
                        "better": bool(a.mean() > 0 and ci[0] > 0 and a.mean() >= 0.05),
                        "worse": bool(a.mean() < 0 and ci[1] < 0),
                        "device_ok": all(v["action_diff_rate"] >= 0.10 for v in blocks.values())})
        else:
            rec.update({"delta": None, "ci": None, "better": False, "worse": False,
                        "device_ok": False})
        out["families"][fam] = rec

    better = [f for f, r in out["families"].items() if r["better"]]
    worse = [f for f, r in out["families"].items() if r["worse"]]
    out["summary"] = {"better": better, "worse": worse,
                      "family_independent": bool(len(better) >= 3 and not worse)}
    out["seconds"] = round(time.time() - t0, 1)
    json.dump(out, open(out_path, "w", encoding="utf-8"))
    for fam, r in out["families"].items():
        print(fam, "delta", None if r["delta"] is None else round(r["delta"], 3),
              "ci", None if r["ci"] is None else [round(x, 3) for x in r["ci"]],
              "better", r["better"], "worse", r["worse"],
              "blocks", {k: round(b["delta"], 3) for k, b in r["blocks"].items()})
    print("summary", out["summary"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
