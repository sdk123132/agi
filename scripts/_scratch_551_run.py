"""docs/551 runner: replicate the mid6 commitment sign on 33 fresh blocks.

Arms: base (commit_steps=0) vs k3 (commit_steps=3). 528 lives.

output: results/commit_mid6_20261116.json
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

BAND = 1112500
BLOCKS, SEEDS = 33, 8
ARMS = {"base": 0, "k3": 3}
T_CRIT = 2.037


def run(seed, k):
    cfg = transfer_world("sparse_mid6", seed)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, commit_steps=k)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    seq, steps = [], 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        seq.append((a.kind.value, round(a.dx, 4), round(a.dy, 4)))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return int(steps >= HORIZON), seq, int(agent.census.get("commit_hold", 0))


def cell(args):
    blk, seed = args
    out = {a: run(seed, k) for a, k in ARMS.items()}
    return {"block": blk, "seed": seed,
            "alive": {a: out[a][0] for a in ARMS},
            "holds": {a: out[a][2] for a in ARMS},
            "seq": {a: out[a][1] for a in ARMS}}


def stat(d, label):
    n = len(d)
    mean = sum(d) / n
    sd = (sum((x - mean) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / (n ** 0.5)
    return {"label": label, "n": n, "mean": round(mean, 5), "sd": round(sd, 5),
            "t": round(mean / se, 2),
            "ci95": [round(mean - T_CRIT * se, 5), round(mean + T_CRIT * se, 5)],
            "mde": round(T_CRIT * sd / (n ** 0.5), 5),
            "positive": sum(x > 0 for x in d), "negative": sum(x < 0 for x in d),
            "tie": sum(x == 0 for x in d)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "commit_mid6_20261116.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(b, BAND + 100 * b + s) for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    blocks = sorted({r["block"] for r in rows})
    per = {b: {a: sum(r["alive"][a] for r in rows if r["block"] == b)
               / max(1, len([r for r in rows if r["block"] == b])) for a in ARMS}
           for b in blocks}
    d = [per[b]["k3"] - per[b]["base"] for b in blocks]
    dev = sum(sum(1 for i in range(min(len(r["seq"]["base"]), len(r["seq"]["k3"])))
                  if r["seq"]["base"][i] != r["seq"]["k3"][i])
              / max(1, min(len(r["seq"]["base"]), len(r["seq"]["k3"]))) for r in rows) / len(rows)
    out = {"registry": "docs/551", "band": BAND, "blocks": BLOCKS, "arms": ARMS,
           "seconds": round(time.time() - t0, 1), "lives": len(rows) * 2,
           "survival": {a: round(sum(per[b][a] for b in blocks) / len(blocks), 4) for a in ARMS},
           "d_k3": stat(d, "k3-base"),
           "device": {"holds_per_life": {a: round(sum(r["holds"][a] for r in rows) / len(rows), 2)
                                         for a in ARMS},
                      "diff_rate": round(dev, 4)},
           "seed_rows": [{"block": r["block"], "seed": r["seed"],
                          "alive_base": r["alive"]["base"], "alive_k3": r["alive"]["k3"],
                          "holds_k3": r["holds"]["k3"]} for r in rows]}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: out[k] for k in ("survival", "d_k3", "device", "seconds")},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
