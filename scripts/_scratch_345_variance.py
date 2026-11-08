"""docs/345 remote: segment variance and minimum detectable difference (MDD).

2 policies x 8 segments x 4 scales x 16 lives = 1024 lives, seed block +40..+55.

output: results/axisA_variance_20261109.json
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
SEGMENTS = [(949100 + 50 * i, 50) for i in range(4)] + [(949600 + 50 * i, 50) for i in range(4)]
SCALES = [0.6, 0.8, 1.0, 1.2]
LIVES = 16
SEED_OFFSET = 40
POLICIES = {"P0": False, "P3": True}
T3 = 3.182446


def life(args):
    nm, seg, scale, seed = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, plan_full_lo=POLICIES[nm])
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"policy": nm, "segment": seg, "scale": scale, "seed": seed,
            "alive": int(steps >= HORIZON)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_variance_20261109.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(nm, si, sc, base + SEED_OFFSET + j) for nm in POLICIES
             for si, (base, n) in enumerate(SEGMENTS) for sc in SCALES for j in range(LIVES)]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=16)

    out = {"registry": "docs/345", "seed_offset": SEED_OFFSET, "lives_per_cell": LIVES,
           "policies": {}}
    for nm in POLICIES:
        sub = [r for r in rows if r["policy"] == nm]
        seg = np.array([np.mean([r["alive"] for r in sub if r["segment"] == si])
                        for si in range(8)])
        sd = float(seg.std(ddof=1))
        train = float(seg[:4].mean())
        held = float(seg[4:].mean())
        rng = np.random.default_rng(20261109)
        boots = seg[:4][rng.integers(0, 4, size=(2000, 4))].mean(axis=1)
        out["policies"][nm] = {"per_segment": [float(x) for x in seg], "sd": sd,
                               "train": train, "heldout": held,
                               "train_ci": [float(np.quantile(boots, 0.025)),
                                            float(np.quantile(boots, 0.975))]}
    p0, p3 = out["policies"]["P0"], out["policies"]["P3"]
    dif = np.array(p3["per_segment"]) - np.array(p0["per_segment"])
    sd_pooled = float(np.sqrt((p0["sd"] ** 2 + p3["sd"] ** 2) / 2))
    mdd = T3 * sd_pooled / math.sqrt(4)
    out["delta_train"] = float(dif[:4].mean())
    out["delta_segments"] = [float(x) for x in dif]
    out["sd_pooled"] = sd_pooled
    out["MDD_train"] = mdd
    out["segments_for_0.02"] = int(math.ceil((T3 * sd_pooled / 0.02) ** 2))
    out["verdict"] = {"V1_mdd_ge_0.05": bool(mdd >= 0.05),
                      "V2_effect_within_noise": bool(abs(out["delta_train"]) < mdd)}
    out["seconds"] = round(time.time() - t0, 1)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    for nm in ("P0", "P3"):
        v = out["policies"][nm]
        print(nm, "train %.3f held %.3f sd %.3f ci %s" % (
            v["train"], v["heldout"], v["sd"], [round(x, 3) for x in v["train_ci"]]))
        print("   seg", [round(x, 3) for x in v["per_segment"]])
    print("delta_train %.3f  MDD %.3f  segs_for_0.02 %d" % (
        out["delta_train"], mdd, out["segments_for_0.02"]))
    print("verdict", out["verdict"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
