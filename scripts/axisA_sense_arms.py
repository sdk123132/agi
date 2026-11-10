"""docs/619: sense_long gets its remaining frozen-grammar arms tested.

Five arms on one fresh 24-block band: value (baseline), cells (the known no-op),
nearest (continuity with docs/606), and the two untested ones, farthest:0.10 and
safe.  A structural arm is only admissible if it also moves the action stream
(device gate >= 0.10), because a no-op cannot carry a mechanism.

output: results/axisA_sense_farthest_safe_20261118.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import sys
import time
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BAND, BLOCKS, SEEDS = 1327900, 24, 8
ARMS = {"value": ("value", 0.0), "cells": ("cells", 0.0),
        "nearest": ("nearest", 0.10), "farthest": ("farthest", 0.10),
        "safe": ("safe", 0.0)}
TEST = ["farthest", "safe"]
DEVICE_MIN = 0.10


def run(seed, pick, margin):
    cfg = transfer_world("sense_long", seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    if pick != "value":
        kw.update(frontier_pick=pick, pick_margin=margin)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    seq, steps, meals = [], 0, 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        seq.append(a.kind.value)
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
    return int(steps >= HORIZON), "".join(x[0] for x in seq), meals, steps


def cell(args):
    band, b, s = args
    out = {k: run(band + 100 * b + s, p, m) for k, (p, m) in ARMS.items()}
    return {"block": b, "seed": s,
            "alive": {k: v[0] for k, v in out.items()},
            "seq": {k: v[1] for k, v in out.items()},
            "meals": {k: v[2] for k, v in out.items()},
            "steps": {k: v[3] for k, v in out.items()}}


def stat(d, label):
    n = len(d)
    mean = float(sum(d) / n)
    sd = float((sum((x - mean) ** 2 for x in d) / (n - 1)) ** 0.5)
    se = sd / (n ** 0.5)
    return {"label": label, "n": n, "mean": round(mean, 4), "sd": round(sd, 4),
            "ci95": [round(mean - 2.069 * se, 4), round(mean + 2.069 * se, 4)],
            "mde": round(2.069 * se, 4),
            "positive": int(sum(x > 0 for x in d)),
            "negative": int(sum(x < 0 for x in d)),
            "tie": int(sum(x == 0 for x in d))}


def verdict(st, device_ok, blocks):
    if not device_ok:
        return "空操作"
    if blocks >= 6:
        if st["ci95"][0] > 0 and st["mean"] >= st["mde"]:
            return "显著优于"
        if st["ci95"][1] < 0 and abs(st["mean"]) >= st["mde"]:
            return "显著劣于"
        if abs(st["mean"]) < st["mde"]:
            return "低于可判门"
    return "不可判"


def diffrate(a, b):
    n = min(len(a), len(b))
    return (sum(1 for i in range(n) if a[i] != b[i]) / n) if n else 0.0


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--band", type=int, default=BAND)
    ap.add_argument("--blocks", type=int, default=BLOCKS)
    ap.add_argument("--out", default="axisA_sense_farthest_safe_20261118.json")
    args = ap.parse_args()
    band, blocks = int(args.band), int(args.blocks)
    out_path = os.path.join(ROOT, "results", args.out)
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(band, b, s) for b in range(blocks) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    blocks = sorted({r["block"] for r in rows})
    per = {b: {k: sum(r["alive"][k] for r in rows if r["block"] == b)
               / max(1, len([r for r in rows if r["block"] == b])) for k in ARMS}
           for b in blocks}
    out = {"registry": "docs/619", "family": "sense_long", "band": band,
           "blocks": BLOCKS, "seeds": SEEDS, "arms": list(ARMS),
           "lives": len(rows) * len(ARMS), "seconds": round(time.time() - t0, 1),
           "survival": {k: round(sum(per[b][k] for b in blocks) / len(blocks), 4) for k in ARMS},
           "device": {}, "deltas": {}}
    for k in ARMS:
        out["device"][k] = round(sum(diffrate(r["seq"]["value"], r["seq"][k])
                                        for r in rows) / len(rows), 4)
    for k in ARMS:
        if k == "value":
            continue
        st = stat([per[b][k] - per[b]["value"] for b in blocks], "%s-value" % k)
        out["deltas"][k] = {"effect": st,
                            "device_ok": out["device"][k] >= DEVICE_MIN,
                            "verdict": verdict(st, out["device"][k] >= DEVICE_MIN, len(blocks))}
    out["seed_rows"] = [{"block": r["block"], "seed": r["seed"],
                         **{"alive_" + k: r["alive"][k] for k in ARMS},
                         **{"meals_" + k: r["meals"][k] for k in ARMS}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
    print(json.dumps({"survival": out["survival"], "device": out["device"],
                      "deltas": {k: {"mean": v["effect"]["mean"],
                                     "ci": v["effect"]["ci95"],
                                     "mde": v["effect"]["mde"],
                                     "pos": v["effect"]["positive"],
                                     "device_ok": v["device_ok"],
                                     "verdict": v["verdict"]} for k, v in out["deltas"].items()},
                      "seconds": out["seconds"]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
