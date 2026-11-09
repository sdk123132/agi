"""docs/606: 24-block verdict on nearest in sense_long."""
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

BAND, BLOCKS, SEEDS = 1214400, 24, 8
ARMS = {"value": ("value", 0.0), "nearest": ("nearest", 0.10)}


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
    seq, steps = [], 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        seq.append((a.kind.value, round(a.dx, 4), round(a.dy, 4)))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return int(steps >= HORIZON), seq


def cell(args):
    b, s = args
    out = {k: run(BAND + 100 * b + s, p, m) for k, (p, m) in ARMS.items()}
    return {"block": b, "seed": s, "alive": {k: v[0] for k, v in out.items()},
            "seq": {k: v[1] for k, v in out.items()}}


def stat(d, label):
    n = len(d)
    mean = float(sum(d) / n)
    sd = float((sum((x - mean) ** 2 for x in d) / (n - 1)) ** 0.5)
    se = sd / (n ** 0.5)
    return {"label": label, "n": n, "mean": round(mean, 5), "sd": round(sd, 5),
            "t": round(mean / se, 2) if se else None,
            "ci95": [round(mean - 2.069 * se, 5), round(mean + 2.069 * se, 5)] if se else [round(mean, 5)] * 2,
            "mde": round(2.069 * sd / (n ** 0.5), 5),
            "positive": int(sum(x > 0 for x in d)), "negative": int(sum(x < 0 for x in d)),
            "tie": int(sum(x == 0 for x in d))}


def diffrate(a, b):
    n = min(len(a), len(b))
    return (sum(1 for i in range(n) if a[i] != b[i]) / n if n else 0.0)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "sense_nearest_verdict_20261117.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(b, s) for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    blocks = sorted({r["block"] for r in rows})
    per = {b: {k: sum(r["alive"][k] for r in rows if r["block"] == b)
               / max(1, len([r for r in rows if r["block"] == b])) for k in ARMS}
           for b in blocks}
    d = [per[b]["nearest"] - per[b]["value"] for b in blocks]
    out = {"registry": "docs/606", "band": BAND, "blocks": BLOCKS, "arms": list(ARMS),
           "seconds": round(time.time() - t0, 1), "lives": len(rows) * 2,
           "survival": {k: round(sum(per[b][k] for b in blocks) / len(blocks), 4) for k in ARMS},
           "headroom": {k: round(1.0 - sum(per[b][k] for b in blocks) / len(blocks), 4) for k in ARMS},
           "d_nearest": stat(d, "nearest-value"),
           "device": {"diff": round(sum(diffrate(r["seq"]["value"], r["seq"]["nearest"])
                                        for r in rows) / len(rows), 4)},
           "seed_rows": [{"block": r["block"], "seed": r["seed"],
                          "alive_value": r["alive"]["value"], "alive_nearest": r["alive"]["nearest"]}
                         for r in rows]}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
    print(json.dumps({k: out[k] for k in ("survival", "headroom", "d_nearest", "device", "seconds")},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
